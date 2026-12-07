"""Regression cases for retrospective coverage, using fictional records."""

from copy import deepcopy
import importlib.util
from pathlib import Path
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "scripts" / "validate_report.py"
SPEC = importlib.util.spec_from_file_location("coverage_validator", SOURCE)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def outcome(identifier="proposal-a", kind="proposal_merge", event="2031-01-06T12:00:00Z"):
    return {
        "id": identifier,
        "kind": kind,
        "verified": True,
        "event_at": event,
        "source_url": "https://example.com/proposals/" + identifier,
        "issue_keys": ["ALPHA-11"],
        "projects": ["ALPHA"],
    }


def ledger(*rows, complete=True):
    return {
        "sprint": {"start": "2031-01-01T00:00:00Z", "actual_close": "2031-01-14T12:00:00Z"},
        "collection_complete": complete,
        "outcomes": list(rows),
    }


def report(placements=None, index="", appendix=""):
    placements = placements or {}
    return index + "\n" + "\n".join(
        "*%s*\n%s\n" % (section, placements.get(section, "No supported finding."))
        for section in MODULE.SECTIONS
    ) + appendix


class CoverageTests(unittest.TestCase):
    def test_two_proposal_merges_must_both_be_in_what_went_well(self):
        first, second = outcome(), outcome("proposal-b")
        text = report({MODULE.SECTIONS[0]: first["source_url"]})
        result = MODULE.validate_report(ledger(first, second), text)
        self.assertEqual(result["status"], "fail")
        self.assertEqual([r["id"] for r in result["missing_outcomes"]], ["proposal-b"])

    def test_roundup_only_does_not_count(self):
        row = outcome()
        text = report(index="*Project roundup*\n" + row["source_url"])
        self.assertEqual(MODULE.validate_report(ledger(row), text)["status"], "fail")

    def test_lesson_only_does_not_cover_a_proposal_merge(self):
        row = outcome()
        text = report({MODULE.SECTIONS[3]: row["source_url"]})
        result = MODULE.validate_report(ledger(row), text)
        self.assertEqual(result["missing_outcomes"][0]["required_section"], "What went well")

    def test_appendix_only_does_not_count(self):
        row = outcome()
        text = report(appendix="\n*Private coverage appendix*\n" + row["source_url"])
        self.assertEqual(MODULE.validate_report(ledger(row), text)["status"], "fail")

    def test_repeated_headings_in_appendix_cannot_supply_missing_coverage(self):
        row = outcome()
        appendix = chr(10) + "*Private coverage appendix*" + chr(10) + report({MODULE.SECTIONS[0]: row["source_url"]})
        self.assertEqual(MODULE.validate_report(ledger(row), report(appendix=appendix))["status"], "fail")

    def test_emoji_appendix_heading_cannot_reopen_section_coverage(self):
        row = outcome()
        appendix = chr(10) + "📋 *Private coverage appendix*" + chr(10) + report({MODULE.SECTIONS[0]: row["source_url"]})
        self.assertEqual(MODULE.validate_report(ledger(row), report(appendix=appendix))["status"], "fail")

    def test_more_than_three_outcomes_across_projects_are_all_checked(self):
        rows = [outcome("proposal-" + str(n)) for n in range(5)]
        for n, row in enumerate(rows):
            row["projects"] = ["PROJECT" + str(n)]
        text = report({MODULE.SECTIONS[0]: "\n".join(r["source_url"] for r in rows)})
        result = MODULE.validate_report(ledger(*rows), text)
        self.assertEqual(result["status"], "pass")
        self.assertEqual(len(result["eligible_outcomes"]), 5)

    def test_incomplete_review_is_partial_even_when_known_outcomes_are_present(self):
        row = outcome()
        result = MODULE.validate_report(
            ledger(row, complete=False), report({MODULE.SECTIONS[0]: row["source_url"]})
        )
        self.assertEqual(result["status"], "partial")

    def test_unverified_candidates_keep_result_partial(self):
        row = {"id": "unknown", "kind": "proposal_merge", "verified": False}
        result = MODULE.validate_report(ledger(row), report())
        self.assertEqual(result["status"], "partial")

    def test_window_is_inclusive_and_timezone_aware(self):
        rows = [
            outcome("start", event="2031-01-01T00:00:00Z"),
            outcome("close", event="2031-01-14T13:00:00+01:00"),
            outcome("later", event="2031-01-14T12:00:01Z"),
        ]
        text = report({MODULE.SECTIONS[0]: "\n".join(r["source_url"] for r in rows[:2])})
        result = MODULE.validate_report(ledger(*rows), text)
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["excluded_outcomes"], [{"id": "later", "reason": "outside sprint window"}])

    def test_slack_and_markdown_links_with_emoji_headings(self):
        first, second = outcome(), outcome("proposal-b")
        links = "<%s|Proposal A>\n[Proposal B](%s)" % (first["source_url"], second["source_url"])
        text = report({MODULE.SECTIONS[0]: links}).replace(
            "*What went well*", "✅ *What went well*"
        )
        self.assertEqual(MODULE.validate_report(ledger(first, second), text)["status"], "pass")

    def test_shared_event_can_cover_multiple_issue_associations(self):
        first, second = outcome(), outcome("same-event")
        second["source_url"] = first["source_url"]
        second["projects"] = ["BETA"]
        result = MODULE.validate_report(
            ledger(first, second), report({MODULE.SECTIONS[0]: first["source_url"]})
        )
        self.assertEqual(result["status"], "pass")

    def test_setbacks_and_actions_are_checked_in_their_own_sections(self):
        setback, action = outcome("setback", "setback"), outcome("follow-up", "recorded_action")
        wrong = report({MODULE.SECTIONS[0]: setback["source_url"] + " " + action["source_url"]})
        self.assertEqual(len(MODULE.validate_report(ledger(setback, action), wrong)["missing_outcomes"]), 2)
        correct = report({MODULE.SECTIONS[1]: setback["source_url"], MODULE.SECTIONS[4]: action["source_url"]})
        self.assertEqual(MODULE.validate_report(ledger(setback, action), correct)["status"], "pass")

    def test_caller_cannot_override_proposal_section(self):
        row = outcome()
        row["required_section"] = MODULE.SECTIONS[3]
        self.assertEqual(MODULE.validate_report(ledger(row), report())["status"], "fail")

    def test_bad_input_and_naive_window_do_not_pass(self):
        cases = [None, {}, ledger(outcome())]
        cases[-1]["sprint"]["start"] = "2031-01-01T00:00:00"
        for data in cases:
            self.assertEqual(MODULE.validate_report(data, report())["status"], "fail")

    def test_unknown_types_duplicate_ids_and_invalid_urls_fail(self):
        for change in [
            {"kind": "unknown"},
            {"source_url": "javascript:alert(1)"},
            {"verified": "true"},
        ]:
            row = outcome()
            row.update(change)
            self.assertEqual(MODULE.validate_report(ledger(row), report())["status"], "fail")
        row = outcome()
        self.assertEqual(MODULE.validate_report(ledger(row, deepcopy(row)), report())["status"], "fail")

    def test_missing_retrospective_headings_fail(self):
        self.assertEqual(MODULE.validate_report(ledger(), "Some text")["status"], "fail")


if __name__ == "__main__":
    unittest.main()
