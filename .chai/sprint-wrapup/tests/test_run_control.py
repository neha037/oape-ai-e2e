"""Synthetic regressions for page completeness and premature report exits."""

import unittest

from workflow_fixtures import (
    SITE, WORKFLOW as CONTROL, drain_reviews, exclusion_receipts, ledger,
    native_receipts, report, sprint, terminal_review,
)


def page(values, offset=0, last=True, total=None):
    value = {"startAt": offset, "maxResults": 50, "values": values, "isLast": last}
    if total is not None:
        value["total"] = total
    return value


def manifest(inventory=None):
    if inventory is None:
        inventory = [{"key": "ALPHA-1", "project": "ALPHA"}, {"key": "BETA-1", "project": "BETA"}]
    return {"jira_site": SITE, "board_id": 17, "sprint_pages": [page([sprint()], total=1)],
            "inventory_complete": True, "inventory_sprint_id": 1,
            "inventory_ref": "result:terminal-query", "inventory": inventory,
            "inventory_receipts": exclusion_receipts(inventory),
            "reviews": [terminal_review(row["key"]) for row in inventory]}


def selected_manifest():
    data = manifest()
    data.update(sprint_selection="user-selected", user_selected_sprint=sprint(),
                selection_ref="message:authorised-selection")
    del data["sprint_pages"]
    return data


def proposal():
    return {"id": "proposal", "kind": "proposal_merge", "verified": True,
            "event_at": "2031-01-10T12:00:00Z", "source_url": "https://example.invalid/pull/1"}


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
        cases = ({"inventory_complete": False}, {"inventory_receipts": None}, {"inventory_receipts": []})
        for change in cases:
            with self.subTest(change=change):
                result = CONTROL.plan_run(dict(manifest(), **change), report(), ledger=ledger())
                self.assertEqual(result["next_action"], "collect_inventory")
                self.assertFalse(result["may_render_report"])

    def test_missing_terminal_receipt_cannot_pass(self):
        data = manifest()
        data["inventory_receipts"].pop()
        result = CONTROL.plan_run(data, report(), ledger=ledger())
        self.assertEqual(result["next_action"], "invalid")
        self.assertIn("terminal", result["reason"])
        self.assertFalse(result["may_render_report"])

    def test_native_cursor_proof_allows_fresh_run(self):
        data = selected_manifest()
        data["inventory_pagination"] = "native-cursor"
        data["inventory_receipts"] = native_receipts(data["inventory"])
        self.assertTrue(CONTROL.plan_run(data, report(), ledger=ledger())["may_render_report"])

    def test_minimum_inputs_and_good_draft_cannot_bypass_pending_work(self):
        data = manifest()
        data["reviews"][0].update(state="Pending", remaining_reads=["finish supported comment page"])
        result = CONTROL.plan_run(data, report(), ledger=ledger())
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
        data["inventory_receipts"] = exclusion_receipts(data["inventory"])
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

    def test_completed_review_requires_draft_and_active_ledger(self):
        data = manifest()
        self.assertEqual(CONTROL.plan_run(data)["next_action"], "draft_report")
        self.assertEqual(CONTROL.plan_run(data, report())["next_action"], "validate_report")

    def test_validated_complete_run_can_render(self):
        result = CONTROL.plan_run(manifest(), report(), ledger=ledger())
        self.assertEqual(result["next_action"], "ready")
        self.assertTrue(result["may_render_report"])
        self.assertEqual(result["completion"], "complete")
        self.assertEqual(result["coverage"]["status"], "pass")

    def test_source_limits_do_not_loop_or_masquerade_as_unfinished_work(self):
        data = manifest()
        data["reviews"][0] = terminal_review("ALPHA-1", limited=True)
        result = CONTROL.plan_run(data, report(), ledger=ledger(complete=False))
        self.assertTrue(result["may_render_report"])
        self.assertEqual(result["completion"], "complete_with_source_limits")
        self.assertFalse(result["collection_complete"])

    def test_edited_draft_is_revalidated_against_the_active_ledger(self):
        row = proposal()
        active_ledger = ledger(row)
        text = report({CONTROL.SECTIONS[0]: row["source_url"]})
        ready = CONTROL.plan_run(manifest(), text, ledger=active_ledger)
        self.assertTrue(ready["may_render_report"])
        result = CONTROL.plan_run(manifest(), report(), ledger=active_ledger)
        self.assertEqual(result["next_action"], "repair_report")
        self.assertFalse(result["may_render_report"])
        self.assertNotEqual(result["coverage"]["report_sha256"], ready["coverage"]["report_sha256"])
        self.assertEqual(result["coverage"]["missing_outcomes"][0]["id"], row["id"])

    def test_stale_ledger_window_cannot_hide_in_sprint_outcome(self):
        draft = report()
        active_ledger = ledger(proposal())
        for mode, data in (("latest-closed", manifest()), ("user-selected", selected_manifest())):
            with self.subTest(mode=mode, field="correct window"):
                decision = CONTROL.plan_run(data, draft, ledger=active_ledger)
                self.assertEqual(decision["next_action"], "repair_report")
                self.assertEqual(decision["coverage"]["missing_outcomes"][0]["id"], "proposal")
            for field, wrong in (
                ("start", "2031-01-11T00:00:00Z"),
                ("actual_close", "2031-01-09T12:00:00Z"),
                ("jira_site", "https://other.atlassian.net"),
                ("board_id", 18),
                ("sprint_id", 2),
            ):
                with self.subTest(mode=mode, field=field):
                    wrong_ledger = dict(active_ledger, sprint={**active_ledger["sprint"], field: wrong})
                    decision = CONTROL.plan_run(data, draft, ledger=wrong_ledger)
                    self.assertEqual(decision["next_action"], "reconcile_coverage")
                    self.assertFalse(decision["may_render_report"])

    def test_validation_requires_usable_scope_in_the_ledger(self):
        draft = report()
        active = ledger()
        for invalid_window in (None, "yesterday", {}, dict(active["sprint"], start="2031-01-01T00:00:00")):
            with self.subTest(window=invalid_window):
                decision = CONTROL.plan_run(manifest(), draft, ledger=dict(active, sprint=invalid_window))
                self.assertEqual(decision["next_action"], "reconcile_coverage")
                self.assertFalse(decision["may_render_report"])
        detached_receipt = CONTROL.validate_report(active, draft)
        self.assertFalse(CONTROL.plan_run(manifest(), draft, ledger=detached_receipt)["may_render_report"])

    def test_validation_window_accepts_equivalent_timezone_offsets(self):
        active = ledger()
        active["sprint"].update(start="2030-12-31T19:00:00-05:00", actual_close="2031-01-14T17:30:00+05:30")
        self.assertTrue(CONTROL.plan_run(manifest(), report(), ledger=active)["may_render_report"])

    def test_invalid_report_returns_to_repair(self):
        text = "Missing retrospective sections."
        result = CONTROL.plan_run(manifest(), text, ledger=ledger())
        self.assertEqual(result["next_action"], "repair_report")

    def test_inconsistent_coverage_completeness_needs_reconciliation(self):
        result = CONTROL.plan_run(manifest(), report(), ledger=ledger(complete=False))
        self.assertEqual(result["next_action"], "reconcile_coverage")

    def test_executor_loop_finishes_every_inventory_key_before_report(self):
        data = manifest([
            {"key": f"PROJECT{n % 4}-{n}", "project": f"PROJECT{n % 4}"} for n in range(1, 32)
        ])
        data["reviews"] = []
        data["batch_size"] = 5
        drain_reviews(self, data, [row["key"] for row in data["inventory"]])
        self.assertTrue(CONTROL.plan_run(data, report(), ledger=ledger())["may_render_report"])

    def test_other_sprint_inventory_or_duplicate_keys_cannot_pass(self):
        data = manifest()
        data["inventory_sprint_id"] = 2
        data["inventory_receipts"] = exclusion_receipts(data["inventory"], sprint_id=2)
        self.assertEqual(CONTROL.plan_run(data)["next_action"], "invalid")
        data = manifest()
        data["inventory"].append(dict(data["inventory"][0]))
        self.assertEqual(CONTROL.plan_run(data)["next_action"], "invalid")


