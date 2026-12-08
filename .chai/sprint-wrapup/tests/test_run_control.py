"""Synthetic regressions for page completeness and premature report exits."""

from copy import deepcopy
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CONTROL = load_module("run_control", "run_control.py")
COVERAGE = load_module("report_coverage", "validate_report.py")


def sprint(number=1, board=17, close="2031-01-14T12:00:00Z"):
    return {"id": number, "originBoardId": board, "state": "closed", "name": "Example sprint",
            "startDate": "2031-01-01T00:00:00Z", "completeDate": close}


def page(values, offset=0, last=True, total=None):
    value = {"startAt": offset, "maxResults": 50, "values": values, "isLast": last}
    if total is not None:
        value["total"] = total
    return value


def terminal_review(key, limited=False):
    return {"key": key, "state": CONTROL.STATES[1 if limited else 0],
            "evidence_refs": ["result:" + key], "remaining_reads": [],
            "source_gaps": ["required external source unavailable"] if limited else []}


def manifest():
    inventory = [{"key": "ALPHA-1", "project": "ALPHA"}, {"key": "BETA-1", "project": "BETA"}]
    return {"board_id": 17, "sprint_pages": [page([sprint()], total=1)],
            "inventory_complete": True, "inventory_sprint_id": 1,
            "inventory_ref": "result:terminal-query", "inventory": inventory,
            "reviews": [terminal_review(row["key"]) for row in inventory]}


def report():
    return "\n".join("*" + name + "*\nNo supported event in this synthetic case." for name in COVERAGE.SECTIONS)


def coverage(text, complete=True):
    return COVERAGE.validate_report({
        "sprint": {"start": "2031-01-01T00:00:00Z", "actual_close": "2031-01-14T12:00:00Z"},
        "collection_complete": complete, "outcomes": [],
    }, text)


class SprintPageTests(unittest.TestCase):
    def test_empty_receipts_request_first_page(self):
        result = CONTROL.inspect_sprint_pages(17, [])
        self.assertEqual(result["status"], "need_page")
        self.assertEqual(result["next_request"], {"state": "closed", "startAt": 0, "maxResults": 50})

    def test_server_capped_page_advances_by_returned_rows(self):
        first = page([sprint(n) for n in range(1, 51)], last=False, total=58)
        result = CONTROL.inspect_sprint_pages(17, [first])
        self.assertEqual(result["status"], "need_page")
        self.assertEqual(result["next_request"]["startAt"], 50)

    def test_final_offset_page_proves_completion(self):
        pages = [page([sprint(n) for n in range(1, 51)], last=False, total=58),
                 page([sprint(n) for n in range(51, 59)], offset=50, total=58)]
        result = CONTROL.inspect_sprint_pages(17, pages)
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["selected"]["id"], 58)
        self.assertEqual(result["rows_read"], 58)

    def test_flattened_listing_is_capability_gap(self):
        result = CONTROL.inspect_sprint_pages(17, [{"values": [sprint()]}])
        self.assertEqual(result["status"], "blocked")
        self.assertIn("Authenticated", result["contract"])

    def test_empty_offset_probe_can_close_metadata_light_sequence(self):
        pages = [{"startAt": 0, "values": [sprint()]}, {"startAt": 1, "values": []}]
        self.assertEqual(CONTROL.inspect_sprint_pages(17, pages)["status"], "verified")

    def test_short_page_alone_does_not_end_metadata_light_sequence(self):
        result = CONTROL.inspect_sprint_pages(17, [{"startAt": 0, "values": [sprint()]}])
        self.assertEqual(result["status"], "need_page")
        self.assertEqual(result["next_request"]["startAt"], 1)

    def test_total_without_islast_can_prove_completion(self):
        self.assertEqual(CONTROL.inspect_sprint_pages(17, [{"startAt": 0, "total": 1, "values": [sprint()]}])["status"], "verified")

    def test_foreign_sprint_does_not_win_the_ranking(self):
        rows = [sprint(1), sprint(99, board=5, close="2031-02-01T00:00:00Z")]
        self.assertEqual(CONTROL.inspect_sprint_pages(17, [page(rows)])["selected"]["id"], 1)

    def test_timestamp_ranking_precedes_numeric_id(self):
        rows = [sprint(99, close="2031-01-13T00:00:00Z"), sprint(1)]
        self.assertEqual(CONTROL.inspect_sprint_pages(17, [page(rows)])["selected"]["id"], 1)

    def test_unknown_ownership_or_completion_blocks_verified_selection(self):
        for field in ("originBoardId", "completeDate", "startDate"):
            row = sprint()
            del row[field]
            self.assertEqual(CONTROL.inspect_sprint_pages(17, [page([row])])["status"], "blocked")

    def test_duplicate_rows_and_discontinuous_offsets_fail(self):
        cases = [
            [page([sprint()], last=False), page([sprint()], offset=1)],
            [page([sprint()], last=False), page([sprint(2)], offset=3)],
        ]
        for pages in cases:
            self.assertEqual(CONTROL.inspect_sprint_pages(17, pages)["status"], "invalid")

    def test_conflicting_terminal_metadata_fails(self):
        cases = [
            [page([sprint()], total=2)],
            [page([sprint()], last=False, total=1)],
            [page([], last=False)],
            [page([sprint()], last=False, total=2), page([sprint(2)], offset=1, total=3)],
        ]
        for pages in cases:
            self.assertEqual(CONTROL.inspect_sprint_pages(17, pages)["status"], "invalid")

    def test_response_wrappers_are_supported_without_inventing_metadata(self):
        self.assertEqual(CONTROL.inspect_sprint_pages(17, [{"data": page([sprint()])}])["status"], "verified")


