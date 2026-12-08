"""Offline page-proof and work-queue controller for pilot-v3.8.2.

No network, filesystem or publishing operations occur here.

inspect_sprint_pages(board_id, pages):
  pages are raw authenticated Jira page objects with startAt, values and
  isLast and/or total. A successful explicit empty offset page also ends an
  otherwise metadata-light sequence. Never invent response fields.

plan_run(manifest, report_text=None, coverage=None):
  board_id; sprint_selection defaults to latest-closed with sprint_pages.
  user-selected instead needs user_selected_sprint and selection_ref.
  classification_queue (optional) retains ambiguous imported outcome records.
  inventory_complete: bool, inventory_ref: actual retained result reference
  inventory_sprint_id, inventory: [{key, project}]
  reviews: [{key, state, evidence_refs: [ref], remaining_reads: [description],
             source_gaps: [actual unavailable-read description], next_phase?: context/events/claims}]
  stop (optional): {kind, reason, evidence_ref}; actual provider/host evidence
  Only a ready result permits the completed report. Checkpoint after each batch.
"""

from collections import Counter, deque
from datetime import datetime
import hashlib

STATES = ("Reviewed to scope", "Limited by unavailable evidence", "Pending", "Not started")
PAGE_CONTRACT = (
    "Authenticated closed-sprint listing with a supported startAt parameter, "
    "raw startAt/values and terminal isLast/total or a successful empty offset "
    "page. A flattened display or requested limit alone is not page proof."
)


