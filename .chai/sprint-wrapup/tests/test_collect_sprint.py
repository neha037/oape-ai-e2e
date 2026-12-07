"""Offline collector integration tests. All Jira identities and records are fictional."""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from email.message import Message
import importlib.util
import io
import json
from pathlib import Path
import sqlite3
import stat
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location("collector", SCRIPTS / "collect_sprint.py")
C = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(C)
RESUME_SPEC = importlib.util.spec_from_file_location("collector_resume", SCRIPTS / "resume_checkpoint.py")
R = importlib.util.module_from_spec(RESUME_SPEC)
RESUME_SPEC.loader.exec_module(R)


def sprint(number=3, board=17, close="2031-01-14T12:00:00Z"):
    return {"id": number, "name": "Example sprint", "state": "closed", "originBoardId": board,
            "startDate": "2031-01-01T00:00:00Z", "completeDate": close}


def issue(key, number):
    return {"id": str(number), "key": key, "fields": {
        "summary": "Fictional work", "project": {"key": key.rsplit("-", 1)[0]},
        "description": {"type": "doc", "content": [{"text": "https://example.com/older-proposal"}]},
    }}


class FakeJira:
    def __init__(self):
        self.calls = []
        self.fail = None
        self.search_transform = lambda page: page

    def request(self, method, path, *, query=None, body=None):
        self.calls.append((method, path, deepcopy(query), deepcopy(body)))
        if self.fail:
            failure = self.fail(method, path, query, body)
            if failure:
                raise failure
        if path.endswith("/board/17/sprint"):
            if query["startAt"] == 0:
                return {"startAt": 0, "maxResults": 2, "total": 3, "isLast": False,
                        "values": [sprint(1, close="2031-01-10T00:00:00Z"), sprint(2, board=99)]}
            return {"startAt": 2, "maxResults": 2, "total": 3, "isLast": True, "values": [sprint()]}
        if path == "/rest/agile/1.0/sprint/3":
            return sprint()
        if path == "/rest/api/3/search/jql":
            if body.get("nextPageToken") is None:
                page = {"issues": [issue("ALPHA-1", 101), issue("BETA-2", 102)],
                        "isLast": False, "nextPageToken": "opaque-next"}
            else:
                if body["nextPageToken"] != "opaque-next":
                    raise AssertionError("unexpected cursor")
                page = {"issues": [issue("GAMMA-3", 103)], "isLast": True}
            return self.search_transform(deepcopy(page))
        if path.endswith("/comment"):
            key = path.split("/")[-2]
            total = {"ALPHA-1": 3, "BETA-2": 0, "GAMMA-3": 1}[key]
            start = query["startAt"]
            count = min(2, max(total - start, 0))
            return {"startAt": start, "maxResults": 2, "total": total, "comments": [
                {"id": key + "-comment-" + str(n), "created": "2030-12-01T00:00:00Z",
                 "updated": "2030-12-02T00:00:00Z",
                 "body": "Older discovery lead https://example.com/from-comment"}
                for n in range(start, start + count)
            ]}
        if path.endswith("/remotelink"):
            return [{"id": 1, "object": {"url": "https://example.com/remote-proposal", "title": "Proposal"}}]
        raise AssertionError((method, path, query, body))