class CompletionTests(unittest.TestCase):
    def test_page_preflight_precedes_issue_collection(self):
        data = manifest()
        data["sprint_pages"] = []
        result = CONTROL.plan_run(data)
        self.assertEqual(result["next_action"], "fetch_sprint_page")
        self.assertFalse(result["may_render_report"])

    def test_flat_listing_blocks_before_review(self):
        data = manifest()
        data["sprint_pages"] = [{"values": [sprint()]}]
        result = CONTROL.plan_run(data)
        self.assertEqual(result["next_action"], "capability_gap")
        self.assertFalse(result["may_render_report"])

    def test_incomplete_inventory_returns_to_collection(self):
        data = manifest()
        data["inventory_complete"] = False
        self.assertEqual(CONTROL.plan_run(data)["next_action"], "collect_inventory")

    def test_minimum_inputs_and_good_draft_cannot_bypass_pending_work(self):
        data = manifest()
        data["reviews"][0].update(state="Pending", remaining_reads=["finish supported comment page"])
        text = report()
        result = CONTROL.plan_run(data, text, coverage(text))
        self.assertEqual(result["next_action"], "review_batch")
        self.assertFalse(result["may_render_report"])
        self.assertEqual(result["counts"]["Pending"], 1)

    def test_missing_review_rows_count_as_not_started(self):
        data = manifest()
        data["reviews"] = []
        result = CONTROL.plan_run(data)
        self.assertEqual(result["counts"]["Not started"], 2)
        self.assertEqual(len(result["batch"]), 2)

    def test_unstarted_work_is_balanced_before_deeper_pending_work(self):
        data = manifest()
        data["batch_size"] = 2
        data["inventory"] += [{"key": "BETA-2", "project": "BETA"}, {"key": "GAMMA-1", "project": "GAMMA"}]
        data["reviews"] = [{"key": "ALPHA-1", "state": "Pending", "evidence_refs": ["result:a"],
                            "remaining_reads": ["read next event"], "source_gaps": []}]
        result = CONTROL.plan_run(data)
        self.assertEqual([row["key"] for row in result["batch"]], ["BETA-1", "GAMMA-1"])

    def test_primary_metadata_precedes_deep_claim_checks(self):
        data = manifest()
        data["batch_size"] = 1
        data["reviews"] = [
            dict(terminal_review("ALPHA-1"), state="Pending", remaining_reads=["read CI log"], next_phase="claims"),
            dict(terminal_review("BETA-1"), state="Pending", remaining_reads=["read merge metadata"], next_phase="events"),
        ]
        self.assertEqual(CONTROL.plan_run(data)["batch"][0]["key"], "BETA-1")

    def test_unknown_pending_phase_is_invalid(self):
        data = manifest()
        data["reviews"][0].update(state="Pending", remaining_reads=["read next source"], next_phase="unknown")
        self.assertEqual(CONTROL.plan_run(data)["next_action"], "invalid")

    def test_actual_limit_produces_checkpoint_with_resume_action(self):
        data = manifest()
        data["reviews"] = []
        data["stop"] = {"kind": "tool_budget", "reason": "host reported its tool-call limit",
                        "evidence_ref": "result:host-limit"}
        result = CONTROL.plan_run(data)
        self.assertEqual(result["next_action"], "checkpoint")
        self.assertEqual(result["resume_action"], "review_batch")
        self.assertFalse(result["may_render_report"])

    def test_unsourced_or_voluntary_stop_is_invalid(self):
        for stop in [
            {"kind": "enough_examples", "reason": "enough", "evidence_ref": "result:x"},
            {"kind": "tool_budget", "reason": "limit", "evidence_ref": ""},
            {"kind": [], "reason": "limit", "evidence_ref": "result:x"},
        ]:
            data = manifest()
            data["reviews"] = []
            data["stop"] = stop
            self.assertEqual(CONTROL.plan_run(data)["next_action"], "invalid")

    def test_terminal_state_cannot_hide_accessible_remaining_reads(self):
        data = manifest()
        data["reviews"][0]["remaining_reads"] = ["unread accessible source"]
        self.assertEqual(CONTROL.plan_run(data)["next_action"], "invalid")

    def test_limited_state_requires_gap_and_no_accessible_work(self):
        data = manifest()
        data["reviews"][0]["state"] = "Limited by unavailable evidence"
        self.assertEqual(CONTROL.plan_run(data)["next_action"], "invalid")
        data["reviews"][0]["source_gaps"] = ["operation unavailable"]
        self.assertEqual(CONTROL.plan_run(data)["next_action"], "draft_report")

    def test_completed_review_still_requires_draft_and_validator(self):
        data = manifest()
        self.assertEqual(CONTROL.plan_run(data)["next_action"], "draft_report")
        self.assertEqual(CONTROL.plan_run(data, report())["next_action"], "validate_report")

    def test_validated_complete_run_can_render(self):
        text = report()
        result = CONTROL.plan_run(manifest(), text, coverage(text))
        self.assertEqual(result["next_action"], "ready")
        self.assertTrue(result["may_render_report"])
        self.assertEqual(result["completion"], "complete")

    def test_source_limits_do_not_loop_or_masquerade_as_unfinished_work(self):
        data = manifest()
        data["reviews"][0] = terminal_review("ALPHA-1", limited=True)
        text = report()
        result = CONTROL.plan_run(data, text, coverage(text, complete=False))
        self.assertTrue(result["may_render_report"])
        self.assertEqual(result["completion"], "complete_with_source_limits")
        self.assertFalse(result["collection_complete"])

    def test_edited_draft_requires_revalidation(self):
        text = report()
        result = CONTROL.plan_run(manifest(), text + "\nEdited.", coverage(text))
        self.assertEqual(result["next_action"], "validate_report")
        self.assertFalse(result["may_render_report"])

    def test_stale_ledger_window_cannot_hide_in_sprint_outcome(self):
        draft = report()
        selected = sprint()
        ledger = {
            "sprint": {"start": selected["startDate"], "actual_close": selected["completeDate"]},
            "collection_complete": True,
            "outcomes": [{
                "id": "proposal", "kind": "proposal_merge", "verified": True,
                "event_at": "2031-01-10T12:00:00Z", "source_url": "https://example.invalid/pull/1",
            }],
        }

        for mode in ("latest-closed", "user-selected"):
            data = manifest()
            if mode == "user-selected":
                data.update(sprint_selection=mode, user_selected_sprint=selected, selection_ref="message:selection")
            with self.subTest(mode=mode, window="selected"):
                checked = COVERAGE.validate_report(ledger, draft)
                self.assertEqual(checked["missing_outcomes"][0]["id"], "proposal")
                self.assertEqual(CONTROL.plan_run(data, draft, checked)["next_action"], "repair_report")

            for field, stale in (
                ("start", "2031-01-11T00:00:00Z"),
                ("actual_close", "2031-01-09T12:00:00Z"),
            ):
                with self.subTest(mode=mode, stale_boundary=field):
                    wrong_ledger = dict(ledger, sprint={**ledger["sprint"], field: stale})
                    checked = COVERAGE.validate_report(wrong_ledger, draft)
                    self.assertEqual(checked["status"], "pass")
                    self.assertEqual(checked["excluded_outcomes"][0]["id"], "proposal")
                    decision = CONTROL.plan_run(data, draft, checked)
                    self.assertEqual(decision["next_action"], "reconcile_coverage")
                    self.assertFalse(decision["may_render_report"])

    def test_validation_requires_a_usable_window_in_the_receipt(self):
        draft = report()
        checked = coverage(draft)
        checked.pop("sprint_window", None)
        decision = CONTROL.plan_run(manifest(), draft, checked)
        self.assertEqual(decision["next_action"], "validate_report")
        self.assertFalse(decision["may_render_report"])

        for invalid_window in ("yesterday", {}, {"start": "2031-01-01T00:00:00",
                                                "actual_close": "2031-01-14T12:00:00Z"}):
            with self.subTest(window=invalid_window):
                decision = CONTROL.plan_run(manifest(), draft, dict(checked, sprint_window=invalid_window))
                self.assertEqual(decision["next_action"], "reconcile_coverage")
                self.assertFalse(decision["may_render_report"])

    def test_validation_window_accepts_equivalent_timezone_offsets(self):
        draft = report()
        checked = COVERAGE.validate_report({
            "sprint": {"start": "2030-12-31T19:00:00-05:00", "actual_close": "2031-01-14T17:30:00+05:30"},
            "collection_complete": True,
            "outcomes": [],
        }, draft)
        self.assertTrue(CONTROL.plan_run(manifest(), draft, checked)["may_render_report"])

    def test_invalid_report_returns_to_repair(self):
        text = "Missing retrospective sections."
        result = CONTROL.plan_run(manifest(), text, coverage(text))
        self.assertEqual(result["next_action"], "repair_report")

    def test_inconsistent_coverage_completeness_needs_reconciliation(self):
        text = report()
        self.assertEqual(CONTROL.plan_run(manifest(), text, coverage(text, complete=False))["next_action"], "reconcile_coverage")

    def test_executor_loop_finishes_every_inventory_key_before_report(self):
        data = manifest()
        data["inventory"] = [{"key": "PROJECT%d-%d" % (n % 4, n), "project": "PROJECT%d" % (n % 4)} for n in range(31)]
        data["reviews"] = []
        data["batch_size"] = 5
        processed = []
        while True:
            result = CONTROL.plan_run(data)
            self.assertFalse(result["may_render_report"])
            if result["next_action"] == "draft_report":
                break
            self.assertEqual(result["next_action"], "review_batch")
            for row in result["batch"]:
                self.assertNotIn(row["key"], processed)
                processed.append(row["key"])
                data["reviews"].append(terminal_review(row["key"]))
            self.assertLessEqual(len(processed), len(data["inventory"]))
        self.assertEqual(set(processed), {row["key"] for row in data["inventory"]})
        text = report()
        self.assertTrue(CONTROL.plan_run(data, text, coverage(text))["may_render_report"])

    def test_other_sprint_inventory_or_duplicate_keys_cannot_pass(self):
        data = manifest()
        data["inventory_sprint_id"] = 2
        self.assertEqual(CONTROL.plan_run(data)["next_action"], "invalid")
        data = manifest()
        data["inventory"].append(deepcopy(data["inventory"][0]))
        self.assertEqual(CONTROL.plan_run(data)["next_action"], "invalid")


