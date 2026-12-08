"""Pure inventory validation and checkpoint mapping.

validate_inventory(inventory):
  inventory is a lossless projection of an opened inventory or live results:
    jira_site, board_id, sprint_id
    issues: [{key, project, id?: null or source numeric ID}]
    receipts: [{jql, keys: actual returned keys, success: true,
                source_ref?: opened artifact/result reference, response_text?: actual reply}]
  Receipts preserve base sprint scope and ASC order. Default key-exclusions ends
  in an evidenced empty query. pagination=native-cursor instead validates token
  continuity and explicit is_last, with next_page_token_in/out on each receipt.
  Return (site, board_id, sprint_id, issues); invalid input raises an error.

prepare_resume(inventory, checkpoint, *, selection_ref, inventory_ref,
               checkpoint_ref, workflow_commit):
  checkpoint is the diagnostic checkpoint-v1 or this module's canonical export.
  A diagnostic workflow pin may differ: preserve its provenance and use the
  supplied loaded workflow_commit for this run. Never require recoveryOpen.

apply_classifications(prepared, assignments):
  assignments is {outcome_id: {kind: canonical kind, reason: evidence-based reason}}.
  Ambiguous/unknown in-window kinds are retained in classification_queue. They
  cannot disappear or approve a final report without explicit classification.

export_checkpoint(prepared):
  Return a JSON-serializable canonical checkpoint after updating its manifest and
  ledger from actual work. The host must create and reopen a private attachment.
  Returning this object alone is not proof of persistence or fresh-thread recovery.
"""

from copy import deepcopy
import re
from urllib.parse import urlsplit

VERSION = "pilot-v3.9.1"
SCHEMA = "sprint-wrapup-checkpoint-v1"
DIAGNOSTIC_SCHEMA = "oape-standalone-sprint-diagnostic-checkpoint-v1"
STATES = ("Reviewed to scope", "Limited by unavailable evidence", "Pending", "Not started")
ALIASES = {
    "follow_up_pr_opened": "recorded_action",
    "corrective_ci_config_merge": "documented_improvement",
    "design_decision": "decision",
    "release_plan_decision": "decision",
    "release_configuration_merge": "implementation_merge",
    "configuration_validation": "validation_success",
    "validation_document_lead": "validation_success",
}
KEY = re.compile(r"[A-Z][A-Z0-9_]*-[1-9][0-9]*")
QUERY = re.compile(
    r"(?:sprint\s*=\s*(?P<plain>[0-9]+)|\(\s*sprint\s*=\s*(?P<wrapped>[0-9]+)\s*\))"
    r"(?:\s+AND\s+key\s+NOT\s+IN\s*\((?P<excluded>[^)]*)\))?"
    r"\s+ORDER\s+BY\s+key\s+ASC", re.IGNORECASE,
)


def _resume_require(condition, message):
    if not condition:
        raise ValueError(message)


def _resume_text(value):
    return isinstance(value, str) and bool(value.strip())


def _resume_number(value):
    _resume_require(not isinstance(value, bool) and isinstance(value, (int, str))
                    and str(value).isdigit() and int(value) > 0, "identity must be a positive integer")
    return int(value)


def _resume_site(value):
    _resume_require(_resume_text(value), "jira_site is required")
    parsed = urlsplit(value)
    _resume_require(parsed.scheme == "https" and parsed.hostname
                    and parsed.username is None and parsed.password is None
                    and not parsed.query and not parsed.fragment
                    and parsed.path in ("", "/"), "jira_site must be an HTTPS site origin")
    return "https://" + parsed.netloc.lower()


def _resume_strings(value, name):
    _resume_require(isinstance(value, list) and all(_resume_text(v) for v in value),
                    name + " must be a list of nonempty strings")


