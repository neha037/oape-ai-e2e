"""Offline section-coverage checks for pilot-v3.9.1.

Call validate_report(ledger, report_text) in an existing Python runtime.
This module performs no network calls, file reads/writes or publishing.

ledger schema:
  sprint: {start: timezone-aware ISO timestamp, actual_close: timestamp}
    The controller also checks the ledger's jira_site, board_id and sprint_id.
  collection_complete: bool; false if inventory/discovery/review is incomplete
  outcomes: [{id, kind, verified: bool, source_url, event_at, projects?, issue_keys?}]

Use original primary-source records to build the ledger before writing.
Unverified candidates can omit source_url/event_at and keep the result Partial.
A source citation must appear inside its required retrospective section.
This checks supplied-record coverage, not upstream completeness or claim truth.
"""

from datetime import datetime
from html import unescape
import hashlib
import re
from urllib.parse import urlsplit, urlunsplit

SECTIONS = (
    "What went well",
    "What didn’t go well",
    "Where are you stuck / confused? Challenges / Blockers?",
    "What have you learnt?",
    "Action",
)
KIND_SECTION = {
    "proposal_merge": SECTIONS[0],
    "design_approval": SECTIONS[0],
    "implementation_merge": SECTIONS[0],
    "release": SECTIONS[0],
    "documented_improvement": SECTIONS[0],
    "validation_success": SECTIONS[0],
    "setback": SECTIONS[1],
    "validation_failure": SECTIONS[1],
    "blocker_report": SECTIONS[2],
    "lesson": SECTIONS[3],
    "decision": SECTIONS[3],
    "recorded_action": SECTIONS[4],
}
URL_PATTERN = re.compile(r"""https?://[^\s<>|"\]\)]+""")


def _normalise_heading(text):
    return text.replace("’", "'").casefold()


def parse_instant(value):
    """Parse a timestamp that identifies an instant independently of host timezone."""
    if not isinstance(value, str):
        raise ValueError("timestamp must be a string")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset() is None:
        raise ValueError("timestamp needs an explicit timezone")
    return parsed


def _canonical_url(value):
    if not isinstance(value, str):
        raise ValueError("source_url must be a string")
    parsed = urlsplit(unescape(value).rstrip(".,;"))
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("source_url must be an absolute HTTP(S) URL")
    return urlunsplit((
        parsed.scheme.lower(),
        parsed.netloc.lower(),
        parsed.path.rstrip("/"),
        parsed.query,
        parsed.fragment,
    ))


def _section_links(report):
    links = {section: set() for section in SECTIONS}
    seen = set()
    active = None
    for line in report.splitlines():
        normalised = _normalise_heading(line.strip())
        # No content after the audit appendix can count as report coverage.
        if re.match(r"^[\W_]*private coverage appendix\b", normalised):
            break
        if any(re.match(r"^[\W_]*" + re.escape(marker) + r"\b", normalised) for marker in (
            "project roundup", "about this preview"
        )):
            active = None
        heading_found = False
        for section in SECTIONS:
            name = _normalise_heading(section)
            position = normalised.find(name)
            if position < 0:
                continue
            prefix = normalised[:position]
            suffix = normalised[position + len(name):]
            if not re.search(r"\w", prefix) and not suffix.strip(" *:_#"):
                active = section
                seen.add(section)
                heading_found = True
                break
        if heading_found or active is None:
            continue
        for match in URL_PATTERN.finditer(unescape(line)):
            try:
                links[active].add(_canonical_url(match.group()))
            except ValueError:
                # A malformed rendered link cannot satisfy a required citation.
                continue
    return seen, links


def validate_report(ledger, report_text):
    """Return pass/partial/fail plus exact missing source/section placements."""
    result = {
        "status": "fail",
        "input_errors": [],
        "missing_sections": [],
        "missing_outcomes": [],
        "eligible_outcomes": [],
        "excluded_outcomes": [],
        "unverified_candidates": [],
        "collection_complete": False,
        "report_sha256": hashlib.sha256(report_text.encode("utf-8")).hexdigest() if isinstance(report_text, str) else None,
        "limitation": (
            "Checks citation placement against supplied outcome records; "
            "does not discover missing sources or verify report wording."
        ),
    }
    if not isinstance(ledger, dict) or not isinstance(report_text, str):
        result["input_errors"].append("ledger must be an object and report_text a string")
        return result
    if not isinstance(ledger.get("collection_complete"), bool):
        result["input_errors"].append("collection_complete must be explicitly true or false")
    else:
        result["collection_complete"] = ledger["collection_complete"]
    sprint = ledger.get("sprint")
    try:
        if not isinstance(sprint, dict):
            raise ValueError("sprint must be an object")
        start = parse_instant(sprint.get("start"))
        close = parse_instant(sprint.get("actual_close"))
        if close < start:
            raise ValueError("actual_close precedes start")
    except (TypeError, ValueError) as error:
        result["input_errors"].append("invalid sprint window: " + str(error))
        return result
    result["sprint_window"] = {"start": start.isoformat(), "actual_close": close.isoformat()}
    outcomes = ledger.get("outcomes")
    if not isinstance(outcomes, list):
        result["input_errors"].append("outcomes must be a list")
        return result
    seen, links = _section_links(report_text)
    result["missing_sections"] = [section for section in SECTIONS if section not in seen]
    identifiers = set()
    for row in outcomes:
        if not isinstance(row, dict):
            result["input_errors"].append("each outcome must be an object")
            continue
        identifier = row.get("id")
        if not isinstance(identifier, str) or not identifier or identifier in identifiers:
            result["input_errors"].append("outcome IDs must be unique nonempty strings")
            continue
        identifiers.add(identifier)
        kind = row.get("kind")
        if not isinstance(kind, str) or kind not in KIND_SECTION:
            result["input_errors"].append(identifier + ": unsupported outcome kind")
            continue
        section = KIND_SECTION[kind]
        if "required_section" in row and row["required_section"] != section:
            result["input_errors"].append(identifier + ": kind/required_section conflict")
            continue
        if not isinstance(row.get("verified"), bool):
            result["input_errors"].append(identifier + ": verified must be a boolean")
            continue
        if row["verified"] is False:
            result["unverified_candidates"].append(identifier)
            continue
        try:
            event = parse_instant(row.get("event_at"))
            source = _canonical_url(row.get("source_url"))
        except (TypeError, ValueError) as error:
            result["input_errors"].append(identifier + ": " + str(error))
            continue
        if not start <= event <= close:
            result["excluded_outcomes"].append({"id": identifier, "reason": "outside sprint window"})
            continue
        result["eligible_outcomes"].append(identifier)
        if source not in links[section]:
            result["missing_outcomes"].append({
                "id": identifier,
                "kind": kind,
                "required_section": section,
                "source_url": row["source_url"],
                "issue_keys": row.get("issue_keys", []),
                "projects": row.get("projects", []),
            })
    if result["input_errors"] or result["missing_sections"] or result["missing_outcomes"]:
        result["status"] = "fail"
    elif not result["collection_complete"] or result["unverified_candidates"]:
        result["status"] = "partial"
    else:
        result["status"] = "pass"
    return result