class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.store = C.Store(Path(self.directory.name) / "private")
        self.addCleanup(self.store.close)
        self.client = FakeJira()

    def new_run(self, selected=True):
        return self.store.create("https://jira.example.com", "https://jira.example.com",
                                 17, 3 if selected else None, 50, C.FIELDS)

    def collect(self, run, limit=None):
        return C.Collector(self.store, self.client).execute(run, limit)

    def test_latest_selection_pages_by_returned_rows_and_excludes_foreign_origins(self):
        run = self.new_run(selected=False)
        self.collect(run)
        offsets = [call[2]["startAt"] for call in self.client.calls if call[1].endswith("/board/17/sprint")]
        self.assertEqual(offsets, [0, 2])
        self.assertEqual(run["metadata"]["sprint"]["id"], 3)
        self.assertTrue(run["metadata"]["selection"]["latest_verified"])

    def test_explicit_sprint_skips_board_listing(self):
        run = self.new_run()
        self.collect(run)
        self.assertFalse(any(call[1].endswith("/board/17/sprint") for call in self.client.calls))
        self.assertFalse(run["metadata"]["selection"]["latest_verified"])

    def test_paused_run_resumes_only_unfinished_issues(self):
        run = self.new_run()
        self.collect(run, limit=1)
        self.assertEqual(run["status"], "paused")
        self.assertEqual(len(self.store.issues(run["id"])), 3)
        calls = len(self.client.calls)
        self.collect(self.store.run(run["id"]))
        resumed = self.client.calls[calls:]
        self.assertFalse(any("/ALPHA-1/" in call[1] for call in resumed))
        self.assertFalse(any(call[1].endswith("/search/jql") for call in resumed))
        self.assertEqual(self.store.run(run["id"])["status"], "complete")

    def test_inventory_cursor_is_saved_and_resumed_after_failure(self):
        run = self.new_run()
        self.client.fail = lambda method, path, query, body: (
            C.CollectionError("temporary search failure")
            if path.endswith("/search/jql") and body.get("nextPageToken") else None)
        with self.assertRaises(C.CollectionError):
            self.collect(run)
        self.assertEqual(len(self.store.issues(run["id"])), 2)
        calls = len(self.client.calls)
        self.client.fail = None
        self.collect(self.store.run(run["id"]))
        searches = [c for c in self.client.calls[calls:] if c[1].endswith("/search/jql")]
        self.assertEqual(len(searches), 1)
        self.assertEqual(searches[0][3]["nextPageToken"], "opaque-next")

    def test_comment_page_progress_survives_failure(self):
        run = self.new_run()
        self.client.fail = lambda method, path, query, body: (
            C.CollectionError("temporary comment failure")
            if path.endswith("/ALPHA-1/comment") and query["startAt"] == 2 else None)
        with self.assertRaises(C.CollectionError):
            self.collect(run)
        calls = len(self.client.calls)
        self.client.fail = None
        self.collect(self.store.run(run["id"]))
        offsets = [c[2]["startAt"] for c in self.client.calls[calls:] if c[1].endswith("/ALPHA-1/comment")]
        self.assertEqual(offsets, [2])
        self.assertEqual(len(self.store.pages(run["id"], "comments", "ALPHA-1")), 2)

    def test_cached_remote_links_are_reused_after_status_update_interruption(self):
        run = self.new_run()
        worker = C.Collector(self.store, self.client)
        worker.select(run)
        worker.inventory(run)
        with self.store.db:
            self.store.put_page(run["id"], "links", "ALPHA-1", 0, [])
        before = len(self.client.calls)
        worker.execute(run)
        self.assertFalse(any(c[1].endswith("/ALPHA-1/remotelink") for c in self.client.calls[before:]))

    def test_forbidden_source_is_limited_and_other_issues_continue(self):
        run = self.new_run()
        self.client.fail = lambda method, path, query, body: (
            C.CollectionError("Jira HTTP 403", status=403) if path.endswith("/ALPHA-1/comment") else None)
        self.collect(run)
        self.assertEqual(run["status"], "complete_with_source_limits")
        exported = C.export_run(self.store, run)
        self.assertEqual(exported["source_tasks"]["limited"], 1)
        bundle = json.loads(Path(exported["exports"]["bundle"]).read_text())
        first = next(row for row in bundle["records"] if row["key"] == "ALPHA-1")
        self.assertFalse(first["comments"]["complete"])
        self.assertEqual(first["comments"]["state"], "limited")
        pack = json.loads(Path(exported["exports"]["analysis_batches"][0]).read_text())
        self.assertFalse(pack["collection_complete"])
        self.assertTrue(pack["accessible_collection_finished"])

    def test_unauthorized_source_stops_without_marking_every_issue_limited(self):
        run = self.new_run()
        self.client.fail = lambda method, path, query, body: (
            C.CollectionError("Jira HTTP 401", status=401) if path.endswith("/comment") else None)
        with self.assertRaises(C.CollectionError):
            self.collect(run)
        self.assertEqual(run["status"], "failed")
        self.assertEqual(self.store.issues(run["id"])[0]["comments_state"], "failed")
        self.assertEqual(self.store.issues(run["id"])[1]["comments_state"], "pending")

    def test_cooldown_survives_restart(self):
        run = self.new_run()
        self.client.fail = lambda *args: C.CollectionError("rate limited", status=429, retry_at=time.time() + 60)
        with self.assertRaises(C.CollectionError):
            self.collect(run)
        before = len(self.client.calls)
        self.client.fail = None
        with self.assertRaisesRegex(C.CollectionError, "cooldown"):
            self.collect(self.store.run(run["id"]))
        self.assertEqual(before, len(self.client.calls))

    def test_duplicate_search_rows_cannot_complete_inventory(self):
        run = self.new_run()
        self.client.search_transform = lambda page: dict(page, issues=[issue("ALPHA-1", 101)]) if page["isLast"] else page
        with self.assertRaisesRegex(C.CollectionError, "repeated records"):
            self.collect(run)
        saved = self.store.run(run["id"])
        self.assertFalse(saved["metadata"]["inventory_complete"])
        self.assertEqual(len(self.store.issues(run["id"])), 2)

    def test_missing_terminal_proof_and_cursor_cycles_are_rejected(self):
        for mode in ("missing", "cycle"):
            run = self.new_run()
            def transform(page):
                if mode == "missing":
                    page.pop("isLast")
                elif page["isLast"]:
                    page.update(isLast=False, nextPageToken="opaque-next")
                return page
            self.client.search_transform = transform
            with self.assertRaises(C.CollectionError):
                self.collect(run)
            self.assertFalse(self.store.run(run["id"])["metadata"]["inventory_complete"])

    def test_comment_pages_reject_short_unfinished_pages_duplicate_ids_and_changed_totals(self):
        page = {"startAt": 0, "total": 3, "comments": [{"id": "a"}]}
        seen = set()
        self.assertEqual(C.Collector.comment_page(page, 0, None, seen), (1, 3))
        for candidate in (
            {"startAt": 1, "total": 3, "comments": []},
            {"startAt": 1, "total": 3, "comments": [{"id": "a"}]},
            {"startAt": 1, "total": 4, "comments": [{"id": "b"}]},
        ):
            with self.assertRaises(C.CollectionError):
                C.Collector.comment_page(candidate, 1, 3, {"a"})

    def test_exports_preserve_zero_comment_links_and_old_discovery_leads(self):
        run = self.new_run()
        self.collect(run)
        summary = C.export_run(self.store, run, batch_size=2)
        self.assertEqual(summary["analysis_status"], "not_started")
        self.assertEqual(len(summary["exports"]["analysis_batches"]), 2)
        bundle = json.loads(Path(summary["exports"]["bundle"]).read_text())
        beta = next(r for r in bundle["records"] if r["key"] == "BETA-2")
        alpha = next(r for r in bundle["records"] if r["key"] == "ALPHA-1")
        self.assertEqual(beta["comments"]["comments"], [])
        self.assertTrue(beta["comments"]["complete"])
        self.assertIn("https://example.com/remote-proposal", beta["source_urls"])
        self.assertIn("https://example.com/from-comment", alpha["source_urls"])
        self.assertEqual(len(alpha["comments"]["comments"]), 3)
        self.assertEqual(summary["projects"], {"ALPHA": 1, "BETA": 1, "GAMMA": 1})
        for path in (self.store.directory / "state.sqlite3", Path(summary["exports"]["bundle"])):
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.store.directory.stat().st_mode), 0o700)

    def test_native_inventory_export_maps_into_existing_analysis_checkpoint(self):
        run = self.new_run()
        self.collect(run)
        summary = C.export_run(self.store, run)
        inv = json.loads(Path(summary["exports"]["inventory"]).read_text())
        saved = {
            "schema": R.DIAGNOSTIC_SCHEMA,
            "fixture": {"site": run["site"], "board_id": 17, "sprint_id": 3, "sprint_name": "Example sprint",
                        "start": sprint()["startDate"], "actual_close": sprint()["completeDate"]},
            "scope": {"batch_a": ["ALPHA-1"], "batch_b": []},
            "review": {"ALPHA-1": {"state": "Reviewed to scope", "evidence_refs": ["https://example.com/verified"],
                                  "remaining_reads": [], "source_gaps": []}},
            "outcomes": [],
        }
        prepared = R.prepare_resume(inv, saved, selection_ref="explicit test fixture",
                                    inventory_ref="inventory.json", checkpoint_ref="checkpoint.json",
                                    workflow_commit="a" * 40)
        self.assertEqual(prepared["status"], "mapped", prepared)
        self.assertEqual(prepared["mapping_receipt"]["new_not_started"], 2)


    def test_missing_sprint_row_metadata_is_resolved_and_raw_receipts_preserved(self):
        original = self.client.request
        def request(method, path, **kwargs):
            value = original(method, path, **kwargs)
            if path.endswith("/board/17/sprint") and value["isLast"]:
                value["values"][0].pop("originBoardId")
            return value
        self.client.request = request
        run = self.new_run(selected=False)
        self.collect(run)
        raw = self.store.pages(run["id"], "sprints", 17)
        self.assertNotIn("originBoardId", raw[-1]["body"]["values"][0])
        self.assertEqual(len(self.store.pages(run["id"], "sprint-metadata", 17)), 1)
        self.assertTrue(run["metadata"]["selection"]["latest_verified"])

    def test_reexport_removes_only_stale_generated_batch_files(self):
        run = self.new_run()
        self.collect(run)
        summary = C.export_run(self.store, run, batch_size=1)
        directory = Path(summary["exports"]["bundle"]).parent
        unrelated = directory / "analysis-batch-notes.json"
        unrelated.write_text("{}")
        C.export_run(self.store, run, batch_size=15)
        self.assertEqual(len(list(directory.glob("analysis-batch-[0-9]*.json"))), 1)
        self.assertTrue(unrelated.exists())


    def test_nullable_remote_link_objects_do_not_break_evidence_exports(self):
        original = self.client.request
        def request(method, path, **kwargs):
            value = original(method, path, **kwargs)
            return [{"id": 1, "object": None}] if path.endswith("/remotelink") else value
        self.client.request = request
        run = self.new_run()
        self.collect(run)
        result = C.export_run(self.store, run)
        self.assertEqual(result["status"], "complete")
        self.assertTrue(Path(result["exports"]["bundle"]).exists())

    def test_state_selection_scope_and_new_snapshot_are_distinct(self):
        run = self.new_run()
        self.assertEqual(self.store.unfinished(run["site"], run["api_base"], 17, 3)["id"], run["id"])
        self.assertIsNone(self.store.unfinished(run["site"], run["api_base"], 17, None))
        self.collect(run)
        self.assertIsNone(self.store.unfinished(run["site"], run["api_base"], 17, 3))

    def test_concurrent_collectors_cannot_share_one_state_directory(self):
        with C.collector_lock(self.store.directory):
            with self.assertRaises(C.CollectionError):
                with C.collector_lock(self.store.directory):
                    self.fail("lock unexpectedly acquired")

    def test_active_or_foreign_explicit_sprints_are_rejected(self):
        for row in (dict(sprint(), state="active"), sprint(board=18)):
            with self.assertRaises(C.CollectionError):
                C.validate_sprint(row, 17, 3)