class UserSelectedTests(unittest.TestCase):
    def test_selected_mode_needs_no_sprint_listing_and_never_claims_latest(self):
        data = selected_manifest()
        result = CONTROL.plan_run(data)
        self.assertEqual(result["next_action"], "draft_report")
        self.assertEqual(result["selection"]["status"], "user_selected")
        self.assertFalse(result["selection"]["latest_verified"])
        self.assertTrue(CONTROL.plan_run(data, report(), ledger=ledger())["may_render_report"])

    def test_latest_mode_still_requires_native_terminal_page_proof(self):
        data = selected_manifest()
        data["sprint_selection"] = "latest-closed"
        self.assertEqual(CONTROL.plan_run(data)["next_action"], "fetch_sprint_page")

    def test_selected_mode_requires_a_reference_and_recognised_mode(self):
        for change in ({"selection_ref": ""}, {"sprint_selection": "any"}):
            with self.subTest(change=change):
                self.assertEqual(CONTROL.plan_run(dict(selected_manifest(), **change))["next_action"], "invalid")

    def test_invalid_selected_sprints_are_rejected(self):
        changes = (
            {"originBoardId": 18}, {"originBoardId": 17.0}, {"state": "active"}, {"id": True}, {"name": ""},
            {"startDate": "2031-01-01T00:00:00"}, {"completeDate": "2030-01-01T00:00:00Z"},
        )
        for change in changes:
            with self.subTest(change=change):
                data = selected_manifest()
                data["user_selected_sprint"].update(change)
                self.assertEqual(CONTROL.plan_run(data)["next_action"], "invalid")

    def test_unclassified_outcomes_block_rendering_after_issue_review(self):
        data = selected_manifest()
        data["classification_queue"] = [{"id": "ambiguous", "kind": "validation_result"}]
        self.assertEqual(CONTROL.plan_run(data)["next_action"], "classify_outcomes")
        self.assertFalse(CONTROL.plan_run(data)["may_render_report"])

    def test_unclassified_queue_must_have_unique_outcome_identities(self):
        data = selected_manifest()
        data["classification_queue"] = [{"id": "same"}, {"id": "same"}]
        self.assertEqual(CONTROL.plan_run(data)["next_action"], "invalid")


if __name__ == "__main__":
    unittest.main()