def _integer(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _instant(value):
    if not isinstance(value, str):
        raise ValueError("missing timestamp")
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.utcoffset() is None:
        raise ValueError("timestamp needs an explicit timezone")
    return result


def inspect_sprint_pages(board_id, pages):
    """Return need_page, verified, blocked or invalid; never assume completeness."""
    def result(status, reason, **extra):
        return dict(status=status, reason=reason, contract=PAGE_CONTRACT, **extra)
    if not _integer(board_id) or board_id == 0 or not isinstance(pages, list):
        return result("invalid", "board_id must be positive and pages must be a list")
    expected = 0
    identifiers = set()
    rows = []
    known_total = None
    terminal = False
    for index, wrapped in enumerate(pages):
        page = wrapped.get("data", wrapped) if isinstance(wrapped, dict) else wrapped
        if terminal:
            return result("invalid", "pages were supplied after a terminal receipt")
        if not isinstance(page, dict) or "startAt" not in page or "values" not in page:
            return result("blocked", "raw pagination metadata/values are not exposed")
        if not _integer(page["startAt"]) or page["startAt"] != expected:
            return result("invalid", "page offsets are missing, overlapping or discontinuous")
        values = page["values"]
        if not isinstance(values, list):
            return result("invalid", "values must be the returned page array")
        if "isLast" in page and not isinstance(page["isLast"], bool):
            return result("invalid", "isLast must be a response boolean")
        if "total" in page:
            total = page["total"]
            if not _integer(total):
                return result("invalid", "total must be a nonnegative response integer")
            if known_total is not None and total != known_total:
                return result("invalid", "listing total changed during collection; restart once")
            known_total = total
        for row in values:
            if not isinstance(row, dict) or not isinstance(row.get("id"), (int, str)):
                return result("invalid", "a sprint row has no usable identity")
            identity = str(row["id"])
            if identity in identifiers:
                return result("invalid", "sprint IDs repeat across pages")
            identifiers.add(identity)
            rows.append(row)
        expected += len(values)
        if known_total is not None and expected > known_total:
            return result("invalid", "returned rows exceed the response total")
        flag = page.get("isLast")
        if flag is False and not values:
            return result("invalid", "nonterminal empty page made no progress")
        if flag is False and known_total is not None and expected >= known_total:
            return result("invalid", "isLast conflicts with the response total")
        terminal = flag is True or (
            flag is None and (
                (known_total is not None and expected == known_total) or not values
            )
        )
        if terminal and known_total is not None and expected != known_total:
            return result("invalid", "terminal page does not reconcile with total")
    if not terminal:
        return result("need_page", "fetch the next native offset page",
                      next_request={"state": "closed", "startAt": expected, "maxResults": 50},
                      pages_read=len(pages), rows_read=len(rows))
    candidates = []
    foreign = 0
    for row in rows:
        if row.get("state") != "closed":
            return result("invalid", "closed-sprint query returned a nonclosed row")
        if "originBoardId" not in row:
            return result("blocked", "origin-board metadata is not exposed",
                          metadata_needed_for=str(row["id"]))
        if str(row["originBoardId"]) != str(board_id):
            foreign += 1
            continue
        try:
            start, close = _instant(row.get("startDate")), _instant(row.get("completeDate"))
            if close < start:
                raise ValueError("completion precedes start")
            numeric_id = int(row["id"])
        except (TypeError, ValueError) as error:
            return result("blocked", "candidate metadata needs authenticated resolution: " + str(error),
                          metadata_needed_for=str(row["id"]))
        candidates.append((close, numeric_id, row))
    if not candidates:
        return result("blocked", "no usable board-owned closed sprint was returned")
    selected = max(candidates, key=lambda item: (item[0], item[1]))[2]
    return result("verified", "contiguous native pages reached a reconciled terminal receipt",
                  selected=selected, pages_read=len(pages), rows_read=len(rows),
                  foreign_excluded=foreign, owned_candidates=len(candidates))



def inspect_selection(manifest):
    """Validate either native latest-closed proof or explicit user selection.

    user-selected needs user_selected_sprint in native field names, including
    closed state, and selection_ref identifying the current authorised input.
    Its user_selected status never proves board ownership or latest ranking.
    """
    if not isinstance(manifest, dict):
        return {"status": "invalid", "reason": "manifest must be an object"}
    mode = manifest.get("sprint_selection", "latest-closed")
    if mode == "latest-closed":
        result = inspect_sprint_pages(manifest.get("board_id"), manifest.get("sprint_pages", []))
        return dict(result, mode=mode, latest_verified=result["status"] == "verified")
    if mode != "user-selected":
        return {"status": "invalid", "reason": "unknown sprint_selection mode"}
    board = manifest.get("board_id")
    row = manifest.get("user_selected_sprint")
    ref = manifest.get("selection_ref")
    if not _integer(board) or board == 0 or not isinstance(row, dict):
        return {"status": "invalid", "reason": "user selection needs board_id and user_selected_sprint"}
    if not isinstance(ref, str) or not ref.strip():
        return {"status": "invalid", "reason": "user selection needs its authorised selection_ref"}
    if (not _integer(row.get("id")) or row["id"] == 0
            or row.get("state") != "closed" or not _integer(row.get("originBoardId"))
            or row.get("originBoardId") != board
            or not isinstance(row.get("name"), str) or not row["name"].strip()):
        return {"status": "invalid", "reason": "user selection needs a closed sprint ID/name and matching supplied board"}
    try:
        if _instant(row.get("completeDate")) < _instant(row.get("startDate")):
            raise ValueError("completion precedes start")
    except (TypeError, ValueError) as error:
        return {"status": "invalid", "reason": "invalid user-selected window: " + str(error)}
    return {
        "status": "user_selected", "mode": mode, "selected": dict(row),
        "selection_ref": ref, "latest_verified": False,
        "reason": "explicit user-selected closed sprint and window; no latest-sprint ranking claimed",
    }


def _strings(value):
    return isinstance(value, list) and all(isinstance(v, str) and v.strip() for v in value)


def _balanced(rows):
    groups = {}
    for row in rows:
        groups.setdefault(row["project"], deque()).append(row)
    ordered = []
    while any(groups.values()):
        for project in sorted(groups):
            if groups[project]:
                ordered.append(groups[project].popleft())
    return ordered


def plan_run(manifest, report_text=None, coverage=None):
    """Return the next work, checkpoint or ready decision from actual run data."""
    def decision(action, reason, **extra):
        output = dict(next_action=action, reason=reason, may_render_report=False, **extra)
        stop = manifest.get("stop") if isinstance(manifest, dict) else None
        if stop is not None and action not in ("ready", "invalid", "capability_gap"):
            kinds = {"tool_budget", "runtime_deadline", "provider_failure", "capability_gap"}
            if (not isinstance(stop, dict) or not isinstance(stop.get("kind"), str) or stop.get("kind") not in kinds
                    or not isinstance(stop.get("reason"), str) or not stop["reason"].strip()
                    or not isinstance(stop.get("evidence_ref"), str) or not stop["evidence_ref"].strip()):
                return dict(next_action="invalid", reason="stop needs an actual supported kind, reason and evidence_ref",
                            may_render_report=False)
            output.update(next_action="checkpoint", resume_action=action, stop=stop)
        return output
    if not isinstance(manifest, dict):
        return decision("invalid", "manifest must be an object")
    proof = inspect_selection(manifest)
    if proof["status"] == "need_page":
        return decision("fetch_sprint_page", proof["reason"], request=proof["next_request"], selection=proof)
    if proof["status"] not in ("verified", "user_selected"):
        action = "capability_gap" if proof["status"] == "blocked" else "invalid"
        return decision(action, proof["reason"], selection=proof, required_contract=proof.get("contract", "explicit closed-sprint selection and dated input reference"))
    if manifest.get("inventory_complete") is not True:
        return decision("collect_inventory", "finish the visible cross-project issue query", selection=proof)
    if (str(manifest.get("inventory_sprint_id")) != str(proof["selected"]["id"])
            or not isinstance(manifest.get("inventory_ref"), str) or not manifest["inventory_ref"].strip()):
        return decision("invalid", "inventory must reference this selected sprint and a retained terminal-query receipt")
    inventory, reviews = manifest.get("inventory"), manifest.get("reviews", [])
    if not isinstance(inventory, list) or not isinstance(reviews, list):
        return decision("invalid", "inventory and reviews must be lists")
    keys = set()
    for row in inventory:
        if (not isinstance(row, dict) or not isinstance(row.get("key"), str) or not row["key"].strip()
                or not isinstance(row.get("project"), str) or not row["project"].strip()
                or row["key"] in keys):
            return decision("invalid", "inventory keys/projects must be present and unique")
        keys.add(row["key"])
    by_key = {}
    for row in reviews:
        if not isinstance(row, dict) or not isinstance(row.get("key"), str) or row.get("key") not in keys or row["key"] in by_key:
            return decision("invalid", "review keys must be unique members of the inventory")
        state = row.get("state")
        if state not in STATES:
            return decision("invalid", "unknown review state")
        if not all(_strings(row.get(field)) for field in ("evidence_refs", "remaining_reads", "source_gaps")):
            return decision("invalid", "review evidence_refs/remaining_reads/source_gaps must be string lists")
        if state in STATES[:2] and (not row["evidence_refs"] or row["remaining_reads"]):
            return decision("invalid", "terminal review state needs evidence and no remaining accessible reads")
        if state == STATES[0] and row["source_gaps"]:
            return decision("invalid", "a reviewed issue with required source gaps must be Limited")
        if state == STATES[1] and not row["source_gaps"]:
            return decision("invalid", "Limited needs an actual required-source gap")
        if state == STATES[2] and not row["remaining_reads"]:
            return decision("invalid", "Pending needs the next accessible reads")
        if state == STATES[2] and row.get("next_phase", "context") not in ("context", "events", "claims"):
            return decision("invalid", "Pending next_phase must be context, events or claims")
        by_key[row["key"]] = row
    work = []
    counts = Counter({state: 0 for state in STATES})
    for item in inventory:
        row = by_key.get(item["key"], {"key": item["key"], "state": STATES[3],
                                     "remaining_reads": ["inspect context, full supported comments and source links"]})
        counts[row["state"]] += 1
        if row["state"] in STATES[2:]:
            work.append(dict(key=item["key"], project=item["project"], state=row["state"],
                             phase="context" if row["state"] == STATES[3] else row.get("next_phase", "context"),
                             remaining_reads=row["remaining_reads"] or ["start the bounded issue assessment"]))
    classification = manifest.get("classification_queue", [])
    if (not isinstance(classification, list)
            or any(not isinstance(row, dict) or not isinstance(row.get("id"), str)
                   or not row["id"].strip() for row in classification)
            or len({row["id"] for row in classification}) != len(classification)):
        return decision("invalid", "classification_queue must contain unique outcome records")
    if work:
        batch_size = manifest.get("batch_size", 15)
        if not _integer(batch_size) or batch_size == 0:
            return decision("invalid", "batch_size must be a positive integer")
        unstarted = _balanced([r for r in work if r["state"] == STATES[3]])
        pending = []
        for phase in ("context", "events", "claims"):
            pending.extend(_balanced([r for r in work if r["state"] == STATES[2] and r["phase"] == phase]))
        batch = (unstarted + pending)[:batch_size]
        return decision("review_batch", "accessible required review work remains",
                        batch=batch, counts=dict(counts), selection=proof)
    if classification:
        return decision("classify_outcomes", "classify retained outcomes before drafting; do not drop them",
                        outcomes=classification, counts=dict(counts), selection=proof)
    limited = counts[STATES[1]]
    common = dict(counts=dict(counts), selection=proof, collection_complete=limited == 0)
    if report_text is None:
        return decision("draft_report", "accessible scope is finished; draft all supported outcomes", **common)
    if not isinstance(report_text, str):
        return decision("invalid", "report_text must be a string")
    if coverage is None:
        return decision("validate_report", "run the pinned section validator on this exact draft", **common)
    if not isinstance(coverage, dict) or coverage.get("status") not in ("pass", "partial", "fail"):
        return decision("invalid", "coverage must be the actual validate_report result")
    digest = hashlib.sha256(report_text.encode("utf-8")).hexdigest()
    if coverage.get("report_sha256") != digest:
        return decision("validate_report", "draft changed or validation result lacks its report fingerprint", **common)
    if coverage["status"] == "fail":
        return decision("repair_report", "fix the validator's missing outcomes/headings or invalid inputs",
                        coverage=coverage, **common)
    window = coverage.get("sprint_window")
    if window is None:
        return decision("validate_report", "validation is missing its sprint window; rerun the pinned validator", **common)
    selected = proof["selected"]
    try:
        same_window = (
            isinstance(window, dict)
            and _instant(window.get("start")) == _instant(selected["startDate"])
            and _instant(window.get("actual_close")) == _instant(selected["completeDate"])
        )
    except ValueError:
        same_window = False
    if not same_window:
        return decision("reconcile_coverage", "set the ledger to the selected sprint start and actual close, then revalidate",
                        **common)
    if coverage.get("collection_complete") is not (limited == 0):
        return decision("reconcile_coverage", "derive collection_complete from the finished run manifest", **common)
    if coverage.get("unverified_candidates") and limited == 0:
        return decision("reconcile_reviews", "unverified required candidates need source gaps or more review", **common)
    if coverage["status"] == "pass" and limited:
        return decision("reconcile_coverage", "required source gaps cannot produce a full-collection Pass", **common)
    if coverage["status"] == "partial" and limited == 0:
        return decision("reconcile_coverage", "unexplained partial validation needs reconciliation", **common)
    ready = decision("ready", "all accessible required work finished and this draft was validated", **common)
    ready.update(may_render_report=True,
                 completion="complete_with_source_limits" if limited else "complete")
    return ready