def validate_inventory(inventory):
    """Reconcile a fresh or retained inventory against actual Jira page receipts."""
    _resume_require(isinstance(inventory, dict), "inventory must be a projected JSON object")
    site = _resume_site(inventory.get("jira_site"))
    board = _resume_number(inventory.get("board_id"))
    sprint = _resume_number(inventory.get("sprint_id"))
    rows, receipts = inventory.get("issues"), inventory.get("receipts")
    _resume_require(isinstance(rows, list) and isinstance(receipts, list) and receipts,
                    "inventory needs issues and original pagination receipts")
    by_key = {}
    for source in rows:
        _resume_require(isinstance(source, dict), "inventory issue must be an object")
        key, project = source.get("key"), source.get("project")
        if isinstance(project, dict):
            project = project.get("key")
        _resume_require(isinstance(key, str) and KEY.fullmatch(key)
                        and project == key.rsplit("-", 1)[0], "issue key/project is invalid or inconsistent")
        _resume_require(key not in by_key, "inventory has duplicate keys")
        row = deepcopy(source)
        row["project"] = project
        if row.get("id") is not None:
            _resume_number(row["id"])
        by_key[key] = row
    pagination = inventory.get("pagination", "key-exclusions")
    _resume_require(pagination in ("key-exclusions", "native-cursor"), "unknown inventory pagination method")
    seen, terminal, expected_token, used_tokens = set(), False, None, set()
    for receipt in receipts:
        _resume_require(not terminal, "inventory has receipts after its terminal page/query")
        _resume_require(isinstance(receipt, dict) and receipt.get("success") is True,
                        "inventory receipt must record an actual successful read")
        query, keys = receipt.get("jql"), receipt.get("keys")
        _resume_require(isinstance(keys, list) and all(isinstance(k, str) and KEY.fullmatch(k) for k in keys),
                        "receipt keys must be the actual returned key list")
        match = QUERY.fullmatch(query.strip()) if isinstance(query, str) else None
        _resume_require(match is not None and int(match.group("plain") or match.group("wrapped")) == sprint,
                        "receipt changed the sprint scope/order or added an unsupported filter")
        raw_excluded = match.group("excluded")
        if pagination == "key-exclusions":
            exclusions = [] if raw_excluded is None else [
                part.strip().strip("\"'") for part in raw_excluded.split(",")
            ]
            _resume_require(all(KEY.fullmatch(k) for k in exclusions)
                            and len(exclusions) == len(set(exclusions))
                            and set(exclusions) == seen, "receipt must exclude every previously seen key exactly")
        else:
            _resume_require(raw_excluded is None, "native cursor query must retain its base scope")
            _resume_require(receipt.get("next_page_token_in") == expected_token,
                            "native cursor input does not continue the preceding page")
            last, next_token = receipt.get("is_last"), receipt.get("next_page_token_out")
            _resume_require(isinstance(last, bool), "native cursor receipt needs terminal is_last")
            if expected_token is not None:
                used_tokens.add(expected_token)
            if not last:
                _resume_require(keys and _resume_text(next_token)
                                and next_token not in used_tokens,
                                "native cursor must advance with rows until a terminal page")
            expected_token = next_token
        _resume_require(len(keys) == len(set(keys)) and not seen.intersection(keys),
                        "inventory receipt returned duplicate or previously seen keys")
        _resume_require(all(k in by_key for k in keys), "receipt key is missing from inventory")
        _resume_require(_resume_text(receipt.get("source_ref")) or _resume_text(receipt.get("response_text")),
                        "receipt needs its retained source reference or actual response text")
        seen.update(keys)
        terminal = receipt["is_last"] if pagination == "native-cursor" else not keys
    _resume_require(terminal and seen == set(by_key),
                    "inventory needs terminal pagination proof and all rows must reconcile")
    return site, board, sprint, list(by_key.values())


def review_counts(reviews):
    """Count all four review states from validated review rows."""
    counts = dict.fromkeys(STATES, 0)
    for row in reviews:
        counts[row["state"]] += 1
    return counts


