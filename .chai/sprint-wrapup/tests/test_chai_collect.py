"""Synthetic Chai coordinator tests; no Jira credentials, network or private records."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
SPEC = importlib.util.spec_from_file_location("chai_collect", SCRIPTS / "chai_collect.py")
C = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(C)
R_SPEC = importlib.util.spec_from_file_location("chai_resume", SCRIPTS / "resume_checkpoint.py")
R = importlib.util.module_from_spec(R_SPEC)
R_SPEC.loader.exec_module(R)
CONTROL_SPEC = importlib.util.spec_from_file_location("chai_control", SCRIPTS / "run_control.py")
CONTROL = importlib.util.module_from_spec(CONTROL_SPEC)
CONTROL_SPEC.loader.exec_module(CONTROL)

PIN = "a" * 40
SPRINT = {"id": 3, "name": "Fictional sprint", "state": "closed", "originBoardId": 17,
          "startDate": "2031-01-01T00:00:00Z", "completeDate": "2031-01-14T12:00:00Z"}


def listing(keys, more=False):
    header = ("Showing the first %d matching issues; more match:" % len(keys) if more
              else "Found %d issues (showing %d):" % (len(keys), len(keys)))
    return header + "\n" + "\n".join(
        "  [%s] Fictional work\n    Type: Story | Status: In Progress" % key for key in keys)


def details(key, links=True):
    remote = ("Remote Links:\n- Proposal | https://example.invalid/pull/7\n"
              if links else "Remote Links: none\n")
    return ("Latest Jira State:\n[%s] Fictional work\nType: Story | Status: In Progress\n"
            "Parent: OTHER-9 | https://jira.example.invalid/browse/OTHER-9\n%s"
            "Attachments: none\nURL: https://jira.example.invalid/browse/%s\n\n"
            "Description:\nComplete description with https://example.invalid/design\n\n"
            "Comments: 3 total; showing the 2 most recent, newest first:\n"
            "Recent preview, not the comment collection.\n") % (key, remote, key)


def comments(key, offset, total=3):
    end = min(offset + 2, total)
    if total == 0:
        return "Comments for %s\nComments: none" % key
    header = "Comments for %s\nComments: %d total; showing %d–%d of %d, oldest first:\n" % (
        key, total, offset + 1, end, total)
    blocks = "\n\n".join(
        "Comment ID: %d | Author: Fictional Reader | Created: 2031-01-02T10:00:00Z\n"
        "Full rendered body %d.\nAn old link https://example.invalid/old/%d" % (100 + i, i, i)
        for i in range(offset, end))
    return header + blocks + ("\nNext offset: %d" % end if end < total else "")


class ChaiHarness(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name) / "private"
        self.start()

    def start(self, **overrides):
        args = dict(jira_site="https://jira.example.invalid", board_id=17, selected_sprint=SPRINT,
                    selection_ref="private-thread:selection", workflow_commit=PIN,
                    page_size=2, comment_page_size=2)
        args.update(overrides)
        return C.start(self.directory, **args)

    def next(self, **kwargs):
        return C.step(self.directory, **kwargs)["requests"]

    def answer(self, req, payload, **kwargs):
        return C.ingest(self.directory, req["id"], payload,
                        source_ref="stored-result:" + req["id"], **kwargs)

    def inventory(self):
        first = self.next()[0]
        self.answer(first, listing(["ALPHA-1", "BETA-2"], more=True))
        second = self.next()[0]
        self.assertEqual(second["args"]["jql"],
                         "sprint = 3 AND key NOT IN (ALPHA-1, BETA-2) ORDER BY key ASC")
        self.answer(second, listing(["GAMMA-3"]))
        terminal = self.next()[0]
        self.answer(terminal, {"result": "No issues found for JQL: " + terminal["args"]["jql"]})
        return [first, second, terminal]

    def complete(self, keys=None):
        for _ in range(30):
            requests = self.next(issue_keys=keys)
            if not requests:
                return
            for req in requests:
                key = req["args"]["issue_key"]
                payload = (comments(key, req["args"]["offset"]) if req["operation"] == "comments"
                           else details(key))
                receipt = self.answer(req, payload)
                self.assertEqual(receipt["ingestion"], "accepted", receipt)
        self.fail("collection loop failed to finish")

class ChaiTests(ChaiHarness):
    def test_inventory_exclusions_and_terminal_empty_are_not_native_rest(self):
        self.inventory()
        checkpoint = json.loads((self.directory / "checkpoint.json").read_text())
        self.assertEqual([r["keys"] for r in checkpoint["inventory"]["receipts"]],
                         [["ALPHA-1", "BETA-2"], ["GAMMA-3"], []])
        self.assertTrue(C.status(self.directory)["inventory_complete"])
        self.assertEqual(C.status(self.directory)["inventory_count"], 3)
        self.assertFalse(C.status(self.directory)["latest_verified"])

    def test_short_listing_still_requests_actual_empty_terminal(self):
        first = self.next()[0]
        self.answer(first, listing(["ALPHA-1"]))
        self.assertFalse(C.status(self.directory)["inventory_complete"])
        self.assertIn("key NOT IN (ALPHA-1)", self.next()[0]["args"]["jql"])

    def test_cross_project_duplicate_is_rejected_without_advancing_inventory(self):
        req = self.next()[0]
        self.answer(req, listing(["ALPHA-1"]))
        duplicate = self.next()[0]
        result = self.answer(duplicate, listing(["ALPHA-1"]))
        self.assertEqual(result["ingestion"], "rejected")
        self.assertEqual(result["inventory_count"], 1)
        checkpoint = json.loads((self.directory / "checkpoint.json").read_text())
        self.assertEqual(len(checkpoint["inventory"]["receipts"]), 1)

    def test_empty_response_requires_exact_query(self):
        req = self.next()[0]
        result = self.answer(req, "No issues found for JQL: sprint = 999 ORDER BY key ASC")
        self.assertEqual(result["ingestion"], "rejected")
        self.assertFalse(result["inventory_complete"])

    def test_stored_result_envelopes_and_original_bytes_are_preserved(self):
        req = self.next()[0]
        payload = json.dumps({"result": listing(["ALPHA-1"])}, ensure_ascii=False)
        self.answer(req, payload)
        state = json.loads((self.directory / "checkpoint.json").read_text())
        source = next(iter(state["sources"].values()))
        self.assertEqual((self.directory / source["path"]).read_bytes(), payload.encode())
        self.assertEqual(source["format"], "utf-8-text")

    def test_out_of_order_responses_keep_explicit_request_binding(self):
        self.inventory()
        reqs = self.next(limit=2)
        self.assertEqual(len(reqs), 2)
        for req in reversed(reqs):
            self.answer(req, details(req["args"]["issue_key"]))
        self.assertEqual(C.verify(self.directory)["accepted_requests"], 5)

    def test_wrong_issue_retried_and_failed_response_is_retained(self):
        self.inventory()
        req = self.next(limit=1)[0]
        result = self.answer(req, details("WRONG-99"))
        self.assertEqual(result["ingestion"], "rejected")
        retry = self.next(limit=1)[0]
        self.assertNotEqual(req["id"], retry["id"])
        self.assertEqual(req["args"], retry["args"])
        self.answer(retry, details(retry["args"]["issue_key"]))
        self.assertTrue(C.verify(self.directory)["verified"])

    def test_two_bad_inventory_attempts_give_precise_gap(self):
        for _ in range(2):
            req = self.next()[0]
            self.answer(req, "Unrecognised renderer output")
        result = C.step(self.directory)
        self.assertFalse(result["requests"])
        self.assertEqual(result["next_action"], "capability_gap")
        self.assertEqual(result["status"], "blocked")
        self.assertIn("unrecognised", result["source_gaps"][0]["reason"])

    def test_replay_is_idempotent_and_changed_response_cannot_overwrite(self):
        req = self.next()[0]
        payload = listing(["ALPHA-1"])
        self.answer(req, payload)
        self.assertTrue(self.answer(req, payload)["replayed"])
        with self.assertRaises(C.ChaiCollectionError):
            self.answer(req, listing(["BETA-2"]))
        self.assertEqual(C.status(self.directory)["inventory_count"], 1)

    def test_original_payload_hash_failure_is_reported(self):
        req = self.next()[0]
        self.answer(req, listing(["ALPHA-1"]))
        path = next((self.directory / "payloads").iterdir())
        path.write_text("corrupted")
        with self.assertRaisesRegex(C.ChaiCollectionError, "hash/length"):
            C.verify(self.directory)

    def test_same_start_reopens_without_reset_and_changed_inputs_are_rejected(self):
        self.inventory()
        before = (self.directory / "checkpoint.json").read_bytes()
        self.start()
        self.assertEqual((self.directory / "checkpoint.json").read_bytes(), before)
        with self.assertRaises(C.ChaiCollectionError):
            self.start(workflow_commit="b" * 40)
        self.assertEqual((self.directory / "checkpoint.json").read_bytes(), before)

    def test_outstanding_request_survives_separate_process(self):
        self.inventory()
        original = self.next(limit=1)[0]
        script = ("import sys,json;sys.path.insert(0,sys.argv[1]);import chai_collect as c;"
                  "print(json.dumps(c.step(sys.argv[2],limit=1)))")
        reopened = subprocess.run(
            [sys.executable, "-B", "-c", script, str(SCRIPTS), str(self.directory)],
            check=True, text=True, capture_output=True)
        restored = json.loads(reopened.stdout)["requests"][0]
        self.assertEqual(restored, original)

    def test_interrupted_comment_paging_resumes_at_actual_offset(self):
        self.inventory()
        focused = ["ALPHA-1"]
        first_detail, first_comments = self.next(limit=2, issue_keys=focused)
        self.assertEqual(first_detail["operation"], "details")
        self.answer(first_detail, details("ALPHA-1"))
        self.answer(first_comments, comments("ALPHA-1", 0))
        before = C.verify(self.directory)
        script = ("import sys,json;sys.path.insert(0,sys.argv[1]);import chai_collect as c;"
                  "print(json.dumps({'verify':c.verify(sys.argv[2]),"
                  "'next':c.step(sys.argv[2],issue_keys=['ALPHA-1'])}))")
        reopened = subprocess.run(
            [sys.executable, "-B", "-c", script, str(SCRIPTS), str(self.directory)],
            check=True, text=True, capture_output=True)
        recovered = json.loads(reopened.stdout)
        self.assertEqual(recovered["verify"]["evidence_digest"], before["evidence_digest"])
        request = recovered["next"]["requests"][0]
        self.assertEqual(request["operation"], "comments")
        self.assertEqual(request["args"]["offset"], 2)
        self.answer(request, comments("ALPHA-1", 2))
        self.assertEqual(C.status(self.directory, issue_keys=focused)["status"], "complete")
        self.assertEqual(C.status(self.directory)["status"], "collecting")

    def test_changed_comment_total_rejected(self):
        self.inventory()
        for req in self.next(limit=2, issue_keys=["ALPHA-1"]):
            self.answer(req, details("ALPHA-1") if req["operation"] == "details"
                        else comments("ALPHA-1", 0))
        req = self.next(issue_keys=["ALPHA-1"])[0]
        result = self.answer(req, comments("ALPHA-1", 2, total=4))
        self.assertEqual(result["ingestion"], "rejected")
        self.assertIn("total changed", result["reason"])

    def test_duplicate_comment_id_across_pages_rejected(self):
        self.inventory()
        for req in self.next(limit=2, issue_keys=["ALPHA-1"]):
            self.answer(req, details("ALPHA-1") if req["operation"] == "details"
                        else comments("ALPHA-1", 0))
        req = self.next(issue_keys=["ALPHA-1"])[0]
        result = self.answer(req, comments("ALPHA-1", 2).replace("ID: 102", "ID: 100"))
        self.assertEqual(result["ingestion"], "rejected")
        self.assertIn("previously collected ID", result["reason"])

    def test_unavailable_comments_preserve_gap_and_other_work_finishes(self):
        self.inventory()
        for req in self.next(limit=2, issue_keys=["ALPHA-1"]):
            if req["operation"] == "comments":
                self.answer(req, "Read forbidden by source", failure={
                    "kind": "unavailable", "reason": "Observed read denial for this comments operation"})
            else:
                self.answer(req, details("ALPHA-1"))
        self.assertEqual(C.status(self.directory, issue_keys=["ALPHA-1"])["status"],
                         "complete_with_source_limits")
        self.complete(["BETA-2", "GAMMA-3"])
        self.assertEqual(C.status(self.directory)["status"], "complete_with_source_limits")

    def test_authentication_failure_stops_new_reads(self):
        self.inventory()
        req = self.next(limit=1)[0]
        self.answer(req, "Authentication rejected", failure={
            "kind": "authentication", "reason": "Observed authentication failure"})
        result = C.step(self.directory)
        self.assertFalse(result["requests"])
        self.assertEqual(result["next_action"], "capability_gap")

    def test_complete_remote_links_come_from_full_issue_not_parent_or_excerpt(self):
        parsed = C.parse_details(details("ALPHA-1"), "ALPHA-1")
        self.assertEqual([r["url"] for r in parsed["remote_links"]], ["https://example.invalid/pull/7"])
        self.assertNotIn("OTHER-9", str(parsed["remote_links"]))
        with self.assertRaises(C.ChaiCollectionError):
            C.parse_details("Remote Links:\n- Proposal | https://example.invalid/pull/7", "ALPHA-1",
                            links_only=True)

    def test_missing_remote_section_is_unknown_not_empty(self):
        text = details("ALPHA-1").replace(
            "Remote Links:\n- Proposal | https://example.invalid/pull/7\n", "")
        self.assertIsNone(C.parse_details(text, "ALPHA-1")["remote_links"])
        with self.assertRaises(C.ChaiCollectionError):
            C.parse_details(text, "ALPHA-1", links_only=True)

    def test_explicit_no_remote_links_is_valid(self):
        self.assertEqual(C.parse_details(details("ALPHA-1", False), "ALPHA-1")["remote_links"], [])

    def test_truncated_detail_is_not_accepted_as_complete(self):
        with self.assertRaises(C.ChaiCollectionError):
            C.parse_details(details("ALPHA-1").split("Comments:")[0], "ALPHA-1")
        with self.assertRaises(C.ChaiCollectionError):
            C.parse_details(details("ALPHA-1") + "\nResponse was truncated", "ALPHA-1")

    def test_comment_parser_rejects_missing_bodies_ids_order_and_range(self):
        for malformed in (
            comments("ALPHA-1", 0).replace("oldest first", "newest first"),
            comments("ALPHA-1", 0).replace("1–2 of 3", "2–3 of 3"),
            comments("ALPHA-1", 0).replace("Comment ID: 101", "Missing ID"),
            comments("ALPHA-1", 0).replace("2031-01-02T10:00:00Z", ""),
        ):
            with self.subTest(malformed=malformed):
                with self.assertRaises(C.ChaiCollectionError):
                    C.parse_comments(malformed, "ALPHA-1", 0)

    def test_zero_comments_and_no_invented_raw_pagination(self):
        parsed = C.parse_comments(comments("ALPHA-1", 0, 0), "ALPHA-1", 0)
        self.assertEqual(parsed["comments"], [])
        self.assertIsNone(parsed["next_offset"])
        self.assertNotIn("startAt", parsed)

    def test_exports_map_to_existing_analysis_controller_without_review_promotion(self):
        self.inventory()
        self.complete()
        exported = C.export_analysis(self.directory, batch_size=2)
        self.assertEqual(exported["status"], "complete")
        inventory = json.loads(Path(exported["exports"]["inventory.json"]).read_text())
        seed = json.loads(Path(exported["exports"]["analysis-seed.json"]).read_text())
        prepared = R.prepare_resume(inventory, seed, selection_ref="private-thread:resume",
                                    inventory_ref="disk:inventory", checkpoint_ref="disk:analysis-seed",
                                    workflow_commit=PIN)
        self.assertEqual(prepared["status"], "mapped", prepared)
        self.assertTrue(all(r["state"] == "Not started" for r in prepared["manifest"]["reviews"]))
        decision = CONTROL.plan_run(prepared["manifest"])
        self.assertEqual(decision["next_action"], "review_batch")
        self.assertFalse(decision["may_render_report"])
        self.assertEqual(len([p for p in exported["exports"] if p.startswith("analysis-batch-")]), 2)

    def test_outstanding_id_is_returned_before_new_work_in_another_project(self):
        self.inventory()
        requests = self.next(limit=2)
        self.answer(requests[0], details(requests[0]["args"]["issue_key"]))
        outstanding = requests[1]
        self.assertEqual(self.next(limit=1)[0], outstanding)

    def test_shortened_stored_field_is_a_gap_not_a_complete_description(self):
        text = details("ALPHA-1").replace(
            "Complete description with https://example.invalid/design",
            "First sentence … (shortened; stored as result-value-1)")
        with self.assertRaises(C.ChaiCollectionError):
            C.parse_details(text, "ALPHA-1")

    def test_invalid_failure_metadata_does_not_change_state(self):
        request = self.next()[0]
        before = (self.directory / "checkpoint.json").read_bytes()
        with self.assertRaises(C.ChaiCollectionError):
            self.answer(request, "error", failure="unavailable")
        self.assertEqual((self.directory / "checkpoint.json").read_bytes(), before)

    def test_private_file_permissions(self):
        self.inventory()
        for path in self.directory.rglob("*"):
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o700 if path.is_dir() else 0o600)


def numbered_comments(key, offset, total=5, local_numbers=True):
    end = min(offset + 2, total)
    prefix = (
        "Latest Jira State:\n[%s] Fictional work\nType: Story | Status: In Progress\n"
        "Parent: OTHER-9 | https://jira.example.invalid/browse/OTHER-9\n"
        "Linked Jira Issues:\n- relates to: THIRD-7 (Relates)\n"
        "Description:\nReferences to FOURTH-11 are ordinary issue context.\n"
        "Comments: %d total; showing %d oldest first:\n") % (key, total, end - offset)
    return prefix + "\n\n".join(
        "%d. (comment id %d, 2031-01-02T10:00:00Z, Fictional Reader) Full body %d.\n"
        "   Another reference FIFTH-3 must not change issue identity." % (
            i - offset + 1 if local_numbers else i + 1, 100 + i, i)
        for i in range(offset, end))


class LiveRenderingRegressionTests(ChaiHarness):
    def test_numbered_records_parent_and_related_keys_are_not_primary_identity(self):
        parsed = C.parse_comments(numbered_comments("ALPHA-1", 0), "ALPHA-1", 0)
        self.assertEqual([c["id"] for c in parsed["comments"]], ["100", "101"])
        self.assertEqual(parsed["total"], 5)
        self.assertEqual(parsed["next_offset"], 2)
        self.assertIn("FIFTH-3", parsed["comments"][1]["rendered_block"])
        self.assertIn("requested-offset", parsed["pagination_basis"])

    def test_range_less_later_pages_accept_local_or_global_ordinals(self):
        for local in (True, False):
            with self.subTest(local=local):
                page = C.parse_comments(numbered_comments("ALPHA-1", 2, local_numbers=local),
                                        "ALPHA-1", 2)
                self.assertEqual(page["next_offset"], 4)
        terminal = C.parse_comments(numbered_comments("ALPHA-1", 4), "ALPHA-1", 4)
        self.assertEqual([c["id"] for c in terminal["comments"]], ["104"])
        self.assertIsNone(terminal["next_offset"])

    def test_paging_metadata_comes_from_comments_header_only(self):
        text = numbered_comments("ALPHA-1", 0).replace(
            "References to FOURTH-11 are ordinary issue context.",
            "Example from another source: 22 total, newest first; showing 7.")
        parsed = C.parse_comments(text, "ALPHA-1", 0)
        self.assertEqual(parsed["total"], 5)
        self.assertEqual(parsed["next_offset"], 2)

    def test_primary_identity_is_still_checked(self):
        with self.assertRaisesRegex(C.ChaiCollectionError, "primary issue"):
            C.parse_comments(numbered_comments("BETA-2", 0), "ALPHA-1", 0)

    def test_numbered_records_in_description_do_not_become_comment_rows(self):
        text = numbered_comments("ALPHA-1", 0).replace(
            "References to FOURTH-11 are ordinary issue context.",
            "1. (comment id 9999, 2031-01-01T00:00:00Z, Example) Documentation only.")
        parsed = C.parse_comments(text, "ALPHA-1", 0)
        self.assertEqual([c["id"] for c in parsed["comments"]], ["100", "101"])

    def test_range_less_page_still_checks_shown_total_ids_and_order(self):
        original = numbered_comments("ALPHA-1", 0)
        for text in (
            original.replace("showing 2", "showing 3"),
            original.replace("5 total", "1 total"),
            original.replace("2. (comment id 101", "2. (comment id 100"),
            original.replace("2. (comment id", "4. (comment id"),
            original.replace("oldest first", "newest first"),
            original.replace("comment id 101", "comment id unreadable"),
        ):
            with self.subTest(text=text):
                with self.assertRaises(C.ChaiCollectionError):
                    C.parse_comments(text, "ALPHA-1", 0)

    def legacy_rejected_page(self):
        from unittest.mock import patch
        self.inventory()
        for request in self.next(limit=2, issue_keys=["ALPHA-1"]):
            if request["operation"] == "details":
                self.answer(request, details("ALPHA-1"))
            else:
                source = request
                with patch.object(C, "parse_comments", side_effect=C.ChaiCollectionError("legacy parser layout rejection")):
                    self.answer(request, numbered_comments("ALPHA-1", 0))
        retry = self.next(limit=1, issue_keys=["ALPHA-1"])[0]
        checkpoint = self.directory / "checkpoint.json"
        state = json.loads(checkpoint.read_text())
        state["version"] = "chai-collector-v1"
        checkpoint.write_text(json.dumps(state))
        return source, retry

    def test_upgrade_and_disk_only_reuse_preserve_sources_and_original_rejection(self):
        source, retry = self.legacy_rejected_page()
        before = C.verify(self.directory)
        original_bytes = (self.directory / "checkpoint.json").read_bytes()
        upgrade = C.upgrade_checkpoint(self.directory, from_commit=PIN, workflow_commit="b" * 40)
        self.assertTrue(upgrade["upgraded"])
        self.assertEqual(Path(upgrade["backup_path"]).read_bytes(), original_bytes)
        result = C.reuse_saved(self.directory, source_request_id=source["id"], request_id=retry["id"])
        self.assertEqual(result["ingestion"], "accepted", result)
        state = json.loads((self.directory / "checkpoint.json").read_text())
        self.assertEqual(state["requests"][source["id"]]["state"], "rejected")
        self.assertEqual(state["requests"][retry["id"]]["reused_from"], source["id"])
        self.assertEqual(state["workflow_commit"], "b" * 40)
        after = C.verify(self.directory)
        self.assertEqual(after["evidence_digest"], before["evidence_digest"])
        self.assertEqual(after["sources_verified"], before["sources_verified"])
        self.assertEqual(self.next(limit=1, issue_keys=["ALPHA-1"])[0]["args"]["offset"], 2)
        self.assertTrue(C.reuse_saved(self.directory, source_request_id=source["id"],
                                     request_id=retry["id"])["replayed"])
        self.assertFalse(C.upgrade_checkpoint(self.directory, from_commit=PIN,
                                             workflow_commit="b" * 40)["upgraded"])

    def test_upgrade_preserves_already_accepted_legacy_comment_pages(self):
        self.inventory()
        for request in self.next(limit=2, issue_keys=["ALPHA-1"]):
            self.answer(request, details("ALPHA-1") if request["operation"] == "details"
                        else comments("ALPHA-1", 0))
        checkpoint = self.directory / "checkpoint.json"
        state = json.loads(checkpoint.read_text())
        state["version"] = "chai-collector-v1"
        checkpoint.write_text(json.dumps(state))
        before = C.verify(self.directory)
        C.upgrade_checkpoint(self.directory, from_commit=PIN, workflow_commit="b" * 40)
        self.assertEqual(C.verify(self.directory)["evidence_digest"], before["evidence_digest"])
        self.assertEqual(self.next(limit=1, issue_keys=["ALPHA-1"])[0]["args"]["offset"], 2)

    def test_old_checkpoint_needs_explicit_upgrade_before_progress(self):
        source, retry = self.legacy_rejected_page()
        original = (self.directory / "checkpoint.json").read_bytes()
        with self.assertRaisesRegex(C.ChaiCollectionError, "upgrade_checkpoint"):
            C.step(self.directory)
        with self.assertRaisesRegex(C.ChaiCollectionError, "upgrade_checkpoint"):
            C.reuse_saved(self.directory, source_request_id=source["id"], request_id=retry["id"])
        self.assertEqual((self.directory / "checkpoint.json").read_bytes(), original)

    def test_upgrade_wrong_pin_preserves_checkpoint(self):
        self.legacy_rejected_page()
        original = (self.directory / "checkpoint.json").read_bytes()
        with self.assertRaises(C.ChaiCollectionError):
            C.upgrade_checkpoint(self.directory, from_commit="c" * 40, workflow_commit="b" * 40)
        self.assertEqual((self.directory / "checkpoint.json").read_bytes(), original)

    def test_reuse_refuses_a_different_issue_or_comment_offset(self):
        source, retry = self.legacy_rejected_page()
        C.upgrade_checkpoint(self.directory, from_commit=PIN, workflow_commit="b" * 40)
        other = self.next(limit=1, issue_keys=["BETA-2"])[0]
        with self.assertRaises(C.ChaiCollectionError):
            C.reuse_saved(self.directory, source_request_id=source["id"], request_id=other["id"])
        C.reuse_saved(self.directory, source_request_id=source["id"], request_id=retry["id"])
        offset_two = self.next(limit=1, issue_keys=["ALPHA-1"])[0]
        with self.assertRaises(C.ChaiCollectionError):
            C.reuse_saved(self.directory, source_request_id=source["id"], request_id=offset_two["id"])

    def test_numbered_page_recovery_finishes_with_exact_total_unique_ids(self):
        self.inventory()
        for _ in range(12):
            requests = self.next(limit=2, issue_keys=["ALPHA-1"])
            if not requests:
                break
            for request in requests:
                payload = (numbered_comments("ALPHA-1", request["args"]["offset"])
                           if request["operation"] == "comments" else details("ALPHA-1"))
                result = self.answer(request, payload)
                self.assertEqual(result["ingestion"], "accepted", result)
        state = json.loads((self.directory / "checkpoint.json").read_text())
        pages = [r["parsed"] for r in state["requests"].values()
                 if r["state"] == "accepted" and r["operation"] == "comments"]
        self.assertEqual([p["offset"] for p in pages], [0, 2, 4])
        self.assertEqual(len({c["id"] for p in pages for c in p["comments"]}), 5)
        self.assertEqual(C.status(self.directory, issue_keys=["ALPHA-1"])["status"], "complete")


def renderer_footer(next_offset, total):
    return ('\n\n%d newer comments not shown. Next page: comment_offset=%d, '
            'comment_order="oldest" (comment_limit up to 20).') % (total - next_offset, next_offset)


def rendered_page(key, offset, total=9):
    page = numbered_comments(key, offset, total)
    end = min(offset + 2, total)
    return page + (renderer_footer(end, total) if end < total else "")


class RendererFooterTests(ChaiHarness):
    def test_observed_final_footer_is_removed_on_every_nonfinal_page(self):
        for offset in (0, 2, 4, 6):
            with self.subTest(offset=offset):
                raw = rendered_page("ALPHA-1", offset)
                parsed = C.parse_comments(raw, "ALPHA-1", offset)
                clean = C.parse_comments(numbered_comments("ALPHA-1", offset, 9), "ALPHA-1", offset)
                self.assertEqual(parsed, clean)
                self.assertTrue(raw.endswith(renderer_footer(offset + 2, 9)))
        final = rendered_page("ALPHA-1", 8)
        self.assertEqual(C.parse_comments(final, "ALPHA-1", 8)["next_offset"], None)

    def test_footer_words_inside_authored_content_are_preserved(self):
        authored = ('A renderer example follows:\n\n' + renderer_footer(2, 9).lstrip("\n")
                    + '\nThis sentence remains authored content.\nNext offset: 999')
        raw = numbered_comments("ALPHA-1", 0, 9) + "\n" + authored + renderer_footer(2, 9)
        body = C.parse_comments(raw, "ALPHA-1", 0)["comments"][-1]["rendered_block"]
        self.assertIn(authored, body)
        self.assertEqual(body.count("newer comments not shown."), 1)

    def test_quoted_or_indented_footer_example_is_not_stripped(self):
        for prefix in ("> ", "    ", '"'):
            with self.subTest(prefix=prefix):
                example = prefix + renderer_footer(2, 9).lstrip("\n")
                raw = numbered_comments("ALPHA-1", 0, 9) + "\n\n" + example
                parsed = C.parse_comments(raw, "ALPHA-1", 0)
                self.assertTrue(parsed["comments"][-1]["rendered_block"].endswith(example))

    def test_author_trailing_spaces_before_renderer_separator_are_preserved(self):
        raw = numbered_comments("ALPHA-1", 0, 9) + "   " + renderer_footer(2, 9)
        parsed = C.parse_comments(raw, "ALPHA-1", 0)
        self.assertTrue(parsed["comments"][-1]["rendered_block"].endswith("   "))

    def test_footer_offsets_remaining_count_order_and_finality_are_checked(self):
        raw = rendered_page("ALPHA-1", 0)
        invalid = (
            raw.replace("comment_offset=2", "comment_offset=4"),
            raw.replace("7 newer", "6 newer"),
            raw.replace('comment_order="oldest"', 'comment_order="newest"'),
            rendered_page("ALPHA-1", 8) + renderer_footer(9, 9),
            raw.replace("comment_limit up to 20", "comment_limit up to 50"),
        )
        for value in invalid:
            with self.subTest(value=value):
                with self.assertRaises(C.ChaiCollectionError):
                    C.parse_comments(value, "ALPHA-1", 8 if "0 newer" in value else 0)

    def legacy_completed_checkpoint(self):
        """Create v1.1's accepted cache shape over ORIGINAL retained renderer responses."""
        self.inventory()
        focus = ["ALPHA-1", "BETA-2"]
        for _ in range(15):
            requests = self.next(limit=2, issue_keys=focus)
            if not requests:
                break
            for request in requests:
                key = request["args"]["issue_key"]
                payload = (rendered_page(key, request["args"]["offset"], 9 if key == "ALPHA-1" else 1)
                           if request["operation"] == "comments" else details(key))
                self.assertEqual(self.answer(request, payload)["ingestion"], "accepted")
        path = self.directory / "checkpoint.json"
        state = json.loads(path.read_text())
        changes = []
        for request in state["requests"].values():
            if request["state"] == "accepted" and request["operation"] == "comments":
                parsed = request["parsed"]
                if parsed["next_offset"] is not None:
                    parsed["comments"][-1]["rendered_block"] += renderer_footer(
                        parsed["next_offset"], parsed["total"])
                    request["parsed_sha256"] = C.digest(C.packed(parsed))
                    changes.append(request["id"])
        state["version"] = "chai-collector-v1.1"
        path.write_bytes(C.packed(state))
        return changes, deepcopy(state), path.read_bytes()

    def test_repair_changes_only_four_cached_suffixes_and_preserves_all_progress(self):
        expected_ids, before, original = self.legacy_completed_checkpoint()
        raw_files = {p.name: p.read_bytes() for p in (self.directory / "payloads").iterdir()}
        with self.assertRaisesRegex(C.ChaiCollectionError, "reparsed source differs"):
            C.verify(self.directory)
        result = C.repair_comment_footers(self.directory, from_commit=PIN, workflow_commit="b" * 40)
        self.assertEqual(result["repaired_request_ids"], expected_ids)
        self.assertEqual(len(expected_ids), 4)
        self.assertEqual(Path(result["backup_path"]).read_bytes(), original)
        self.assertEqual(result["backup_sha256"], C.digest(original))
        self.assertEqual(raw_files, {p.name: p.read_bytes() for p in (self.directory / "payloads").iterdir()})
        after = json.loads((self.directory / "checkpoint.json").read_text())
        for field in ("run_id", "inputs", "inventory", "tasks", "sources", "next_request"):
            self.assertEqual(after[field], before[field])
        for identifier, request in before["requests"].items():
            if identifier in expected_ids:
                expected = deepcopy(request)
                updated = after["requests"][identifier]
                old_last = expected["parsed"]["comments"][-1]["rendered_block"]
                suffix = renderer_footer(expected["parsed"]["next_offset"], expected["parsed"]["total"])
                self.assertEqual(updated["parsed"]["comments"][-1]["rendered_block"], old_last.removesuffix(suffix))
                expected["parsed"] = updated["parsed"]
                expected["parsed_sha256"] = updated["parsed_sha256"]
                expected["parsed_revisions"] = updated["parsed_revisions"]
                self.assertEqual(updated, expected)
            else:
                self.assertEqual(after["requests"][identifier], request)
        receipt = C.verify(self.directory)
        self.assertEqual(receipt["evidence_digest"], C.digest(C.packed(before["sources"])))
        self.assertEqual(C.status(self.directory, issue_keys=["ALPHA-1", "BETA-2"])["status"], "complete")
        self.assertEqual(C.status(self.directory)["source_tasks"]["pending"], 3)

    def test_repair_is_idempotent_and_verifies_again_in_fresh_process(self):
        self.legacy_completed_checkpoint()
        C.repair_comment_footers(self.directory, from_commit=PIN, workflow_commit="b" * 40)
        original = (self.directory / "checkpoint.json").read_bytes()
        repeated = C.repair_comment_footers(self.directory, from_commit=PIN, workflow_commit="b" * 40)
        self.assertFalse(repeated["repair_applied"])
        self.assertEqual((self.directory / "checkpoint.json").read_bytes(), original)
        script = ("import sys,json;sys.path.insert(0,sys.argv[1]);import chai_collect as c;"
                  "print(json.dumps(c.verify(sys.argv[2])))")
        process = subprocess.run([sys.executable, "-B", "-c", script, str(SCRIPTS), str(self.directory)],
                                 text=True, capture_output=True, check=True)
        self.assertTrue(json.loads(process.stdout)["verified"])

    def test_repair_rejects_unrelated_cache_changes_even_with_updated_fingerprint(self):
        for operation in ("comments", "details"):
            with self.subTest(operation=operation):
                # Each subtest receives an independent private run.
                if (self.directory / "checkpoint.json").exists():
                    self.directory = Path(self.temporary.name) / ("private-" + operation)
                    self.start()
                self.legacy_completed_checkpoint()
                path = self.directory / "checkpoint.json"
                state = json.loads(path.read_text())
                request = next(r for r in state["requests"].values()
                               if r["state"] == "accepted" and r["operation"] == operation)
                if operation == "comments":
                    request["parsed"]["comments"][0]["rendered_block"] += "\nUnrelated alteration"
                else:
                    request["parsed"]["description"] += "\nUnrelated alteration"
                request["parsed_sha256"] = C.digest(C.packed(request["parsed"]))
                path.write_bytes(C.packed(state))
                before = path.read_bytes()
                with self.assertRaises(C.ChaiCollectionError):
                    C.repair_comment_footers(self.directory, from_commit=PIN, workflow_commit="b" * 40)
                self.assertEqual(path.read_bytes(), before)
                self.assertFalse(list(self.directory.glob("checkpoint-before-footer-repair-*")))

    def test_repair_rejects_corrupt_raw_source_and_wrong_pin_without_writing(self):
        self.legacy_completed_checkpoint()
        checkpoint = self.directory / "checkpoint.json"
        before = checkpoint.read_bytes()
        with self.assertRaises(C.ChaiCollectionError):
            C.repair_comment_footers(self.directory, from_commit="c" * 40, workflow_commit="b" * 40)
        self.assertEqual(checkpoint.read_bytes(), before)
        next((self.directory / "payloads").iterdir()).write_bytes(b"corrupt")
        with self.assertRaisesRegex(C.ChaiCollectionError, "hash/length"):
            C.repair_comment_footers(self.directory, from_commit=PIN, workflow_commit="b" * 40)
        self.assertEqual(checkpoint.read_bytes(), before)
        self.assertFalse(list(self.directory.glob("checkpoint-before-footer-repair-*")))


if __name__ == "__main__":
    unittest.main()
