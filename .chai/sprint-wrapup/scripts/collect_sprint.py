#!/usr/bin/env python3
"""Resumable, read-only Jira Cloud collector (Python 3.10+, Unix).

Uses Jira REST directly; no browser, MCP process, Chai invocation or third-party
Python packages. Secrets are read from environment or hidden interactive input
and are never written to state/export files. See ../COLLECTOR.md for commands.
"""

import argparse
import base64
from collections import Counter, defaultdict, deque
from contextlib import contextmanager
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import fcntl
import getpass
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import sqlite3
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import uuid

from run_control import inspect_selection, inspect_sprint_pages

VERSION = "collector-v1"
ISSUE_KEY = re.compile(r"[A-Z][A-Z0-9_]*-[1-9][0-9]*")
FIELDS = [
    "summary", "description", "project", "issuetype", "status", "parent",
    "issuelinks", "labels", "components", "fixVersions", "created", "updated",
    "resolutiondate",
]
DONE = ("complete", "limited")
TERMINAL = ("complete", "complete_with_source_limits")
MAX_RESPONSE = 20 * 1024 * 1024


def utc_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class CollectionError(Exception):
    def __init__(self, message, *, status=None, retry_at=None):
        super().__init__(message)
        self.status, self.retry_at = status, retry_at


def require(condition, message):
    if not condition:
        raise CollectionError(message)


def positive(value):
    try:
        require(not isinstance(value, bool) and int(value) > 0, "expected a positive integer")
        return int(value)
    except (ValueError, TypeError):
        raise CollectionError("expected a positive integer") from None


def site_origin(value):
    require(isinstance(value, str), "provide --site or JIRA_BASE_URL")
    parsed = urlsplit(value)
    require(parsed.scheme == "https" and parsed.hostname and not parsed.username
            and not parsed.password and parsed.path in ("", "/")
            and not parsed.query and not parsed.fragment, "--site must be an HTTPS origin")
    return "https://" + parsed.netloc.lower()


def api_origin(site, cloud_id=None):
    if cloud_id:
        try:
            cloud_id = str(uuid.UUID(cloud_id))
        except (ValueError, AttributeError):
            raise CollectionError("cloud ID must be a UUID") from None
        return "https://api.atlassian.com/ex/jira/" + cloud_id
    return site_origin(site)


def private_dir(path):
    path = Path(path).expanduser()
    require(not path.is_symlink(), "state/output directory must not be a symlink")
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.chmod(0o700)
    return path