def _resume_reviews(raw, inventory):
    _resume_require(isinstance(raw, (dict, list)), "checkpoint reviews must be a key map or list")
    rows = (dict(v, key=k) for k, v in raw.items()) if isinstance(raw, dict) else raw
    available = {row["key"] for row in inventory}
    seen, result, advisories = set(), [], []
    for source in rows:
        _resume_require(isinstance(source, dict), "checkpoint review must be an object")
        key, state = source.get("key"), source.get("state")
        _resume_require(key in available and key not in seen, "checkpoint review is duplicate or outside inventory")
        _resume_require(state in STATES, "checkpoint has an unknown review state")
        seen.add(key)
        row = deepcopy(source)
        for field in ("evidence_refs", "remaining_reads", "source_gaps"):
            _resume_strings(row.get(field), field)
        if state in STATES[:2]:
            _resume_require(row["evidence_refs"] and not row["remaining_reads"],
                            "terminal review needs evidence and no remaining accessible reads")
        if state == STATES[1]:
            _resume_require(row["source_gaps"], "Limited review needs its required source gap")
        if state == STATES[0] and row["source_gaps"]:
            # Diagnostic reviews use source_gaps for advisory limits as well.
            # Preserve their declared bounded scope, without deleting those limits.
            row["advisory_limits"] = list(dict.fromkeys(
                row.get("advisory_limits", []) + row["source_gaps"]))
            row["source_gaps"] = []
            advisories.append(key)
        if state == STATES[2]:
            _resume_require(row["remaining_reads"], "Pending review needs remaining accessible reads")
        comments = row.get("comments")
        if state == STATES[0] and isinstance(comments, dict):
            _resume_require(comments.get("read") == comments.get("total"),
                            "Reviewed record has incomplete declared comment collection")
        result.append(row)
    for item in inventory:
        if item["key"] not in seen:
            result.append({
                "key": item["key"], "state": STATES[3], "evidence_refs": [],
                "remaining_reads": ["inspect context, supported comment pages and source links"],
                "source_gaps": [], "next_phase": "context",
            })
    return result, seen, advisories


def _resume_outcome(source, projects):
    _resume_require(isinstance(source, dict) and _resume_text(source.get("id"))
                    and _resume_text(source.get("kind")) and isinstance(source.get("verified"), bool),
                    "outcome needs id, kind and boolean verified")
    row = deepcopy(source)
    keys = row.get("issue_keys")
    if keys is None:
        keys = [row.get("issue")]
    _resume_require(isinstance(keys, list) and keys and all(k in projects for k in keys),
                    "outcome issue associations must belong to the inventory")
    row["issue_keys"] = list(dict.fromkeys(keys))
    row["projects"] = sorted({projects[k] for k in keys})
    if row["verified"]:
        parse_instant(row.get("event_at"))
        url = urlsplit(row.get("source_url", ""))
        _resume_require(url.scheme in ("https", "http") and url.netloc and not url.username and not url.password,
                        "verified outcome needs a direct HTTP(S) source URL")
    return row


