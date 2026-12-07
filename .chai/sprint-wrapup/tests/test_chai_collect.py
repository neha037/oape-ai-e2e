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


class ChaiTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
