"""Chai-owned Jira reads, Python-owned private checkpoints; no network or credentials.

The coordinator calls start/step, executes the emitted operations with its approved
Jira integration, then passes ORIGINAL saved-result values to ingest. Text is
parsed as text, never wrapped into invented REST pages. Unknown renderings are
retained with at most two attempts before a precise gap. All identities in tests are fake.
"""
from collections import Counter, defaultdict, deque
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit
import uuid

VERSION = "chai-collector-v1.2"
SCHEMA = "sprint-wrapup-chai-collector-v1"
KEY = r"[A-Z][A-Z0-9_]*-[1-9][0-9]*"
ISSUE = re.compile(r"^\s*\[(" + KEY + r")\]\s*(.*)$", re.M)
STATE = re.compile(r"^\s*Type:\s*[^|\n]+\|\s*Status:\s*\S+", re.M | re.I)
COMMENT_SUMMARY = re.compile(r"^\s*Comments:\s*(none|\d+\s+total[^\n]*)$", re.M | re.I)
URL = re.compile(r"https?://[^\s<>\"')\]]+")
# Match renderer notices, not an arbitrary mention of truncation in an issue body.
NOTICE = re.compile(
    r"^\s*(?:\[(?:truncated|shortened)[^\]]*\]|"
    r"(?:Response|Output|Description|Comment body|Remote Links|Results?)\s*"
    r"(?:was |has been |is )?(?:truncated|shortened)\b|"
    r"(?:\.\.\.|…)\s*\d+\s+more\b|Invalid extra_fields entries:|Unknown fields:)", re.M | re.I)
COMMENT_ID = re.compile(
    r"^\s*(?:[-*]\s*)?(?:#{1,6}\s*)?"
    r"(?:Comment(?:\s+\d+)?\s*[\[(]?\s*ID\s*[:=#]\s*|"
    r"Comment\s*#\s*|Comment\s+|ID\s*:\s*|\[)(\d+)"
    r"(?:\]|\)|\s*(?:[|:—-]\s*|by\s+|$))", re.I | re.M)
ISO = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?")


class ChaiCollectionError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ChaiCollectionError(message)


def now():
    return datetime.now(timezone.utc).isoformat()