def atomic_json(path, value):
    path = Path(path)
    private_dir(path.parent)
    fd, temporary = tempfile.mkstemp(prefix="." + path.name + "-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


@contextmanager
def collector_lock(directory):
    directory = private_dir(directory)
    path = directory / "collector.lock"
    require(not path.is_symlink(), "collector lock must not be a symlink")
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    with os.fdopen(fd, "a+") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise CollectionError("another collector is using this state directory") from None
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise CollectionError("HTTP redirect refused; check the configured Jira API origin", status=code)


def retry_delay(value, attempt, now=None):
    now = time.time() if now is None else now
    if value:
        try:
            return max(0.0, float(value))
        except ValueError:
            try:
                return max(0.0, parsedate_to_datetime(value).timestamp() - now)
            except (ValueError, TypeError, OverflowError):
                pass
    return min(2 ** attempt, 30)


class JiraClient:
    def __init__(self, base, authorization, *, timeout=30, retries=3, max_wait=30,
                 opener=None, sleeper=time.sleep, progress=None):
        self.base, self.authorization = base.rstrip("/"), authorization
        self.timeout, self.retries, self.max_wait = timeout, retries, max_wait
        self.opener = opener or build_opener(NoRedirects())
        self.sleeper, self.progress = sleeper, progress or (lambda message: None)

    def request(self, method, path, *, query=None, body=None):
        # POST is used only by Jira's enhanced, read-only JQL search operation.
        require(method == "GET" or (method == "POST" and path == "/rest/api/3/search/jql"),
                "collector permits only GET and the read-only JQL search POST")
        require(path.startswith(("/rest/agile/1.0/", "/rest/api/3/"))
                and "?" not in path and "#" not in path and ".." not in path,
                "invalid Jira REST path")
        url = self.base + path + ("?" + urlencode(query) if query else "")
        headers = {"Authorization": self.authorization, "Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = Request(url, data=data, headers=headers, method=method)
        for attempt in range(self.retries + 1):
            try:
                with self.opener.open(request, timeout=self.timeout) as response:
                    raw = response.read(MAX_RESPONSE + 1)
                require(len(raw) <= MAX_RESPONSE, "Jira response exceeds size limit; use a smaller page size")
                try:
                    payload = json.loads(raw)
                except (ValueError, UnicodeDecodeError):
                    raise CollectionError("Jira returned a non-JSON response") from None
                require(not isinstance(payload, dict) or not (
                    payload.get("errorMessages") or payload.get("errors")), "Jira returned an error document")
                return payload
            except HTTPError as error:
                code = error.code
                delay = retry_delay(error.headers.get("Retry-After"), attempt)
                error.close()
                if code not in (429, 500, 502, 503, 504):
                    raise CollectionError("Jira HTTP " + str(code) + " for " + method + " " + path,
                                          status=code) from None
            except (URLError, TimeoutError, socket.timeout, ConnectionError, OSError):
                code, delay = None, retry_delay(None, attempt)
            if attempt >= self.retries or delay > self.max_wait:
                message = "Jira request exhausted retries" if code is None else "Jira HTTP " + str(code) + "; retry later"
                raise CollectionError(message, status=code, retry_at=time.time() + delay) from None
            self.progress("Retrying Jira read after %.1f seconds" % delay)
            self.sleeper(delay)
        raise AssertionError("unreachable")


class Store:
    def __init__(self, directory):
        self.directory = private_dir(directory)
        path = self.directory / "state.sqlite3"
        require(not path.is_symlink(), "state database must not be a symlink")
        fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
        os.close(fd)
        path.chmod(0o600)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        require(version in (0, 1), "unsupported collector state schema")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY, site TEXT NOT NULL, api_base TEXT NOT NULL,
                board_id INTEGER NOT NULL, requested_sprint INTEGER,
                status TEXT NOT NULL, phase TEXT NOT NULL,
                metadata TEXT NOT NULL, error TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS pages (
                run_id TEXT NOT NULL REFERENCES runs(id), kind TEXT NOT NULL,
                owner TEXT NOT NULL, position TEXT NOT NULL, body TEXT NOT NULL, fetched_at TEXT NOT NULL,
                PRIMARY KEY(run_id,kind,owner,position)
            );
            CREATE TABLE IF NOT EXISTS issues (
                run_id TEXT NOT NULL REFERENCES runs(id), key TEXT NOT NULL,
                issue_id TEXT NOT NULL, project TEXT NOT NULL, body TEXT NOT NULL,
                comments_state TEXT NOT NULL DEFAULT 'pending',
                links_state TEXT NOT NULL DEFAULT 'pending',
                comments_error TEXT, links_error TEXT,
                PRIMARY KEY(run_id,key), UNIQUE(run_id,issue_id)
            );
            PRAGMA user_version=1;
        """)

    def close(self):
        self.db.close()

    def run(self, run_id):
        row = self.db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        require(row is not None, "unknown collector run ID")
        result = dict(row)
        result["metadata"] = json.loads(result["metadata"])
        return result

    def create(self, site, base, board, sprint_id, page_size, fields):
        run_id, now = uuid.uuid4().hex, utc_now()
        metadata = {"page_size": page_size, "fields": fields, "inventory_complete": False}
        with self.db:
            self.db.execute("INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                            (run_id, site, base, board, sprint_id, "running", "selection",
                             json.dumps(metadata), None, now, now))
        return self.run(run_id)

    def unfinished(self, site, base, board, sprint_id):
        row = self.db.execute(
            "SELECT id FROM runs WHERE site=? AND api_base=? AND board_id=? "
            "AND requested_sprint IS ? AND status NOT IN ('complete','complete_with_source_limits') "
            "ORDER BY created_at DESC LIMIT 1", (site, base, board, sprint_id)).fetchone()
        return self.run(row["id"]) if row else None

    def save_run(self, run):
        run["updated_at"] = utc_now()
        with self.db:
            self.db.execute("UPDATE runs SET status=?,phase=?,metadata=?,error=?,updated_at=? WHERE id=?",
                            (run["status"], run["phase"], json.dumps(run["metadata"]),
                             run.get("error"), run["updated_at"], run["id"]))

    def pages(self, run_id, kind, owner):
        rows = self.db.execute(
            "SELECT * FROM pages WHERE run_id=? AND kind=? AND owner=? ORDER BY rowid",
            (run_id, kind, str(owner))).fetchall()
        return [dict(row, body=json.loads(row["body"])) for row in rows]

    def put_page(self, run_id, kind, owner, position, body):
        self.db.execute("INSERT INTO pages VALUES (?,?,?,?,?,?)",
                        (run_id, kind, str(owner), str(position), json.dumps(body), utc_now()))

    def issues(self, run_id):
        return [dict(row, body=json.loads(row["body"])) for row in self.db.execute(
            "SELECT * FROM issues WHERE run_id=? ORDER BY project,key", (run_id,))]

    def task(self, run_id, key, kind, state, error=None):
        require(kind in ("comments", "links"), "invalid collection task")
        with self.db:
            self.db.execute("UPDATE issues SET " + kind + "_state=?," + kind + "_error=? WHERE run_id=? AND key=?",
                            (state, error, run_id, key))


def validate_sprint(row, board, sprint_id=None):
    require(isinstance(row, dict), "sprint read did not return an object")
    require(isinstance(row.get("id"), int) and not isinstance(row["id"], bool)
            and row["id"] > 0 and (sprint_id is None or row["id"] == sprint_id), "sprint identity mismatch")
    proof = inspect_selection({
        "board_id": board, "sprint_selection": "user-selected", "selection_ref": "authenticated sprint read",
        "user_selected_sprint": row,
    })
    require(proof["status"] == "user_selected", proof["reason"])
    return row


class Collector:
    def __init__(self, store, client, *, progress=None):
        self.store, self.client = store, client
        self.progress = progress or (lambda message: None)


    def sprint_projection(self, run, pages):
        """Resolve missing row metadata without overwriting original page receipts."""
        projected = json.loads(json.dumps(pages))
        saved = {int(p["position"]): p["body"] for p in
                 self.store.pages(run["id"], "sprint-metadata", run["board_id"])}
        for page in projected:
            for row in page.get("values", []):
                required = ["originBoardId"]
                if row.get("originBoardId") == run["board_id"]:
                    required += ["startDate", "completeDate"]
                if all(row.get(field) is not None for field in required):
                    continue
                identity = positive(row.get("id"))
                if identity not in saved:
                    details = self.client.request("GET", "/rest/agile/1.0/sprint/" + str(identity))
                    require(isinstance(details, dict), "sprint metadata read did not return an object")
                    validate_sprint(details, details.get("originBoardId"), identity)
                    with self.store.db:
                        self.store.put_page(run["id"], "sprint-metadata", run["board_id"], identity, details)
                    saved[identity] = details
                details = saved[identity]
                for field in ("originBoardId", "startDate", "completeDate"):
                    if row.get(field) is not None and details.get(field) is not None:
                        left, right = row[field], details[field]
                        if field.endswith("Date"):
                            left = datetime.fromisoformat(left.replace("Z", "+00:00"))
                            right = datetime.fromisoformat(right.replace("Z", "+00:00"))
                        require(left == right, "sprint metadata sources conflict; use --refresh")
                row.update(details)
        return projected


    def select(self, run):
        meta, run_id = run["metadata"], run["id"]
        if "sprint" in meta:
            return
        board = run["board_id"]
        if run["requested_sprint"] is not None:
            row = self.client.request("GET", "/rest/agile/1.0/sprint/" + str(run["requested_sprint"]))
            meta["sprint"] = validate_sprint(row, board, run["requested_sprint"])
            meta["selection"] = {"mode": "user-selected", "latest_verified": False,
                                 "source": "authenticated sprint-by-ID read"}
        else:
            pages = [p["body"] for p in self.store.pages(run_id, "sprints", board)]
            while True:
                proof = inspect_sprint_pages(board, self.sprint_projection(run, pages))
                if proof["status"] == "verified":
                    row = self.client.request("GET", "/rest/agile/1.0/sprint/" + str(proof["selected"]["id"]))
                    validate_sprint(row, board, proof["selected"]["id"])
                    require(row["originBoardId"] == proof["selected"]["originBoardId"],
                            "selected sprint board changed; start a fresh snapshot with --refresh")
                    for field in ("startDate", "completeDate"):
                        direct = datetime.fromisoformat(row[field].replace("Z", "+00:00"))
                        listed = datetime.fromisoformat(proof["selected"][field].replace("Z", "+00:00"))
                        require(direct == listed,
                                "selected sprint metadata changed; start a fresh snapshot with --refresh")
                    meta["sprint"] = row
                    meta["selection"] = dict(proof, mode="latest-closed", latest_verified=True)
                    break
                require(proof["status"] == "need_page", proof["reason"])
                request = proof["next_request"]
                page = self.client.request("GET", "/rest/agile/1.0/board/" + str(board) + "/sprint",
                                           query=request)
                require(isinstance(page, dict), "sprint page is not an object")
                # Validate the new page before committing it as resumable progress.
                candidate = inspect_sprint_pages(board, pages + [page])
                if candidate["status"] == "blocked" and candidate.get("metadata_needed_for"):
                    candidate = inspect_sprint_pages(board, self.sprint_projection(run, pages + [page]))
                require(candidate["status"] in ("need_page", "verified"), candidate["reason"])
                with self.store.db:
                    self.store.put_page(run_id, "sprints", board, request["startAt"], page)
                pages.append(page)
                self.progress("Saved closed-sprint page at offset " + str(request["startAt"]))
        run["phase"] = "inventory"
        self.store.save_run(run)

    def inventory(self, run):
        meta, run_id = run["metadata"], run["id"]
        if meta["inventory_complete"]:
            return
        sprint = meta["sprint"]["id"]
        jql = "sprint = " + str(sprint) + " ORDER BY key ASC"
        token = meta.get("inventory_next_token")
        while True:
            body = {"jql": jql, "fields": meta["fields"], "maxResults": meta["page_size"]}
            if token:
                body["nextPageToken"] = token
            page = self.client.request("POST", "/rest/api/3/search/jql", body=body)
            require(isinstance(page, dict) and isinstance(page.get("issues"), list),
                    "issue search did not return its issues array")
            require(isinstance(page.get("isLast"), bool), "issue search is missing terminal isLast proof")
            next_token = page.get("nextPageToken")
            if not page["isLast"]:
                require(isinstance(next_token, str) and next_token and next_token != token
                        and page["issues"], "nonterminal search page has no advancing cursor/rows")
                used = {p["position"] for p in self.store.pages(run_id, "inventory", sprint)}
                require(next_token not in used, "issue search cursor repeated")
            normalized = []
            for issue in page["issues"]:
                require(isinstance(issue, dict), "invalid issue record")
                key, identity, fields = issue.get("key"), issue.get("id"), issue.get("fields")
                require(isinstance(key, str) and ISSUE_KEY.fullmatch(key) and identity is not None
                        and str(identity).isdigit() and int(identity) > 0 and isinstance(fields, dict),
                        "issue lacks a valid key, ID or fields")
                project_value = fields.get("project")
                require(isinstance(project_value, dict), "issue project is missing")
                project = project_value.get("key")
                require(project == key.rsplit("-", 1)[0], "issue project/key mismatch")
                normalized.append((run_id, key, str(identity), project, json.dumps(issue)))
            try:
                with self.store.db:
                    self.store.put_page(run_id, "inventory", sprint, token or "", page)
                    self.store.db.executemany(
                        "INSERT INTO issues (run_id,key,issue_id,project,body) VALUES (?,?,?,?,?)", normalized)
                    meta["inventory_next_token"] = None if page["isLast"] else next_token
                    meta["inventory_complete"] = page["isLast"]
                    run["phase"] = "evidence" if page["isLast"] else "inventory"
                    self.store.db.execute("UPDATE runs SET metadata=?,phase=?,updated_at=? WHERE id=?",
                                          (json.dumps(meta), run["phase"], utc_now(), run_id))
            except sqlite3.IntegrityError:
                raise CollectionError("issue search repeated records; use --refresh for a new snapshot") from None
            self.progress("Saved issue page: " + str(len(normalized)) + " records")
            if page["isLast"]:
                return
            token = next_token

    def comments(self, run, issue):
        key, run_id = issue["key"], run["id"]
        pages = self.store.pages(run_id, "comments", key)
        offset, total, seen = 0, None, set()
        for saved in pages:
            offset, total = self.comment_page(saved["body"], offset, total, seen)
        while total is None or offset < total:
            page = self.client.request("GET", "/rest/api/3/issue/" + quote(key) + "/comment",
                                       query={"startAt": offset, "maxResults": run["metadata"]["page_size"],
                                              "orderBy": "created"})
            next_offset, next_total = self.comment_page(page, offset, total, seen)
            with self.store.db:
                self.store.put_page(run_id, "comments", key, offset, page)
            offset, total = next_offset, next_total
        self.store.task(run_id, key, "comments", "complete")

    @staticmethod
    def comment_page(page, expected, total, seen):
        require(isinstance(page, dict) and isinstance(page.get("startAt"), int)
                and not isinstance(page["startAt"], bool) and page.get("startAt") == expected
                and isinstance(page.get("total"), int) and not isinstance(page["total"], bool)
                and page["total"] >= 0 and isinstance(page.get("comments"), list),
                "invalid comment page receipt")
        require(total is None or total == page["total"],
                "comment total changed during collection; retry this snapshot with --refresh")
        total = page["total"]
        for row in page["comments"]:
            require(isinstance(row, dict) and row.get("id") is not None
                    and str(row["id"]) not in seen, "comment IDs are missing or repeated")
            seen.add(str(row["id"]))
        offset = expected + len(page["comments"])
        require(offset <= total and (page["comments"] or offset == total),
                "comment page made no progress or exceeded its total")
        if "isLast" in page:
            require(isinstance(page["isLast"], bool) and page["isLast"] == (offset == total),
                    "comment terminal flag contradicts total")
        return offset, total

    def links(self, run, issue):
        saved = self.store.pages(run["id"], "links", issue["key"])
        if saved:
            require(isinstance(saved[0]["body"], list), "cached remote-link response is invalid")
            self.store.task(run["id"], issue["key"], "links", "complete")
            return
        payload = self.client.request("GET", "/rest/api/3/issue/" + quote(issue["key"]) + "/remotelink")
        require(isinstance(payload, list) and all(isinstance(row, dict) for row in payload),
                "remote-link read did not return an array")
        with self.store.db:
            self.store.put_page(run["id"], "links", issue["key"], 0, payload)
        self.store.task(run["id"], issue["key"], "links", "complete")

    def execute(self, run, max_issues=None):
        if run["status"] in TERMINAL:
            return run
        retry_at = run["metadata"].get("retry_not_before", 0)
        require(time.time() >= retry_at, "saved server cooldown has not expired; retry later")
        run.update(status="running", error=None)
        self.store.save_run(run)
        try:
            self.select(run)
            self.inventory(run)
            processed = 0
            for issue in self.store.issues(run["id"]):
                if all(issue[k + "_state"] in DONE for k in ("comments", "links")):
                    continue
                if max_issues is not None and processed >= max_issues:
                    run["status"] = "paused"
                    break
                for kind in ("comments", "links"):
                    if issue[kind + "_state"] in DONE:
                        continue
                    try:
                        getattr(self, kind)(run, issue)
                    except CollectionError as error:
                        if error.status in (403, 404):
                            self.store.task(run["id"], issue["key"], kind, "limited", str(error))
                        else:
                            self.store.task(run["id"], issue["key"], kind, "failed", str(error))
                            raise
                processed += 1
                self.progress("Collected Jira evidence for " + issue["key"])
            else:
                rows = self.store.issues(run["id"])
                limited = any(row[k + "_state"] == "limited" for row in rows for k in ("comments", "links"))
                run["status"] = "complete_with_source_limits" if limited else "complete"
                run["phase"] = "complete"
        except KeyboardInterrupt:
            run.update(status="paused", error="Interrupted; saved pages will be reused")
            self.store.save_run(run)
            raise
        except (ValueError, TypeError, KeyError, AttributeError):
            run.update(status="failed", error="Unexpected Jira response shape; saved progress retained")
            self.store.save_run(run)
            raise CollectionError(run["error"]) from None
        except CollectionError as error:
            run.update(status="failed", error=str(error))
            if error.retry_at is not None:
                run["metadata"]["retry_not_before"] = error.retry_at
            self.store.save_run(run)
            raise
        self.store.save_run(run)
        return run


def balanced(rows):
    groups = defaultdict(deque)
    for row in rows:
        groups[row["project"]].append(row)
    result = []
    while any(groups.values()):
        for project in sorted(groups):
            if groups[project]:
                result.append(groups[project].popleft())
    return result



def source_urls(record):
    """Discover leads in full bodies, including older comments; do not fetch them."""
    fields = record["issue"].get("fields", {})
    values = [fields.get("description"), fields.get("issuelinks"),
              [c.get("body") for c in record["comments"]["comments"]],
              [link["object"].get("url") for link in record["external_links"]["links"] or []
               if isinstance(link.get("object"), dict)]]
    found = set()
    def walk(value):
        if isinstance(value, dict):
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)
        elif isinstance(value, str):
            for match in re.findall(r"https?://[^\s<>\"'\[\]]+", value):
                url = match.rstrip(").,;}")
                parsed = urlsplit(url)
                if parsed.hostname and not parsed.username and not parsed.password:
                    found.add(url)
    walk(values)
    return sorted(found)


def export_run(store, run, batch_size=15):
    rows, meta, run_id = store.issues(run["id"]), run["metadata"], run["id"]
    sprint = meta.get("sprint")
    pages = store.pages(run_id, "inventory", sprint["id"]) if sprint else []
    inventory = {
        "schema": "sprint-wrapup-inventory-v1", "pagination": "native-cursor",
        "jira_site": run["site"], "board_id": run["board_id"],
        "sprint_id": sprint["id"] if sprint else None,
        "complete_for_visible_query": meta.get("inventory_complete", False),
        "issues": [{"id": r["issue_id"], "key": r["key"], "project": r["project"]} for r in rows],
        "receipts": [],
    }
    for saved in pages:
        payload = saved["body"]
        inventory["receipts"].append({
            "jql": "sprint = " + str(sprint["id"]) + " ORDER BY key ASC",
            "keys": [issue["key"] for issue in payload["issues"]], "success": True,
            "next_page_token_in": saved["position"] or None,
            "next_page_token_out": payload.get("nextPageToken"), "is_last": payload["isLast"],
            "source_ref": "bundle.json#/inventory_pages/" + str(len(inventory["receipts"])),
            "fetched_at": saved["fetched_at"],
        })
    records = []
    for issue in rows:
        comments_pages = store.pages(run_id, "comments", issue["key"])
        link_pages = store.pages(run_id, "links", issue["key"])
        comments = [c for p in comments_pages for c in p["body"]["comments"]]
        records.append({
            "key": issue["key"], "project": issue["project"], "issue": issue["body"],
            "comments": {"state": issue["comments_state"], "complete": issue["comments_state"] == "complete",
                         "comments": comments, "receipts": comments_pages, "error": issue["comments_error"]},
            "external_links": {"state": issue["links_state"], "complete": issue["links_state"] == "complete",
                               "links": link_pages[0]["body"] if link_pages else None,
                               "receipts": link_pages, "error": issue["links_error"]},
        })
    for record in records:
        record["source_urls"] = source_urls(record)
    counts = Counter({s: 0 for s in ("pending", "complete", "limited", "failed")})
    for row in rows:
        for kind in ("comments", "links"):
            counts[row[kind + "_state"]] += 1
    summary = {
        "schema": "sprint-wrapup-collection-manifest-v1", "collector_version": VERSION,
        "run_id": run_id, "jira_site": run["site"], "board_id": run["board_id"],
        "sprint": sprint, "selection": meta.get("selection"),
        "status": run["status"], "phase": run["phase"], "error": run.get("error"),
        "created_at": run["created_at"], "updated_at": run["updated_at"],
        "inventory_complete": meta.get("inventory_complete", False),
        "visible_issues": len(rows), "projects": dict(Counter(r["project"] for r in rows)),
        "source_tasks": dict(counts),
        "analysis_status": "not_started", "collection_scope": "jira-only",
        "accessible_collection_finished": run["status"] in TERMINAL,
        "limitations": [
            "Current visible Jira snapshot, not reconstructed membership or status at sprint closure.",
            "Current comment bodies may have been edited; raw creation/update timestamps and visibility are retained.",
            "Linked PR/MR, CI, documents and Slack content are not fetched by this Jira-only collector.",
            "Collected evidence is not an analysis-completion claim; no Chai call or publication was performed.",
        ],
    }
    bundle = {
        "schema": "sprint-wrapup-evidence-v1", "collection": summary, "inventory": inventory,
        "sprint_pages": store.pages(run_id, "sprints", run["board_id"]),
        "sprint_metadata": store.pages(run_id, "sprint-metadata", run["board_id"]),
        "inventory_pages": pages, "records": records,
        "source_link_index": [
            {"url": url, "issue_keys": [r["key"] for r in records if url in r["source_urls"]]}
            for url in sorted({url for r in records for url in r["source_urls"]})
        ],
    }
    directory = private_dir(store.directory / "runs" / run_id)
    atomic_json(directory / "bundle.json", bundle)
    atomic_json(directory / "inventory.json", inventory)
    analysis_rows = balanced(records)
    batch_paths = []
    for offset in range(0, len(analysis_rows), batch_size):
        name = "analysis-batch-%03d.json" % (offset // batch_size + 1)
        atomic_json(directory / name, {
            "schema": "sprint-wrapup-analysis-input-v1", "run_id": run_id,
            "batch": offset // batch_size + 1, "sprint": sprint, "selection": meta.get("selection"),
            "collection_complete": run["status"] == "complete",
            "accessible_collection_finished": run["status"] in TERMINAL,
            "scope_keys": [r["key"] for r in analysis_rows[offset:offset + batch_size]],
            "records": analysis_rows[offset:offset + batch_size],
            "limitations": summary["limitations"],
        })
        batch_paths.append(str(directory / name))
    summary["exports"] = {
        "bundle": str(directory / "bundle.json"), "inventory": str(directory / "inventory.json"),
        "analysis_batches": batch_paths,
    }
    summary["bundle_sha256"] = hashlib.sha256((directory / "bundle.json").read_bytes()).hexdigest()
    atomic_json(directory / "manifest.json", summary)
    # Only this run's generated batch filenames are eligible for cleanup.
    current_names = {Path(path).name for path in batch_paths}
    for old in directory.glob("analysis-batch-*.json"):
        if re.fullmatch(r"analysis-batch-[0-9]{3,}\.json", old.name) and old.name not in current_names:
            old.unlink()
    return summary


def credentials(mode):
    if mode == "bearer":
        token = os.environ.get("JIRA_ACCESS_TOKEN")
        if not token and sys.stdin.isatty():
            token = getpass.getpass("Jira access token: ")
        require(bool(token), "set JIRA_ACCESS_TOKEN or run interactively")
        require(not any(c in token for c in "\r\n"), "credential input contains a newline")
        return "Bearer " + token
    email, token = os.environ.get("JIRA_EMAIL"), os.environ.get("JIRA_API_TOKEN")
    if not email and sys.stdin.isatty():
        email = input("Jira email: ").strip()
    if not token and sys.stdin.isatty():
        token = getpass.getpass("Jira API token: ")
    require(bool(email and token), "set JIRA_EMAIL and JIRA_API_TOKEN or run interactively")
    require(not any(c in email + token for c in "\r\n"), "credential input contains a newline")
    return "Basic " + base64.b64encode((email + ":" + token).encode()).decode()


def positive_arg(value):
    try:
        return positive(value)
    except CollectionError as error:
        raise argparse.ArgumentTypeError(str(error)) from None


def parser():
    root = argparse.ArgumentParser(description=__doc__)
    configured_state = os.environ.get("XDG_STATE_HOME")
    state_home = (Path(configured_state) if configured_state and Path(configured_state).is_absolute()
                  else Path.home() / ".local/state")
    default_dir = state_home / "sprint-wrapup-bot/collector"
    root.add_argument("--state-dir", type=Path, default=default_dir, help="private SQLite/export directory")
    commands = root.add_subparsers(dest="command", required=True)
    collect = commands.add_parser("collect", help="collect or resume an unfinished Jira snapshot")
    collect.add_argument("--site", default=os.environ.get("JIRA_BASE_URL") or os.environ.get("JIRA_SITE"))
    collect.add_argument("--board-id", type=positive_arg, default=os.environ.get("JIRA_BOARD_ID") or None)
    choice = collect.add_mutually_exclusive_group()
    choice.add_argument("--sprint-id", type=positive, help="explicit closed sprint; skip sprint listing")
    choice.add_argument("--resume", help="resume this exact run, including an older unfinished sprint")
    collect.add_argument("--cloud-id", default=os.environ.get("JIRA_CLOUD_ID"), help="gateway routing for scoped tokens/OAuth")
    collect.add_argument("--auth", choices=("basic", "bearer"), default="basic")
    collect.add_argument("--refresh", action="store_true", help="start a new snapshot; preserve old progress")
    collect.add_argument("--page-size", type=positive_arg, default=None)
    collect.add_argument("--extra-fields", default=None, help="comma-separated additional Jira field IDs")
    collect.add_argument("--max-issues", type=positive, help="intentionally pause after this many additional issues")
    collect.add_argument("--timeout", type=positive, default=30)
    collect.add_argument("--retries", type=int, choices=range(0, 6), default=3)
    collect.add_argument("--batch-size", type=positive, default=15, help="exported analysis pack size")
    status = commands.add_parser("status", help="show saved progress without credentials")
    status.add_argument("--run-id")
    export = commands.add_parser("export", help="regenerate evidence packs without network or credentials")
    export.add_argument("--run-id", required=True)
    export.add_argument("--batch-size", type=positive, default=15)
    return root


def main(argv=None):
    args = parser().parse_args(argv)
    store, run = None, None
    try:
        if args.command == "status" and not (args.state_dir.expanduser() / "state.sqlite3").exists():
            print(json.dumps({"runs": []}))
            return 0
        with collector_lock(args.state_dir):
            store = Store(args.state_dir)
            if args.command == "status":
                if args.run_id:
                    run = store.run(args.run_id)
                    output = {
                        k: run[k] for k in ("id", "status", "phase", "board_id", "created_at", "updated_at", "error")
                    }
                    output["sprint"] = run["metadata"].get("sprint")
                    output["issues"] = len(store.issues(run["id"]))
                    output["source_tasks"] = dict(Counter(
                        row[k + "_state"] for row in store.issues(run["id"]) for k in ("comments", "links")))
                else:
                    output = {"runs": [dict(r) for r in store.db.execute(
                        "SELECT id,board_id,status,phase,updated_at FROM runs ORDER BY created_at DESC")]}
                print(json.dumps(output, indent=2))
                return 0
            if args.command == "export":
                print(json.dumps(export_run(store, store.run(args.run_id), args.batch_size), indent=2))
                return 0
            require(args.page_size is None or args.page_size <= 100, "page size must be between 1 and 100")
            require(not (args.resume and args.refresh), "--resume and --refresh cannot be combined")
            if args.resume:
                run = store.run(args.resume)
                require(not args.site or site_origin(args.site) == run["site"], "resume site differs from saved run")
                require(not args.board_id or args.board_id == run["board_id"], "resume board differs from saved run")
                require(not args.cloud_id or api_origin(run["site"], args.cloud_id) == run["api_base"],
                        "resume API routing differs from saved run")
            else:
                site = site_origin(args.site)
                require(args.board_id is not None, "provide --board-id or JIRA_BOARD_ID")
                base = api_origin(site, args.cloud_id)
                run = None if args.refresh else store.unfinished(site, base, args.board_id, args.sprint_id)
                if run is None:
                    fields = list(dict.fromkeys(FIELDS + [f.strip() for f in (args.extra_fields or "").split(",") if f.strip()]))
                    run = store.create(site, base, args.board_id, args.sprint_id, args.page_size or 50, fields)
            if args.page_size is not None:
                require(args.page_size == run["metadata"]["page_size"],
                        "resume page size differs; keep saved settings or use --refresh")
            if args.extra_fields is not None:
                expected_fields = list(dict.fromkeys(FIELDS + [
                    f.strip() for f in args.extra_fields.split(",") if f.strip()]))
                require(expected_fields == run["metadata"]["fields"],
                        "resume fields differ; keep saved settings or use --refresh")
            if run["status"] not in TERMINAL:
                if args.auth == "bearer":
                    require(run["api_base"].startswith("https://api.atlassian.com/ex/jira/"),
                            "bearer auth requires --cloud-id for Atlassian gateway routing")
                authorization = credentials(args.auth)
                client = JiraClient(run["api_base"], authorization, timeout=args.timeout, retries=args.retries,
                                    progress=lambda text: print(text, file=sys.stderr, flush=True))
                worker = Collector(store, client, progress=lambda text: print(text, file=sys.stderr, flush=True))
                worker.execute(run, args.max_issues)
            print(json.dumps(export_run(store, run, args.batch_size), indent=2))
            return 0
    except KeyboardInterrupt:
        if store is not None and run is not None:
            current = store.run(run["id"])
            if current["status"] not in TERMINAL:
                current.update(status="paused", error="Interrupted; saved pages will be reused")
                store.save_run(current)
            export_run(store, current)
        print("Interrupted. Saved progress is resumable.", file=sys.stderr)
        return 130
    except (CollectionError, sqlite3.Error, OSError) as error:
        # Never echo network bodies, request headers or credential exception values.
        message = str(error) if isinstance(error, CollectionError) else "local state/output operation failed"
        print(message, file=sys.stderr)
        if store is not None and run is not None:
            try:
                current = store.run(run["id"])
                if isinstance(error, CollectionError) and current["status"] not in TERMINAL:
                    current.update(status="failed", error=message)
                    store.save_run(current)
                summary = export_run(store, current)
                print(json.dumps({"run_id": run["id"], "status": summary["status"], "exports": summary["exports"]}))
            except (CollectionError, sqlite3.Error, OSError):
                print("State remains in SQLite; export could not be completed.", file=sys.stderr)
        return 2
    finally:
        if store is not None:
            store.close()


if __name__ == "__main__":
    raise SystemExit(main())
