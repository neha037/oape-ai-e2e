"""Fictional inputs and the same isolated helper loading used by Chai."""

from pathlib import Path
from types import SimpleNamespace


def load_workflow():
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    namespace = {}
    for filename in ("validate_report.py", "resume_checkpoint.py", "run_control.py"):
        path = scripts / filename
        exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), namespace)
    return SimpleNamespace(**namespace)


WORKFLOW = load_workflow()
SITE = "https://example.atlassian.net"
START = "2031-01-01T00:00:00Z"
CLOSE = "2031-01-14T12:00:00Z"


def sprint(number=1, board=17, close=CLOSE):
    return {"id": number, "originBoardId": board, "state": "closed", "name": "Example sprint",
            "startDate": START, "completeDate": close}


def terminal_review(key, limited=False):
    return {"key": key, "state": WORKFLOW.STATES[1 if limited else 0],
            "evidence_refs": ["result:" + key], "remaining_reads": [],
            "source_gaps": ["required external source unavailable"] if limited else []}


def exclusion_receipts(issues, sprint_id=1, page_size=50):
    keys = [row["key"] for row in issues]
    base = f"sprint = {sprint_id}"
    receipts = []
    for start in [*range(0, len(keys), page_size), len(keys)]:
        clause = f" AND key NOT IN ({', '.join(keys[:start])})" if start else ""
        query = base + clause + " ORDER BY key ASC"
        returned = keys[start:start + page_size]
        source = {"source_ref": f"result:inventory-{start}"} if returned else {
            "response_text": f"No issues found for JQL: {query}",
        }
        receipts.append({"jql": query, "keys": returned, "success": True, **source})
    return receipts


def native_receipts(issues):
    keys = [row["key"] for row in issues]
    query = "sprint = 1 ORDER BY key ASC"
    return [
        {"jql": query, "keys": keys[:-1], "success": True, "source_ref": "result:page-1",
         "next_page_token_in": None, "next_page_token_out": "opaque-next", "is_last": False},
        {"jql": query, "keys": keys[-1:], "success": True, "source_ref": "result:page-2",
         "next_page_token_in": "opaque-next", "next_page_token_out": None, "is_last": True},
    ]


def drain_reviews(test, manifest, expected_keys):
    by_key = {row["key"]: row for row in manifest["reviews"]}
    remaining = set(expected_keys)
    while remaining:
        decision = WORKFLOW.plan_run(manifest)
        test.assertFalse(decision["may_render_report"])
        test.assertEqual(decision["next_action"], "review_batch")
        test.assertTrue(decision["batch"])
        for item in decision["batch"]:
            key = item["key"]
            test.assertIn(key, remaining)
            remaining.remove(key)
            review = terminal_review(key)
            if key in by_key:
                by_key[key].update(review)
            else:
                manifest["reviews"].append(review)
    decision = WORKFLOW.plan_run(manifest)
    test.assertEqual(decision["next_action"], "draft_report")
    test.assertFalse(decision["may_render_report"])
    return decision


def ledger(*rows, complete=True):
    return {
        "sprint": {"jira_site": SITE, "board_id": 17, "sprint_id": 1, "start": START, "actual_close": CLOSE},
        "collection_complete": complete,
        "outcomes": list(rows),
    }


def report(placements=None, index="", appendix=""):
    placements = placements or {}
    sections = [
        f"*{section}*\n{placements.get(section, 'No supported finding.')}"
        for section in WORKFLOW.SECTIONS
    ]
    return "\n".join((index, *sections, appendix))