def packed(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def digest(value):
    return hashlib.sha256(value).hexdigest()


def text_value(payload):
    """Unwrap supported transport envelopes, preserving their original payload separately."""
    value = payload
    for _ in range(5):
        if isinstance(value, dict) and set(value) == {"result"}:
            value = value["result"]
        elif isinstance(value, str) and value.lstrip().startswith("{"):
            try:
                decoded = json.loads(value)
            except ValueError:
                break
            if isinstance(decoded, dict) and set(decoded) == {"result"}:
                value = decoded["result"]
            else:
                break
        else:
            break
    require(isinstance(value, str), "expected original formatted text or a result-only envelope")
    return value


def clean_render(text):
    inline_notice = re.search(
        r"(?:\.\.\.|…)[^\n]*(?:\b(?:shortened|truncated|stored)\b|\+\s*\d+\s+more)"
        r"|\[(?:shortened|truncated)[^\]]*\]", text, re.I)
    require(not NOTICE.search(text) and not inline_notice,
            "renderer reported shortened, truncated or unsupported content")


def parse_listing(payload, jql):
    text = text_value(payload)
    empty = re.fullmatch(r"\s*No issues found for JQL:\s*(.*?)\s*", text, re.S)
    if empty:
        require(empty.group(1) == jql, "empty response does not name the exact requested JQL")
        return {"issues": [], "terminal": True}
    clean_render(text)
    header = re.search(
        r"^\s*(?:Found (\d+) issues? \(showing (\d+)\)|"
        r"Showing the first (\d+) matching issues?; more match)\s*:", text, re.M | re.I)
    require(header is not None, "unrecognised issue-list header; original response retained")
    expected = int(header.group(2) or header.group(3))
    if header.group(1):
        require(int(header.group(1)) == expected, "listing count differs from shown count")
    matches = list(ISSUE.finditer(text))
    require(expected > 0 and len(matches) == expected, "listing count does not match complete issue blocks")
    rows = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        require(STATE.search(text[match.end():end]), "issue listing is missing its Type/Status line")
        key = match.group(1)
        rows.append({"key": key, "project": key.rsplit("-", 1)[0], "id": None,
                     "summary": match.group(2).strip()})
    require(len({r["key"] for r in rows}) == len(rows), "duplicate issue keys in listing")
    # Even a short/final-looking nonempty list is followed by all-seen exclusions.
    return {"issues": rows, "terminal": False}


def _remote_section(text):
    headers = list(re.finditer(r"^[ \t]*Remote Links:[ \t]*([^\n]*)$", text, re.M | re.I))
    require(len(headers) <= 1, "ambiguous Remote Links sections")
    if not headers:
        return None
    header = headers[0]
    value = header.group(1).strip()
    if value:
        require(value.casefold() in ("none", "(none)", "no remote links"),
                "unrecognised inline Remote Links value")
        return []
    tail = text[header.end():]
    boundary = re.search(
        r"^\s*(?:Description|Comments|Requested fields|Linked Jira Issues|Attachments|URL|Parent):",
        tail, re.M | re.I)
    require(boundary is not None, "Remote Links section has no following section boundary")
    block = tail[:boundary.start()]
    clean_render(block)
    links = []
    for line in block.splitlines():
        if not line.strip():
            continue
        if line.strip().casefold() in ("none", "(none)", "no remote links"):
            require(not links, "contradictory Remote Links section")
            continue
        require(re.match(r"^\s*[-*]\s+", line), "unrecognised Remote Links row")
        urls = URL.findall(line)
        require(len(urls) == 1, "Remote Links row must contain one complete URL")
        links.append({"url": urls[0].rstrip(".,;"), "source_line": line})
    require(len({r["url"] for r in links}) == len(links), "duplicate Remote Links rows")
    return links


def parse_details(payload, key, *, links_only=False):
    text = text_value(payload)
    clean_render(text)
    found = ISSUE.search(text)
    require(found is not None and found.group(1) == key, "issue response has wrong or missing identity")
    require(STATE.search(text), "issue response is missing Type/Status")
    summaries = list(COMMENT_SUMMARY.finditer(text))
    require(len(summaries) == 1, "issue response needs an unambiguous final Comments summary")
    require(not (summaries[0].group(1).casefold() == "none" and text[summaries[0].end():].strip()),
            "issue response continues after Comments: none")
    descriptions = list(re.finditer(r"^\s*Description:\s*$", text, re.M | re.I))
    require(len(descriptions) == 1 and descriptions[0].end() <= summaries[0].start(),
            "issue response needs a complete Description section")
    links = _remote_section(text[:descriptions[0].start()])
    require(not links_only or links is not None,
            "full issue response does not establish a complete Remote Links section or explicit none")
    return {"key": key, "description": text[descriptions[0].end():summaries[0].start()].strip(),
            "remote_links": links, "discovery_urls": sorted(set(URL.findall(text))),
            "comment_summary": summaries[0].group(0).strip()}


def _chai_comment_footer(text, next_offset, total):
    """Recognise only the observed unindented, blank-separated final renderer line."""
    candidate = re.search(
        r'\n\n(?P<remaining>\d+) newer comments not shown\. Next page: '
        r'comment_offset=(?P<offset>\d+), comment_order="(?P<order>[^"\n]+)" '
        r'\(comment_limit up to 20\)\.\Z', text)
    if candidate:
        require(next_offset is not None and int(candidate["offset"]) == next_offset,
                "renderer comment footer contradicts the next offset")
        require(int(candidate["remaining"]) == total - next_offset > 0,
                "renderer comment footer contradicts the remaining count")
        require(candidate["order"] == "oldest", "renderer comment footer contradicts oldest-first order")
    else:
        unknown = re.search(r"\n\n\d+ newer comments not shown\. Next page:[^\n]*\Z", text)
        require(not unknown, "unrecognised renderer comment footer; original response retained")
    return candidate


def parse_comments(payload, key, offset):
    """Read Chai's comment section, not Jira keys/numbered examples in issue context.

    Range-less pages advance from the requested offset by actual returned rows.
    This is derived continuation, not invented Jira page metadata. The collector
    also reconciles the fixed total and unique IDs across every accepted page.
    """
    text = text_value(payload)
    clean_render(text)
    summaries = list(COMMENT_SUMMARY.finditer(text))
    require(len(summaries) <= 1, "ambiguous Comments summaries")
    if summaries:
        section_start = summaries[0].end()
        body = text[section_start:]
        header = text[:section_start]
    else:
        first_record = COMMENT_ID.search(text)
        section_start = first_record.start() if first_record else len(text)
        body, header = text[section_start:], text[:section_start]

    page_header = summaries[0].group(0) if summaries else header
    # Only primary response identity establishes the issue. Parent/linked keys
    # and keys mentioned in descriptions or comment bodies are ordinary data.
    primary = ISSUE.search(header)
    explicit = re.search(r"^[ \t]*Comments for[ \t]+(" + KEY + r")\b", header, re.M | re.I)
    require(not primary or primary.group(1) == key, "comment response names a different primary issue")
    require(not explicit or explicit.group(1) == key, "comment response names a different primary issue")
    numbered = list(re.finditer(
        r"^[ \t]*(\d+)\.[ \t]+\([ \t]*comment[ \t]+id[ \t]+(\d+)[ \t]*,[^\n]*\)",
        body, re.M | re.I))
    if numbered:
        candidates = re.findall(r"^[ \t]*\d+\.[ \t]+\([ \t]*comment\b", body, re.M | re.I)
        require(len(candidates) == len(numbered), "unreadable numbered comment record")
        matches, id_group = numbered, 2
    else:
        matches, id_group = list(COMMENT_ID.finditer(body)), 1

    zero = re.search(r"\b(?:Comments:\s*none|No comments(?: found)?(?: for\b.*)?|0 total)\b",
                     page_header, re.I)
    if zero:
        require(offset == 0 and not matches, "empty comments contradict the requested page")
        return {"offset": 0, "total": 0, "comments": [], "next_offset": None}

    totals = [int(a or b) for a, b in re.findall(
        r"\b(\d+)\s+total\b|\btotal(?: comments)?\s*:\s*(\d+)", page_header, re.I)]
    ranges = re.findall(r"\b(?:showing\s+(?:comments?\s+)?)?(\d+)\s*[-–—]\s*(\d+)\s+of\s+(\d+)",
                        page_header, re.I)
    require(len(ranges) <= 1, "ambiguous comment page ranges")
    if ranges:
        first, last, total = map(int, ranges[0])
        require(first == offset + 1 and last >= first and last <= total,
                "comment page range does not match the requested offset")
        require(len(matches) == last - first + 1, "comment IDs do not reconcile to rendered page range")
    else:
        require(totals and len(set(totals)) == 1, "range-less comment page needs a consistent reported total")
        total, last = totals[0], offset + len(matches)
        require(matches and last <= total, "comment rows exceed total or page has no readable records")
        shown = re.findall(r"\bshowing\s+(?:the\s+)?(\d+)\b(?!\s*[-–—])", page_header, re.I)
        require(all(int(n) == len(matches) for n in shown),
                "comment IDs do not match the reported shown count")
    require(all(n == total for n in totals), "contradictory comment totals")
    require("newest first" not in page_header.casefold(), "comments must be oldest first")
    require(re.search(r"oldest[\s-]*first", page_header, re.I), "comment page does not confirm oldest-first order")
    if numbered:
        ordinals = [int(m.group(1)) for m in matches]
        require(ordinals in (list(range(1, len(matches) + 1)),
                             list(range(offset + 1, offset + len(matches) + 1))),
                "numbered comment records are not consecutive")

    expected_next = last if last < total else None
    rendered_footer = _chai_comment_footer(body, expected_next, total)
    footer = rendered_footer or re.search(
        r"^[ \t]*(?:Next offset|Next startAt|Next page offset|Next comments offset)\s*:\s*(\d+)\s*$",
        body, re.M | re.I)
    require(rendered_footer is not None or not footer or int(footer.group(1)) == expected_next,
            "comment continuation contradicts count/range")
    comments = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else (
            footer.start() if footer else len(body))
        block = body[match.start():end]
        if not (rendered_footer is not None and index == len(matches) - 1):
            block = block.rstrip()
        timestamps = ISO.findall(block)
        require(timestamps, "comment block is missing its creation timestamp")
        if numbered:
            require(ISO.search(match.group(0)), "numbered comment header is missing its timestamp")
        comments.append({"id": match.group(id_group), "timestamps": timestamps, "rendered_block": block})
    require(len({r["id"] for r in comments}) == len(comments), "duplicate comment IDs on page")
    parsed = {"offset": offset, "total": total, "comments": comments, "next_offset": expected_next}
    if not ranges:
        parsed["pagination_basis"] = "requested-offset-plus-returned-count; total and IDs reconciled across pages"
    return parsed


def _private_dir(path):
    require(not path.is_symlink(), "private directory must not be a symlink")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.chmod(0o700)


def _atomic(path, data):
    require(not path.is_symlink(), "checkpoint/payload path must not be a symlink")
    fd, temporary = tempfile.mkstemp(prefix="." + path.name, dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


@contextmanager
def _locked(directory):
    root = Path(directory).expanduser().absolute()
    _private_dir(root)
    require(not (root / ".lock").is_symlink(), "lock must not be a symlink")
    fd = os.open(root / ".lock", os.O_CREAT | os.O_RDWR, 0o600)
    try:
        os.fchmod(fd, 0o600)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield root
    except BlockingIOError as error:
        raise ChaiCollectionError("another process is using this checkpoint") from error
    finally:
        os.close(fd)


def _load(root):
    path = root / "checkpoint.json"
    require(not path.is_symlink(), "checkpoint must not be a symlink")
    state = json.loads(path.read_text(encoding="utf-8"))
    require(state.get("schema") == SCHEMA, "unsupported Chai collector checkpoint")
    return state


def _save(root, state):
    state["updated_at"] = now()
    _atomic(root / "checkpoint.json", packed(state))


def _task(state, kind, key=None, offset=None):
    identifier = kind + (":" + key if key else "") + (":" + str(offset) if offset is not None else "")
    return state["tasks"].setdefault(identifier, {
        "id": identifier, "kind": kind, "key": key, "offset": offset,
        "state": "pending", "attempts": 0, "request_id": None})


def _jql(state):
    query = "sprint = " + str(state["inputs"]["selected_sprint"]["id"])
    keys = [r["key"] for r in state["inventory"]["issues"]]
    if keys:
        query += " AND key NOT IN (" + ", ".join(keys) + ")"
    return query + " ORDER BY key ASC"


def _args(state, task):
    kind, key = task["kind"], task["key"]
    if kind == "inventory":
        return {"jql": _jql(state), "max_results": state["inputs"]["page_size"]}
    if kind == "comments":
        return {"issue_key": key, "offset": task["offset"],
                "limit": state["inputs"]["comment_page_size"], "order": "oldest"}
    return {"issue_key": key}


def _view(state, issue_keys=None):
    selected = set(issue_keys) if issue_keys is not None else None
    tasks = [t for t in state["tasks"].values() if t["kind"] != "inventory"
             and (selected is None or t["key"] in selected)]
    counts = Counter({name: 0 for name in ("pending", "issued", "complete", "limited", "failed")})
    counts.update(t["state"] for t in tasks)
    unfinished = counts["pending"] + counts["issued"]
    inventory_task = state["tasks"].get("inventory", {})
    inventory_failed = inventory_task.get("state") == "failed"
    authentication_failed = any(
        r.get("failure", {}).get("kind") == "authentication"
        for r in state["requests"].values() if isinstance(r.get("failure"), dict))
    phase = ("blocked" if counts["failed"] or inventory_failed or authentication_failed else
             "inventory" if not state["inventory"]["complete"] else
             "collecting" if unfinished else
             "complete_with_source_limits" if counts["limited"] else "complete")
    return {"schema": SCHEMA, "version": VERSION, "run_id": state["run_id"],
            "workflow_commit": state["workflow_commit"], "checkpoint_version": state["version"], "status": phase,
            "scope": "full inventory" if selected is None else "explicit issue subset",
            "inventory_complete": state["inventory"]["complete"],
            "inventory_count": len(state["inventory"]["issues"]),
            "inventory_pages": len(state["inventory"]["receipts"]),
            "projects": dict(Counter(r["project"] for r in state["inventory"]["issues"])),
            "source_tasks": dict(counts),
            "source_gaps": [{"task": t["id"], "reason": t.get("error")} for t in tasks + ([inventory_task] if inventory_failed else [])
                            if t["state"] in ("limited", "failed")],
            "accepted_requests": sum(r["state"] == "accepted" for r in state["requests"].values()),
            "analysis_complete": False, "latest_verified": False}


def start(directory, *, jira_site, board_id, selected_sprint, selection_ref,
          workflow_commit, page_size=50, comment_page_size=20):
    """Create once or reopen IDENTICAL inputs/pin. Never resets or replaces earlier work."""
    parsed = urlsplit(jira_site)
    require(parsed.scheme == "https" and parsed.hostname and parsed.path in ("", "/")
            and not parsed.query and not parsed.fragment and not parsed.username and not parsed.password,
            "jira_site must be an HTTPS origin")
    require(isinstance(board_id, int) and not isinstance(board_id, bool) and board_id > 0,
            "board_id must be positive")
    require(isinstance(selected_sprint, dict) and selected_sprint.get("state") == "closed"
            and selected_sprint.get("originBoardId") == board_id
            and isinstance(selected_sprint.get("id"), int) and selected_sprint["id"] > 0
            and isinstance(selected_sprint.get("name"), str) and selected_sprint["name"].strip(),
            "supply an explicit closed sprint with matching supplied board/name/ID")
    dates = [datetime.fromisoformat(selected_sprint[f].replace("Z", "+00:00"))
             for f in ("startDate", "completeDate")]
    require(all(d.utcoffset() is not None for d in dates) and dates[1] >= dates[0],
            "supply a timezone-aware start and actual-close window")
    require(isinstance(selection_ref, str) and selection_ref.strip(), "selection_ref is required")
    require(re.fullmatch(r"[a-f0-9]{40}", workflow_commit or ""), "workflow_commit must be an exact SHA")
    require(all(isinstance(n, int) and not isinstance(n, bool) and n > 0
                for n in (page_size, comment_page_size)) and page_size <= 50 and comment_page_size <= 20,
            "page sizes must be positive; listing maximum 50 and comments maximum 20")
    inputs = {"jira_site": jira_site.rstrip("/"), "board_id": board_id,
              "selected_sprint": deepcopy(selected_sprint), "selection_ref": selection_ref,
              "page_size": page_size, "comment_page_size": comment_page_size}
    with _locked(directory) as root:
        if (root / "checkpoint.json").exists():
            state = _load(root)
            require(state["inputs"] == inputs and state["workflow_commit"] == workflow_commit,
                    "checkpoint inputs/pin differ; reopen existing run or use a separate directory")
        else:
            state = {"schema": SCHEMA, "version": VERSION, "workflow_commit": workflow_commit,
                     "run_id": uuid.uuid4().hex, "created_at": now(), "inputs": inputs,
                     "inventory": {"issues": [], "receipts": [], "complete": False},
                     "tasks": {}, "requests": {}, "sources": {}, "next_request": 1}
            _task(state, "inventory")
            _save(root, state)
        return _view(state)


def status(directory, *, issue_keys=None):
    with _locked(directory) as root:
        return _view(_load(root), issue_keys)


def step(directory, *, limit=4, issue_keys=None):
    """Return pending reads. Reopening returns the SAME outstanding request IDs."""
    require(isinstance(limit, int) and not isinstance(limit, bool) and 1 <= limit <= 15,
            "request limit must be 1..15")
    with _locked(directory) as root:
        state = _load(root)
        require(state["version"] == VERSION, "use upgrade_checkpoint before progressing an older collector version")
        if any(r.get("failure", {}).get("kind") == "authentication"
               for r in state["requests"].values() if isinstance(r.get("failure"), dict)):
            return dict(_view(state, issue_keys), next_action="capability_gap", requests=[])
        if issue_keys is not None:
            require(isinstance(issue_keys, list) and issue_keys
                    and len(set(issue_keys)) == len(issue_keys), "issue_keys must be a nonempty unique list")
            require(state["inventory"]["complete"], "collect inventory before restricting evidence scope")
            require(set(issue_keys) <= {r["key"] for r in state["inventory"]["issues"]},
                    "requested evidence keys are outside the collected sprint inventory")
        selected = set(issue_keys) if issue_keys is not None else None
        eligible = [t for t in state["tasks"].values()
                    if t["state"] in ("pending", "issued")
                    and (t["kind"] == "inventory" or selected is None or t["key"] in selected)]
        # Reopen outstanding IDs before issuing any new request. Then balance new
        # work across projects. Never depend on response arrival order.
        ordered = sorted(
            (t for t in eligible if t["state"] == "issued"),
            key=lambda t: int(t["request_id"][1:]))[:limit]
        groups = defaultdict(deque)
        for task in sorted((t for t in eligible if t["state"] == "pending"),
                           key=lambda t: (
                               {"inventory": 0, "details": 1, "comments": 2, "remote_links": 3}[t["kind"]],
                               t["key"] or "", t["offset"] or 0)):
            groups[(task["key"] or "").rsplit("-", 1)[0]].append(task)
        while groups and len(ordered) < limit:
            for project in sorted(list(groups)):
                ordered.append(groups[project].popleft())
                if not groups[project]:
                    del groups[project]
                if len(ordered) == limit:
                    break
        requests = []
        for task in ordered:
            if task["state"] == "pending":
                identifier = "q" + str(state["next_request"])
                state["next_request"] += 1
                task.update(state="issued", attempts=task["attempts"] + 1, request_id=identifier)
                state["requests"][identifier] = {
                    "id": identifier, "task": task["id"], "operation": task["kind"],
                    "args": _args(state, task), "state": "issued", "created_at": now()}
            requests.append(deepcopy(state["requests"][task["request_id"]]))
        _save(root, state)
        view = _view(state, issue_keys)
        action = "fetch" if requests else "capability_gap" if view["status"] == "blocked" else "inspect_status"
        return dict(view, next_action=action, requests=requests)


def _parse(request, payload):
    operation, args = request["operation"], request["args"]
    if operation == "inventory":
        return parse_listing(payload, args["jql"])
    if operation == "comments":
        return parse_comments(payload, args["issue_key"], args["offset"])
    return parse_details(payload, args["issue_key"], links_only=operation == "remote_links")


def _apply(state, task, request, parsed):
    if task["kind"] == "inventory":
        inventory = state["inventory"]
        previous = {r["key"] for r in inventory["issues"]}
        rows = parsed["issues"]
        require(not previous.intersection(r["key"] for r in rows),
                "inventory page returned previously excluded keys")
        require(len(rows) <= request["args"]["max_results"], "inventory response exceeds requested limit")
        inventory["issues"].extend(rows)
        inventory["receipts"].append({
            "jql": request["args"]["jql"], "keys": [r["key"] for r in rows], "success": True,
            "source_ref": request["source_ref"], "request_id": request["id"],
            "payload_sha256": request["payload_sha256"], "response_text": text_value(request["_payload"])})
        inventory["complete"] = parsed["terminal"]
        if parsed["terminal"]:
            task["state"] = "complete"
            for row in inventory["issues"]:
                _task(state, "details", row["key"])
                _task(state, "comments", row["key"], 0)
                _task(state, "remote_links", row["key"])
        else:
            # Same logical inventory task, new request with the expanded exclusions.
            task.update(state="pending", attempts=0, request_id=None)
    elif task["kind"] == "comments":
        related = [r["parsed"] for r in state["requests"].values()
                   if r["state"] == "accepted" and r["operation"] == "comments"
                   and r["args"]["issue_key"] == task["key"]]
        require(all(r["total"] == parsed["total"] for r in related), "comment total changed during collection")
        seen = {c["id"] for page in related for c in page["comments"]}
        require(not seen.intersection(c["id"] for c in parsed["comments"]),
                "comment page repeats a previously collected ID")
        require(len(seen) == parsed["offset"], "comment offset does not continue the collected unique count")
        if parsed["next_offset"] is None:
            require(len(seen) + len(parsed["comments"]) == parsed["total"],
                    "terminal comment count does not reconcile to the reported total")
        require(len(parsed["comments"]) <= request["args"]["limit"], "comment page exceeds requested limit")
        if parsed["next_offset"] is not None:
            _task(state, "comments", task["key"], parsed["next_offset"])
        task["state"] = "complete"
    else:
        task["state"] = "complete"
        if parsed["remote_links"] is not None:
            link_task = _task(state, "remote_links", task["key"])
            if link_task["state"] == "pending":
                link_task.update(state="complete", satisfied_by=request["id"])


def ingest(directory, request_id, payload, *, source_ref, failure=None, reused_from=None):
    """Commit one ORIGINAL result. failure: explicit unavailable/transient/authentication error.

    A renderer/parser mismatch is retryable, then failed; it never becomes an
    empty source. Replaying an accepted request with identical bytes is idempotent.
    """
    require(isinstance(source_ref, str) and source_ref.strip(), "actual saved-result/source reference required")
    if failure is not None:
        require(isinstance(failure, dict) and failure.get("kind") in
                ("unavailable", "transient", "authentication") and
                isinstance(failure.get("reason"), str) and failure["reason"].strip(),
                "failure needs an observed kind and nonempty reason")
    data = payload.encode("utf-8") if isinstance(payload, str) else packed(payload)
    sha = digest(data)
    with _locked(directory) as root:
        state = _load(root)
        require(state["version"] == VERSION, "use upgrade_checkpoint before progressing an older collector version")
        require(request_id in state["requests"], "unknown request ID")
        request = state["requests"][request_id]
        if reused_from is not None:
            require(reused_from in state["requests"] and reused_from != request_id,
                    "original source request must exist and differ from target")
            original = state["requests"][reused_from]
            require(original["state"] in ("accepted", "rejected") and not original.get("failure")
                    and original.get("payload_sha256") == sha
                    and original["operation"] == request["operation"] and original["args"] == request["args"]
                    and original["source_ref"] == source_ref,
                    "saved source response does not match this outstanding request")
        if request["state"] != "issued":
            require(request.get("payload_sha256") == sha and request.get("failure") == failure,
                    "request was already answered differently; refuse overwrite")
            return dict(_view(state), replayed=True, request_id=request_id)
        task = state["tasks"][request["task"]]
        require(task["request_id"] == request_id, "request is not the task's current attempt")
        payload_dir = root / "payloads"
        _private_dir(payload_dir)
        filename = "payloads/" + sha + (".txt" if isinstance(payload, str) else ".json")
        path = root / filename
        if path.exists():
            require(not path.is_symlink() and digest(path.read_bytes()) == sha, "existing source payload is corrupted")
        else:
            _atomic(path, data)
        state["sources"][sha] = {"path": filename, "sha256": sha, "bytes": len(data),
                                 "format": "utf-8-text" if isinstance(payload, str) else "json"}
        request.update(source_ref=source_ref, payload_sha256=sha, received_at=now(), failure=failure)
        if reused_from is not None:
            request.update(reused_from=reused_from,
                           source_received_at=state["requests"][reused_from]["received_at"])
        try:
            if failure is not None:
                require(isinstance(failure, dict) and failure.get("kind") in
                        ("unavailable", "transient", "authentication") and failure.get("reason"),
                        "failure needs observed kind and reason")
                raise ChaiCollectionError(failure["reason"])
            parsed = _parse(request, payload)
            # _apply runs on a copy so failed validation cannot leave half-applied pages.
            candidate = deepcopy(state)
            current = candidate["requests"][request_id]
            current["_payload"] = payload
            _apply(candidate, candidate["tasks"][task["id"]], current, parsed)
            current.pop("_payload", None)
            current.update(state="accepted", parsed=parsed, parsed_sha256=digest(packed(parsed)))
            state = candidate
        except (ChaiCollectionError, ValueError, TypeError) as error:
            request.update(state="rejected", error=str(error))
            limited = failure is not None and failure.get("kind") == "unavailable" and task["kind"] != "inventory"
            fatal = failure is not None and failure.get("kind") == "authentication"
            task.update(state="limited" if limited else "failed" if fatal or task["attempts"] >= 2 else "pending",
                        error=str(error), request_id=None)
        _save(root, state)
        return dict(_view(state), request_id=request_id,
                    ingestion=state["requests"][request_id]["state"],
                    reason=state["requests"][request_id].get("error"))


def _verify_payload_files(root, state):
    """Verify original bytes and cached-parse fingerprints without changing either."""
    total_bytes = 0
    for sha, source in state["sources"].items():
        require(re.fullmatch(r"[a-f0-9]{64}", sha) and source["sha256"] == sha
                and source["path"] in ("payloads/" + sha + ".txt", "payloads/" + sha + ".json"),
                "invalid source path/hash in checkpoint")
        path = root / source["path"]
        require(not path.is_symlink(), "source payload must not be a symlink")
        data = path.read_bytes()
        require(len(data) == source["bytes"] and digest(data) == sha, "source payload hash/length mismatch")
        total_bytes += len(data)
    for request in state["requests"].values():
        if "payload_sha256" in request:
            require(request["payload_sha256"] in state["sources"], "request points to missing source")
        if request["state"] == "accepted":
            require(digest(packed(request["parsed"])) == request["parsed_sha256"],
                    "cached parse fingerprint differs from checkpoint")
    return total_bytes


def verify(directory):
    """Disk-only integrity/recovery receipt. Does not refetch or reload any result handle."""
    with _locked(directory) as root:
        state = _load(root)
        total_bytes = _verify_payload_files(root, state)
        for request in state["requests"].values():
            if request["state"] == "accepted":
                source = state["sources"][request["payload_sha256"]]
                data = (root / source["path"]).read_text(encoding="utf-8")
                payload = data if source["format"] == "utf-8-text" else json.loads(data)
                require(_parse(request, payload) == request["parsed"],
                        "reparsed source differs from checkpoint")
        return dict(_view(state), verified=True, sources_verified=len(state["sources"]),
                    payload_bytes=total_bytes, checkpoint_path=str(root / "checkpoint.json"),
                    checkpoint_sha256=digest((root / "checkpoint.json").read_bytes()),
                    evidence_digest=digest(packed(state["sources"])))


def upgrade_checkpoint(directory, *, from_commit, workflow_commit):
    """Explicit compatible parser upgrade; backup/provenance, no reset or source reads."""
    require(all(isinstance(pin, str) and re.fullmatch(r"[a-f0-9]{40}", pin)
                for pin in (from_commit, workflow_commit)) and from_commit != workflow_commit,
            "upgrade requires distinct exact old and new workflow SHAs")
    checked = verify(directory)
    with _locked(directory) as root:
        state = _load(root)
        if state["workflow_commit"] == workflow_commit:
            require(any(h["from_commit"] == from_commit and h["to_commit"] == workflow_commit
                        for h in state.get("upgrades", [])), "unrecorded upgrade pin")
            return dict(_view(state), upgraded=False)
        require(state["workflow_commit"] == from_commit, "checkpoint source pin does not match upgrade")
        require(state["version"] in ("chai-collector-v1", "chai-collector-v1.1", VERSION), "unsupported checkpoint version")
        original = (root / "checkpoint.json").read_bytes()
        require(digest(original) == checked["checkpoint_sha256"], "checkpoint changed during upgrade; retry")
        backup = root / ("checkpoint-before-upgrade-" + from_commit + ".json")
        if backup.exists():
            require(not backup.is_symlink() and backup.read_bytes() == original, "upgrade backup already differs")
        else:
            _atomic(backup, original)
        state.setdefault("upgrades", []).append({
            "from_commit": from_commit, "to_commit": workflow_commit, "at": now(),
            "from_version": state["version"], "to_version": VERSION,
            "backup": backup.name, "backup_sha256": digest(original),
            "evidence_digest": checked["evidence_digest"]})
        state.update(workflow_commit=workflow_commit, version=VERSION)
        _save(root, state)
        return dict(_view(state), upgraded=True, backup_path=str(backup))


def repair_comment_footers(directory, *, from_commit, workflow_commit):
    """Explicit v1.1 -> v1.2 repair of accepted cached comments using original files.

    Only removal of the observed final renderer suffix is allowed. Every other
    parsed field, source byte and task remains unchanged. No Jira reads occur.
    """
    require(all(isinstance(pin, str) and re.fullmatch(r"[a-f0-9]{40}", pin)
                for pin in (from_commit, workflow_commit)) and from_commit != workflow_commit,
            "repair requires distinct exact old and new workflow SHAs")
    with _locked(directory) as root:
        state = _load(root)
        already = state["workflow_commit"] == workflow_commit
        require(state["workflow_commit"] == from_commit or already, "checkpoint source pin does not match repair")
        require(state["version"] in ("chai-collector-v1.1", VERSION), "unsupported footer-repair version")
        if already:
            require(any(h.get("type") == "comment-footer-repair" and h["from_commit"] == from_commit
                        and h["to_commit"] == workflow_commit for h in state.get("upgrades", [])),
                    "unrecorded footer-repair pin")
        _verify_payload_files(root, state)
        original = (root / "checkpoint.json").read_bytes()
        backup_name = "checkpoint-before-footer-repair-" + from_commit + ".json"
        candidate, changes = deepcopy(state), []
        for identifier, request in state["requests"].items():
            if request["state"] != "accepted":
                continue
            source = state["sources"][request["payload_sha256"]]
            raw = (root / source["path"]).read_text(encoding="utf-8")
            payload = raw if source["format"] == "utf-8-text" else json.loads(raw)
            parsed = _parse(request, payload)
            old = request["parsed"]
            if parsed == old:
                continue
            require(not already and request["operation"] == "comments" and parsed["comments"],
                    "repair would change content beyond an accepted comment footer")
            footer = _chai_comment_footer(text_value(payload), parsed["next_offset"], parsed["total"])
            require(footer is not None, "changed comment has no verified renderer footer")
            expected = deepcopy(old)
            require(expected.get("comments") and
                    expected["comments"][-1]["rendered_block"] ==
                    parsed["comments"][-1]["rendered_block"] + footer.group(0),
                    "cached comment differs by more than the exact renderer suffix")
            expected["comments"][-1]["rendered_block"] = parsed["comments"][-1]["rendered_block"]
            require(expected == parsed, "repair would change comment metadata or other bodies")
            updated = candidate["requests"][identifier]
            new_sha = digest(packed(parsed))
            updated.setdefault("parsed_revisions", []).append({
                "reason": "remove verified renderer continuation footer",
                "previous_parsed_sha256": request["parsed_sha256"], "parsed_sha256": new_sha,
                "footer_sha256": digest(footer.group(0).encode("utf-8")), "backup": backup_name})
            updated.update(parsed=parsed, parsed_sha256=new_sha)
            changes.append(identifier)
        if already:
            return dict(_view(state), repair_applied=False, repaired_request_ids=[], raw_payloads_changed=False,
                        evidence_digest=digest(packed(state["sources"])))
        backup = root / backup_name
        if backup.exists():
            require(not backup.is_symlink() and backup.read_bytes() == original, "footer-repair backup already differs")
        else:
            _atomic(backup, original)
        candidate.setdefault("upgrades", []).append({
            "type": "comment-footer-repair", "from_commit": from_commit, "to_commit": workflow_commit,
            "from_version": state["version"], "to_version": VERSION, "at": now(),
            "backup": backup_name, "backup_sha256": digest(original),
            "repaired_request_ids": changes, "evidence_digest": digest(packed(state["sources"]))})
        candidate.update(workflow_commit=workflow_commit, version=VERSION)
        _save(root, candidate)
        return dict(_view(candidate), repair_applied=True, repaired_request_ids=changes,
                    backup_path=str(backup), backup_sha256=digest(original), raw_payloads_changed=False,
                    evidence_digest=digest(packed(state["sources"])))


def reuse_saved(directory, *, source_request_id, request_id):
    """Answer an outstanding retry from its ORIGINAL on-disk response; no Jira call."""
    with _locked(directory) as root:
        state = _load(root)
        require(source_request_id in state["requests"] and request_id in state["requests"],
                "saved/current request IDs must exist")
        source = state["requests"][source_request_id]
        target = state["requests"][request_id]
        require(source["state"] in ("accepted", "rejected") and not source.get("failure")
                and source.get("payload_sha256"), "source needs an actual retained successful tool response")
        require(source["operation"] == target["operation"] and source["args"] == target["args"],
                "saved response scope/offset differs from outstanding retry")
        sha = source["payload_sha256"]
        stored = state["sources"][sha]
        require(stored["path"] in ("payloads/" + sha + ".txt", "payloads/" + sha + ".json"),
                "invalid saved payload path")
        path = root / stored["path"]
        require(not path.is_symlink(), "saved payload must not be a symlink")
        data = path.read_bytes()
        require(digest(data) == sha and len(data) == stored["bytes"], "saved payload hash/length mismatch")
        payload = data.decode("utf-8") if stored["format"] == "utf-8-text" else json.loads(data)
        ref = source["source_ref"]
    return ingest(directory, request_id, payload, source_ref=ref, reused_from=source_request_id)


def export_analysis(directory, *, batch_size=15):
    """Export source packs and an analysis seed. Fetching does not mark any issue Reviewed."""
    require(isinstance(batch_size, int) and not isinstance(batch_size, bool) and batch_size > 0,
            "batch_size must be positive")
    verify(directory)
    with _locked(directory) as root:
        state = _load(root)
        require(state["inventory"]["complete"], "terminal inventory receipt required before export")
        inputs = state["inputs"]
        selected = inputs["selected_sprint"]
        rows = deepcopy(state["inventory"]["issues"])
        inventory = {"jira_site": inputs["jira_site"], "board_id": inputs["board_id"],
                     "sprint_id": selected["id"], "pagination": "key-exclusions", "issues": rows,
                     "receipts": deepcopy(state["inventory"]["receipts"])}
        records = []
        for row in rows:
            accepted = [r for r in state["requests"].values()
                        if r["state"] == "accepted" and r["args"].get("issue_key") == row["key"]]
            records.append(dict(row, sources=[{
                "request_id": r["id"], "operation": r["operation"], "args": r["args"],
                "source_ref": r["source_ref"], "payload": state["sources"][r["payload_sha256"]],
                "parsed": r["parsed"]} for r in accepted]))
        manifest = {"jira_site": inputs["jira_site"], "board_id": inputs["board_id"],
                    "sprint_selection": "user-selected", "user_selected_sprint": deepcopy(selected),
                    "selection_ref": inputs["selection_ref"], "inventory_complete": True,
                    "inventory_sprint_id": selected["id"], "inventory_ref": str(root / "inventory.json"),
                    "inventory": rows, "batch_size": batch_size, "classification_queue": [],
                    "reviews": [{"key": r["key"], "state": "Not started", "evidence_refs": [],
                                 "remaining_reads": ["analyse retained context; finish missing sources and verify linked events"],
                                 "source_gaps": [], "next_phase": "context"} for r in rows]}
        seed = {"schema": "sprint-wrapup-checkpoint-v1", "manifest": manifest,
                "workflow": {"rulesVersion": "pilot-v3.8.2", "commit": state["workflow_commit"]},
                "ledger": {"sprint": {"start": selected["startDate"], "actual_close": selected["completeDate"]},
                           "collection_complete": False, "outcomes": []},
                "source_checkpoint": None, "provenance": [{"collector_run": state["run_id"]}],
                "inventory_receipts": inventory["receipts"], "archived_outcomes": [],
                "classification_decisions": {}}
        outputs = {"inventory.json": inventory, "analysis-seed.json": seed,
                   "bundle.json": {"collector": _view(state), "selection": selected, "records": records,
                                   "source_gaps": _view(state)["source_gaps"]}}
        groups = defaultdict(deque)
        for record in records:
            groups[record["project"]].append(record)
        balanced = []
        while groups:
            for project in sorted(list(groups)):
                balanced.append(groups[project].popleft())
                if not groups[project]:
                    del groups[project]
        for index in range(0, len(balanced), batch_size):
            outputs["analysis-batch-%03d.json" % (index // batch_size + 1)] = {
                "selection": selected, "records": balanced[index:index + batch_size],
                "collector": _view(state)}
        for filename, value in outputs.items():
            _atomic(root / filename, packed(value))
        return dict(_view(state), exports={name: str(root / name) for name in outputs})