def prepare_resume(inventory, checkpoint, *, selection_ref, inventory_ref,
                   checkpoint_ref, workflow_commit):
    """Map opened attachment data; invalid input never silently becomes completed work."""
    try:
        for value in (selection_ref, inventory_ref, checkpoint_ref):
            _resume_require(_resume_text(value), "selection and attachment references are required")
        _resume_require(isinstance(workflow_commit, str) and re.fullmatch(r"[0-9a-f]{40}", workflow_commit),
                        "workflow_commit must be the exact loaded SHA")
        site, board, sprint, inventory_rows = validate_inventory(inventory)
        _resume_require(isinstance(checkpoint, dict), "checkpoint must be an opened JSON object")
        schema = checkpoint.get("schema")
        if schema == DIAGNOSTIC_SCHEMA:
            fixture, raw_reviews = checkpoint.get("fixture", {}), checkpoint.get("review")
            raw_outcomes = checkpoint.get("outcomes")
            scope = checkpoint.get("scope", {})
            _resume_require(isinstance(scope, dict) and isinstance(raw_reviews, dict), "diagnostic scope/review missing")
            scope_keys = scope.get("batch_a", []) + scope.get("batch_b", [])
            _resume_require(len(scope_keys) == len(set(scope_keys)) and set(scope_keys) == set(raw_reviews),
                            "diagnostic scope and review keys must reconcile")
            source_checkpoint = deepcopy(checkpoint)
            manifest_extra, previous = {}, []
        elif schema == SCHEMA:
            old = checkpoint.get("manifest", {})
            _resume_require(old.get("sprint_selection") == "user-selected",
                            "this importer resumes user-selected mode only; retain native proof for latest-closed runs")
            selected = old.get("user_selected_sprint", {})
            _resume_require(selected.get("state") == "closed"
                            and selected.get("originBoardId") == old.get("board_id"),
                            "canonical checkpoint has contradictory sprint state or supplied board")
            fixture = dict(site=old.get("jira_site"), board_id=old.get("board_id"),
                           sprint_id=selected.get("id"), sprint_name=selected.get("name"),
                           start=selected.get("startDate"), actual_close=selected.get("completeDate"))
            old_ledger = checkpoint.get("ledger", {})
            old_window = old_ledger.get("sprint", {})
            _resume_require(parse_instant(old_window.get("start")) == parse_instant(fixture["start"])
                            and parse_instant(old_window.get("actual_close")) == parse_instant(fixture["actual_close"]),
                            "canonical checkpoint manifest and ledger windows differ")
            if {"jira_site", "board_id", "sprint_id"}.intersection(old_window):
                _resume_require(_resume_site(old_window.get("jira_site")) == site
                                and _resume_number(old_window.get("board_id")) == board
                                and _resume_number(old_window.get("sprint_id")) == sprint,
                                "canonical checkpoint ledger site/board/sprint differs from inventory")
            raw_reviews = old.get("reviews")
            raw_outcomes = old_ledger.get("outcomes")
            source_checkpoint = deepcopy(checkpoint.get("source_checkpoint"))
            manifest_extra = deepcopy(old)
            previous = deepcopy(checkpoint.get("provenance", []))
        else:
            raise ValueError("unsupported checkpoint schema")
        _resume_require(_resume_site(fixture.get("site")) == site
                        and _resume_number(fixture.get("board_id")) == board
                        and _resume_number(fixture.get("sprint_id")) == sprint,
                        "checkpoint and inventory site/board/sprint differ")
        start, close = parse_instant(fixture.get("start")), parse_instant(fixture.get("actual_close"))
        _resume_require(close >= start and _resume_text(fixture.get("sprint_name")), "invalid selected sprint window/name")
        reviews, imported_keys, advisories = _resume_reviews(raw_reviews, inventory_rows)
        projects = {r["key"]: r["project"] for r in inventory_rows}
        _resume_require(isinstance(raw_outcomes, list), "checkpoint outcomes must be a list")
        ledger_rows, queue, archived, identifiers = [], [], [], set()
        for source in raw_outcomes:
            row = _resume_outcome(source, projects)
            _resume_require(row["id"] not in identifiers, "checkpoint contains duplicate outcome IDs")
            identifiers.add(row["id"])
            if row["verified"] and not start <= parse_instant(row["event_at"]) <= close:
                archived.append(dict(row, disposition="outside selected window"))
                continue
            if row["kind"] == "test_pr_closed_unmerged":
                archived.append(dict(row, disposition="context only; not a merge or a setback"))
                continue
            original_kind = row["kind"]
            row["kind"] = ALIASES.get(original_kind, original_kind)
            if row["kind"] != original_kind:
                row["original_kind"] = original_kind
            # Remove obsolete checkpoint progress prose only; retain the original artifact verbatim.
            issue = row.get("issue")
            if isinstance(issue, str) and row.get("details"):
                stale = issue + " itself remains Not started."
                if stale in row["details"] and any(r["key"] == issue and r["state"] != STATES[3] for r in reviews):
                    row["original_details"] = row["details"]
                    row["details"] = row["details"].replace(stale, "").strip()
            if row["kind"] not in KIND_SECTION:
                queue.append(row)
            else:
                ledger_rows.append(row)
        # Canonical exports keep classification and audit records outside the active ledger.
        if schema == SCHEMA:
            archived.extend(deepcopy(checkpoint.get("archived_outcomes", [])))
            for source in checkpoint["manifest"].get("classification_queue", []):
                row = _resume_outcome(source, projects)
                _resume_require(row["id"] not in identifiers, "duplicate queued outcome identity")
                identifiers.add(row["id"])
                queue.append(row)
        manifest = manifest_extra
        old_stop = manifest.pop("stop", None)
        selected = {
            "id": sprint, "name": fixture["sprint_name"], "state": "closed",
            "originBoardId": board, "startDate": fixture["start"], "completeDate": fixture["actual_close"],
        }
        manifest.update({
            "jira_site": site, "board_id": board, "sprint_selection": "user-selected",
            "user_selected_sprint": selected, "selection_ref": selection_ref,
            "inventory_complete": True, "inventory_sprint_id": sprint, "inventory_ref": inventory_ref,
            "inventory_receipts": deepcopy(inventory["receipts"]),
            "inventory_pagination": inventory.get("pagination", "key-exclusions"),
            "inventory": inventory_rows, "reviews": reviews, "classification_queue": queue,
            "batch_size": manifest.get("batch_size", 15),
        })
        manifest.pop("sprint_pages", None)
        ledger = {
            "sprint": {"jira_site": site, "board_id": board, "sprint_id": sprint,
                       "start": fixture["start"], "actual_close": fixture["actual_close"]},
            "collection_complete": _resume_collection_complete(manifest),
            "outcomes": ledger_rows,
        }
        provenance = previous + [{
            "checkpoint_ref": checkpoint_ref, "inventory_ref": inventory_ref,
            "source_schema": schema, "source_workflow": deepcopy(checkpoint.get("workflow")),
            "loaded_workflow_commit": workflow_commit, "previous_stop": old_stop,
        }]
        return {
            "status": "mapped", "manifest": manifest, "ledger": ledger,
            "archived_outcomes": archived, "source_checkpoint": source_checkpoint,
            "classification_decisions": deepcopy(checkpoint.get("classification_decisions", {})),
            "inventory_receipts": manifest["inventory_receipts"], "provenance": provenance,
            "workflow": {"rulesVersion": VERSION, "commit": workflow_commit},
            "mapping_receipt": {
                "inventory_issues": len(inventory_rows), "imported_reviews": len(imported_keys),
                "new_not_started": len(inventory_rows) - len(imported_keys), "counts": review_counts(reviews),
                "advisory_limits_preserved_for": advisories, "outcomes_to_classify": [r["id"] for r in queue],
                "recovery_marker_required": False,
            },
        }
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        return {"status": "invalid", "errors": [str(error)]}