class UserSelectedTests(unittest.TestCase):
    def selected(self):
        data = manifest()
        data["sprint_selection"] = "user-selected"
        data["user_selected_sprint"] = sprint()
        data["selection_ref"] = "current authorised historical fixture request"
        data.pop("sprint_pages")
        return data

    def test_selected_mode_needs_no_sprint_listing_and_never_claims_latest(self):
        data = self.selected()
        result = CONTROL.plan_run(data)
        self.assertEqual(result["next_action"], "draft_report")
        self.assertEqual(result["selection"]["status"], "user_selected")
        self.assertFalse(result["selection"]["latest_verified"])
        text = report()
        self.assertTrue(CONTROL.plan_run(data, text, coverage(text))["may_render_report"])

    def test_latest_mode_still_requires_native_terminal_page_proof(self):
        data = self.selected()
        data["sprint_selection"] = "latest-closed"
        self.assertEqual(CONTROL.plan_run(data)["next_action"], "fetch_sprint_page")

    def test_selected_mode_requires_explicit_reference(self):
        data = self.selected()
        data.pop("selection_ref")
        self.assertEqual(CONTROL.plan_run(data)["next_action"], "invalid")

    def test_unknown_mode_cannot_implicitly_select_a_sprint(self):
        data = self.selected()
        data["sprint_selection"] = "any"
        self.assertEqual(CONTROL.plan_run(data)["next_action"], "invalid")

    def test_wrong_board_open_state_and_invalid_identity_are_rejected(self):
        for change in ({"originBoardId": 18}, {"originBoardId": 17.0}, {"state": "active"}, {"id": True}, {"name": ""}):
            data = self.selected()
            data["user_selected_sprint"].update(change)
            self.assertEqual(CONTROL.plan_run(data)["next_action"], "invalid")

    def test_selected_window_needs_timezone_and_nonnegative_duration(self):
        for change in ({"startDate": "2031-01-01T00:00:00"}, {"completeDate": "2030-01-01T00:00:00Z"}):
            data = self.selected()
            data["user_selected_sprint"].update(change)
            self.assertEqual(CONTROL.plan_run(data)["next_action"], "invalid")

    def test_unclassified_outcomes_block_rendering_after_issue_review(self):
        data = self.selected()
        data["classification_queue"] = [{"id": "ambiguous", "kind": "validation_result"}]
        self.assertEqual(CONTROL.plan_run(data)["next_action"], "classify_outcomes")
        self.assertFalse(CONTROL.plan_run(data)["may_render_report"])

    def test_unclassified_queue_must_have_unique_outcome_identities(self):
        data = self.selected()
        data["classification_queue"] = [{"id": "same"}, {"id": "same"}]
        self.assertEqual(CONTROL.plan_run(data)["next_action"], "invalid")


if __name__ == "__main__":
    unittest.main()