class TransportTests(unittest.TestCase):
    def test_scoped_routing_and_origin_validation(self):
        cloud = "00000000-0000-4000-8000-000000000001"
        self.assertEqual(C.api_origin("https://jira.example.com", cloud),
                         "https://api.atlassian.com/ex/jira/" + cloud)
        for value in ("http://jira.example.com", "https://secret@jira.example.com", "https://jira.example.com/path"):
            with self.assertRaises(C.CollectionError):
                C.site_origin(value)

    def test_read_only_boundary_and_redirects(self):
        client = C.JiraClient("https://jira.example.com", "Basic secret")
        with self.assertRaises(C.CollectionError):
            client.request("POST", "/rest/api/3/issue/ALPHA-1")
        with self.assertRaises(C.CollectionError):
            C.NoRedirects().redirect_request(None, None, 302, "", {}, "https://other.example.com")

    def test_http_errors_do_not_echo_secret_response_bodies(self):
        class Opener:
            def open(self, request, timeout):
                raise HTTPError(request.full_url, 401, "unauthorized", Message(), io.BytesIO(b"SECRET-IN-BODY"))
        client = C.JiraClient("https://jira.example.com", "Basic SECRET-IN-HEADER", opener=Opener())
        with self.assertRaises(C.CollectionError) as caught:
            client.request("GET", "/rest/api/3/myself")
        self.assertNotIn("SECRET", str(caught.exception))
        self.assertEqual(caught.exception.status, 401)

    def test_rate_limit_retries_and_long_cooldowns_are_bounded(self):
        class Opener:
            calls = 0
            delay = "0"
            def open(self, request, timeout):
                self.calls += 1
                if self.calls == 1:
                    headers = Message()
                    headers["Retry-After"] = self.delay
                    raise HTTPError(request.full_url, 429, "", headers, io.BytesIO())
                return io.BytesIO(b'{"ok":true}')
        opener, sleeps = Opener(), []
        client = C.JiraClient("https://jira.example.com", "Basic secret", opener=opener, sleeper=sleeps.append)
        self.assertEqual(client.request("GET", "/rest/api/3/myself"), {"ok": True})
        self.assertEqual(sleeps, [0])
        opener = Opener()
        opener.delay = "120"
        client = C.JiraClient("https://jira.example.com", "Basic secret", opener=opener, sleeper=sleeps.append)
        with self.assertRaises(C.CollectionError) as caught:
            client.request("GET", "/rest/api/3/myself")
        self.assertEqual(opener.calls, 1)
        self.assertGreater(caught.exception.retry_at, time.time())

    def test_network_retry_and_malformed_json(self):
        class Opener:
            calls = 0
            def open(self, request, timeout):
                self.calls += 1
                if self.calls == 1:
                    raise URLError("offline")
                return io.BytesIO(b"not-json")
        opener, sleeps = Opener(), []
        client = C.JiraClient("https://jira.example.com", "Basic secret", opener=opener, sleeper=sleeps.append)
        with self.assertRaisesRegex(C.CollectionError, "non-JSON"):
            client.request("GET", "/rest/api/3/myself")
        self.assertEqual(len(sleeps), 1)

    def test_secrets_are_prompted_without_being_saved(self):
        with patch.dict(C.os.environ, {}, clear=True), patch.object(C.sys.stdin, "isatty", return_value=True):
            with patch("builtins.input", return_value="user@example.com"), patch.object(C.getpass, "getpass", return_value="token"):
                self.assertTrue(C.credentials("basic").startswith("Basic "))
        with patch.dict(C.os.environ, {}, clear=True), patch.object(C.sys.stdin, "isatty", return_value=False):
            with self.assertRaises(C.CollectionError):
                C.credentials("basic")

    def test_bad_cli_integer_is_an_argument_error_not_a_traceback(self):
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as caught:
                C.parser().parse_args(["collect", "--board-id", "invalid"])
        self.assertEqual(caught.exception.code, 2)