def _resume_collection_complete(manifest):
    inventory, reviews = manifest.get("inventory", []), manifest.get("reviews", [])
    return (
        not manifest.get("classification_queue")
        and len(reviews) == len(inventory)
        and {r.get("key") for r in reviews} == {r.get("key") for r in inventory}
        and all(r.get("state") == STATES[0] and not r.get("remaining_reads")
                and not r.get("source_gaps") for r in reviews)
    )


def apply_classifications(prepared, assignments):
    """Resolve ambiguous kinds from retained evidence; preserve why each choice was made."""
    result = deepcopy(prepared)
    _resume_require(result.get("status") == "mapped" and isinstance(assignments, dict),
                    "classification needs mapped state and assignment objects")
    queue = {r["id"]: r for r in result["manifest"].get("classification_queue", [])}
    _resume_require(set(assignments) <= set(queue), "assignment references an outcome not awaiting classification")
    decisions = result.setdefault("classification_decisions", {})
    for identifier, assignment in assignments.items():
        _resume_require(isinstance(assignment, dict) and assignment.get("kind") in KIND_SECTION
                        and _resume_text(assignment.get("reason")),
                        "classification needs a canonical kind and evidence-based reason")
        row = queue.pop(identifier)
        row["original_kind"] = row["kind"]
        row["kind"] = assignment["kind"]
        row["classification_reason"] = assignment["reason"]
        result["ledger"]["outcomes"].append(row)
        decisions[identifier] = deepcopy(assignment)
    result["manifest"]["classification_queue"] = list(queue.values())
    result["mapping_receipt"]["outcomes_to_classify"] = list(queue)
    result["ledger"]["collection_complete"] = _resume_collection_complete(result["manifest"])
    return result


def export_checkpoint(prepared):
    """Create canonical data for host-managed private persistence, not a persistence receipt."""
    _resume_require(isinstance(prepared, dict) and prepared.get("status") == "mapped",
                    "export needs a mapped run state")
    result = deepcopy(prepared)
    result["schema"] = SCHEMA
    result.pop("status", None)
    manifest = result["manifest"]
    result["inventory_receipts"] = manifest["inventory_receipts"]
    result["ledger"]["collection_complete"] = _resume_collection_complete(manifest)
    result["review_totals"] = review_counts(manifest["reviews"])
    return result