class CliTests(unittest.TestCase):
    def test_collect_resume_status_and_offline_export(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(C.os.environ, {}, clear=True):
            common = ["--state-dir", directory]
            collect = common + ["collect", "--site", "https://jira.example.com", "--board-id", "17", "--sprint-id", "3"]
            fake = FakeJira()
            with patch.object(C, "credentials", return_value="Basic TEST-SECRET"), patch.object(C, "JiraClient", return_value=fake):
                out = io.StringIO()
                with redirect_stdout(out), redirect_stderr(io.StringIO()):
                    self.assertEqual(C.main(collect + ["--max-issues", "1"]), 0)
                first = json.loads(out.getvalue())
                self.assertEqual(first["status"], "paused")
                out = io.StringIO()
                with redirect_stdout(out), redirect_stderr(io.StringIO()):
                    self.assertEqual(C.main(collect), 0)
                final = json.loads(out.getvalue())
                self.assertEqual(final["run_id"], first["run_id"])
                self.assertEqual(final["status"], "complete")
            with patch.object(C, "credentials", side_effect=AssertionError("unexpected authentication")):
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(C.main(common + ["status", "--run-id", final["run_id"]]), 0)
                    self.assertEqual(C.main(common + ["export", "--run-id", final["run_id"]]), 0)
                    self.assertEqual(C.main(common + ["collect", "--resume", final["run_id"]]), 0)
            for path in Path(directory).rglob("*.json"):
                self.assertNotIn("TEST-SECRET", path.read_text())
            self.assertNotIn(b"TEST-SECRET", (Path(directory) / "state.sqlite3").read_bytes())


    def test_empty_or_relative_xdg_state_home_keeps_default_outside_the_checkout(self):
        for value in ("", "relative-state"):
            with patch.dict(C.os.environ, {"XDG_STATE_HOME": value}, clear=True):
                args = C.parser().parse_args(["status"])
                self.assertEqual(args.state_dir, Path.home() / ".local/state/sprint-wrapup-bot/collector")

    def test_status_without_existing_state_needs_no_credentials_or_new_files(self):
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(io.StringIO()):
            state = Path(directory) / "not-created"
            self.assertEqual(C.main(["--state-dir", str(state), "status"]), 0)
            self.assertFalse(state.exists())


if __name__ == "__main__":
    unittest.main()
