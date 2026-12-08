"""Checkpoint and selection regression cases; all committed records are fictional."""

from copy import deepcopy
import unittest

from workflow_fixtures import WORKFLOW, drain_reviews, exclusion_receipts, native_receipts


def inventory(keys=None):
    keys = keys if keys is not None else ["ALPHA-1", "BETA-2", "GAMMA-3"]
    issues = [{"key": key, "project": key.rsplit("-", 1)[0], "id": None} for key in keys]
    return {
        "jira_site": "https://jira.example.com", "board_id": 17, "sprint_id": 1,
        "issues": issues, "receipts": exclusion_receipts(issues, page_size=1),
    }


def review(limited=False):
    return {
        "state": "Limited by unavailable evidence" if limited else "Reviewed to scope",
        "evidence_refs": ["https://example.com/evidence"], "remaining_reads": [],
        "source_gaps": ["required source unavailable"] if limited else [],
        "comments": {"read": 0, "total": 0, "ids": []},
    }


def outcome(kind="proposal_merge", identifier="proposal", issue="ALPHA-1"):
    return {
        "id": identifier, "issue": issue, "kind": kind, "verified": True,
        "event_at": "2031-01-07T12:00:00Z", "source_url": "https://example.com/" + identifier,
        "details": "Recorded event, not shipment.",
    }


def checkpoint():
    return {
        "schema": WORKFLOW.DIAGNOSTIC_SCHEMA,
        "fixture": {"site": "https://jira.example.com", "board_id": 17, "sprint_id": 1,
                    "sprint_name": "Example sprint", "start": "2031-01-01T00:00:00Z",
                    "actual_close": "2031-01-14T12:00:00Z"},
        "workflow": {"repo": "example/team", "commit": "a" * 40},
        "scope": {"batch_a": ["ALPHA-1"], "batch_b": ["BETA-2"]},
        "review": {"ALPHA-1": review(), "BETA-2": review(limited=True)},
        "outcomes": [outcome()],
    }


def prepare(inv=None, saved=None):
    return WORKFLOW.prepare_resume(
        inventory() if inv is None else inv, checkpoint() if saved is None else saved,
        selection_ref="current authorised fixture request", inventory_ref="attachment:inventory.json",
        checkpoint_ref="attachment:checkpoint.json", workflow_commit="b" * 40,
    )


def finish_accessible(state):
    for row in state["manifest"]["reviews"]:
        if row["state"] in ("Pending", "Not started"):
            row.update(state="Reviewed to scope", evidence_refs=["https://example.com/new-evidence"],
                       remaining_reads=[], source_gaps=[])


class CheckpointTests(unittest.TestCase):
    def test_import_preserves_completed_and_limited_and_queues_only_new_issues(self):
        result = prepare()
        self.assertEqual(result["status"], "mapped")
        self.assertEqual(result["mapping_receipt"]["counts"], {
            "Reviewed to scope": 1, "Limited by unavailable evidence": 1, "Pending": 0, "Not started": 1,
        })
        self.assertIsNone(result["manifest"]["inventory"][0]["id"])
        self.assertEqual(result["manifest"]["inventory_receipts"], inventory()["receipts"])
        self.assertEqual(result["manifest"]["inventory_pagination"], "key-exclusions")
        decision = WORKFLOW.plan_run(result["manifest"])
        self.assertEqual([r["key"] for r in decision["batch"]], ["GAMMA-3"])
        self.assertEqual(decision["selection"]["status"], "user_selected")
        self.assertFalse(decision["selection"]["latest_verified"])

    def test_recovery_marker_is_not_required_and_old_pin_has_provenance(self):
        result = prepare()
        self.assertFalse(result["mapping_receipt"]["recovery_marker_required"])
        self.assertEqual(result["provenance"][0]["source_workflow"]["commit"], "a" * 40)
        self.assertEqual(result["workflow"]["commit"], "b" * 40)

    def test_review_advisory_limits_are_retained_without_reopening_finished_scope(self):
        saved = checkpoint()
        saved["review"]["ALPHA-1"]["source_gaps"] = ["Report is attributed; independent logs not needed for this claim."]
        result = prepare(saved=saved)
        row = result["manifest"]["reviews"][0]
        self.assertEqual(row["state"], "Reviewed to scope")
        self.assertEqual(row["source_gaps"], [])
        self.assertEqual(len(row["advisory_limits"]), 1)
        self.assertEqual(result["source_checkpoint"], saved)

    def test_pending_work_is_not_promoted_to_reviewed(self):
        saved = checkpoint()
        saved["review"]["ALPHA-1"].update(state="Pending", remaining_reads=["read remaining comment"])
        result = prepare(saved=saved)
        self.assertEqual(result["mapping_receipt"]["counts"]["Pending"], 1)

    def test_incomplete_terminal_reviews_and_missing_limited_gaps_are_rejected(self):
        for key, field, value in (
            ("ALPHA-1", "remaining_reads", ["finish source"]),
            ("ALPHA-1", "evidence_refs", []),
            ("ALPHA-1", "comments", {"read": 0, "total": 1}),
            ("BETA-2", "source_gaps", []),
        ):
            with self.subTest(key=key, field=field):
                saved = checkpoint()
                saved["review"][key][field] = value
                self.assertEqual(prepare(saved=saved)["status"], "invalid")

    def test_identity_mismatch_is_rejected(self):
        for field, value in (("site", "https://other.example.com"), ("board_id", 18), ("sprint_id", 2)):
            with self.subTest(field=field):
                saved = checkpoint()
                saved["fixture"][field] = value
                self.assertEqual(prepare(saved=saved)["status"], "invalid")

    def test_invalid_window_and_scope_are_rejected(self):
        for field, value in (("start", "2031-01-01T00:00:00"), ("actual_close", "2030-01-01T00:00:00Z")):
            with self.subTest(field=field):
                saved = checkpoint()
                saved["fixture"][field] = value
                self.assertEqual(prepare(saved=saved)["status"], "invalid")
        saved = checkpoint()
        saved["scope"]["batch_b"].append("ALPHA-1")
        self.assertEqual(prepare(saved=saved)["status"], "invalid")

    def test_review_outside_inventory_is_not_silently_discarded(self):
        inv = inventory(["ALPHA-1", "GAMMA-3"])
        self.assertEqual(prepare(inv=inv)["status"], "invalid")

    def test_exclusion_receipts_must_keep_scope_reconcile_keys_and_prove_terminal(self):
        inv = inventory()
        for name, page, change in (
            ("missing exclusion", 2, {"jql": 'sprint = 1 AND key NOT IN ("BETA-2") ORDER BY key ASC'}),
            ("no terminal query", -1, None),
            ("failed terminal query", -1, {"success": False}),
            ("no terminal response or reference", -1, {"response_text": None}),
            ("already excluded key returned", 1, {"keys": ["ALPHA-1"]}),
            ("project filter", 0, {"jql": "sprint = 1 AND project = ALPHA ORDER BY key ASC"}),
        ):
            with self.subTest(name=name), self.assertRaises(ValueError):
                receipts = deepcopy(inv["receipts"])
                if change is None:
                    receipts.pop(page)
                else:
                    receipts[page].update(change)
                WORKFLOW.validate_inventory(dict(inv, receipts=receipts))

    def test_duplicate_or_missing_inventory_records_are_rejected(self):
        inv = inventory()
        issues = inv["issues"]
        for name, rows in (
            ("duplicate", [*issues, issues[0]]),
            ("missing", issues[:-1]),
            ("wrong project", [dict(issues[0], project="BETA"), *issues[1:]]),
        ):
            with self.subTest(name=name), self.assertRaises(ValueError):
                WORKFLOW.validate_inventory(dict(inv, issues=rows))

    def test_inventory_may_omit_ids_and_keeps_source_objects_isolated(self):
        inv = inventory()
        inv["issues"][0]["project"] = {"key": "ALPHA"}
        inv["issues"][0].pop("id")
        original = deepcopy(inv)
        site, board, sprint, issues = WORKFLOW.validate_inventory(inv)
        self.assertEqual((site, board, sprint), ("https://jira.example.com", 17, 1))
        self.assertEqual(issues[0], {"key": "ALPHA-1", "project": "ALPHA"})
        issues[0]["project"] = "changed"
        self.assertEqual(inv, original)

    def test_quoted_and_parenthesized_jql_is_supported(self):
        inv = inventory()
        for receipt in inv["receipts"]:
            receipt["jql"] = receipt["jql"].replace("sprint = 1", "(sprint = 1)").replace('"', "'")
        self.assertEqual(prepare(inv=inv)["status"], "mapped")

    def test_source_cannot_approve_credentials_in_site_url_or_source_url(self):
        inv = inventory()
        inv["jira_site"] = "https://token@jira.example.com"
        self.assertEqual(prepare(inv=inv)["status"], "invalid")
        saved = checkpoint()
        saved["outcomes"][0]["source_url"] = "https://token@example.com/source"
        self.assertEqual(prepare(saved=saved)["status"], "invalid")

    def test_aliases_keep_semantics_and_original_kind(self):
        saved = checkpoint()
        saved["outcomes"] = [outcome(k, k) for k in WORKFLOW.ALIASES]
        result = prepare(saved=saved)
        self.assertEqual(result["status"], "mapped")
        self.assertEqual({r["kind"] for r in result["ledger"]["outcomes"]},
                         set(WORKFLOW.ALIASES.values()))
        self.assertTrue(all("original_kind" in r for r in result["ledger"]["outcomes"]))

    def test_ambiguous_and_unknown_kinds_stay_queued_until_classified(self):
        saved = checkpoint()
        saved["outcomes"] = [outcome("validation_result"), outcome("future_type", "other")]
        result = prepare(saved=saved)
        self.assertEqual(len(result["manifest"]["classification_queue"]), 2)
        finish_accessible(result)
        decision = WORKFLOW.plan_run(result["manifest"])
        self.assertEqual(decision["next_action"], "classify_outcomes")
        self.assertFalse(decision["may_render_report"])

    def test_classification_records_reason_and_does_not_change_verification(self):
        saved = checkpoint()
        saved["outcomes"] = [outcome("validation_result")]
        state = prepare(saved=saved)
        resolved = WORKFLOW.apply_classifications(state, {
            "proposal": {"kind": "validation_success", "reason": "Saved source explicitly reports a successful run."},
        })
        self.assertEqual(resolved["manifest"]["classification_queue"], [])
        self.assertEqual(resolved["ledger"]["outcomes"][0]["original_kind"], "validation_result")
        self.assertTrue(resolved["ledger"]["outcomes"][0]["verified"])
        self.assertEqual(len(state["manifest"]["classification_queue"]), 1)

    def test_invalid_classification_cannot_drop_a_candidate(self):
        saved = checkpoint()
        saved["outcomes"] = [outcome("validation_result")]
        state = prepare(saved=saved)
        for assignment in ({"kind": "unknown", "reason": "text"}, {"kind": "validation_success", "reason": ""}):
            with self.subTest(assignment=assignment), self.assertRaises(ValueError):
                WORKFLOW.apply_classifications(state, {"proposal": assignment})
        with self.assertRaises(ValueError):
            WORKFLOW.apply_classifications(state, {"missing": {"kind": "lesson", "reason": "text"}})

    def test_outside_window_and_explicit_test_context_are_archived_not_lost(self):
        saved = checkpoint()
        earlier = outcome("review_approval", "earlier")
        earlier["event_at"] = "2030-12-01T00:00:00Z"
        saved["outcomes"] = [earlier, outcome("test_pr_closed_unmerged", "test-context")]
        result = prepare(saved=saved)
        self.assertEqual(len(result["archived_outcomes"]), 2)
        self.assertEqual(result["manifest"]["classification_queue"], [])
        self.assertEqual(result["ledger"]["outcomes"], [])
        self.assertEqual(len(result["source_checkpoint"]["outcomes"]), 2)

    def test_unverified_candidates_are_not_promoted(self):
        saved = checkpoint()
        saved["outcomes"] = [dict(outcome("validation_document_lead"), verified=False)]
        result = prepare(saved=saved)
        self.assertFalse(result["ledger"]["outcomes"][0]["verified"])

    def test_duplicate_outcomes_and_invalid_dates_are_rejected(self):
        for records in ([outcome()] * 2, [dict(outcome(), event_at="not-a-date")]):
            with self.subTest(records=records):
                self.assertEqual(prepare(saved=dict(checkpoint(), outcomes=records))["status"], "invalid")

    def test_stale_progress_is_removed_from_active_details_but_original_is_preserved(self):
        saved = checkpoint()
        saved["outcomes"][0]["details"] += " ALPHA-1 itself remains Not started."
        result = prepare(saved=saved)
        self.assertNotIn("Not started", result["ledger"]["outcomes"][0]["details"])
        self.assertEqual(result["ledger"]["outcomes"][0]["original_details"], saved["outcomes"][0]["details"])
        self.assertEqual(result["source_checkpoint"], saved)

    def test_export_and_resume_preserve_new_progress_and_clear_previous_run_stop(self):
        state = prepare()
        finish_accessible(state)
        state["manifest"]["stop"] = {"kind": "runtime_deadline", "reason": "test limit", "evidence_ref": "test:limit"}
        exported = WORKFLOW.export_checkpoint(state)
        result = prepare(saved=exported)
        self.assertEqual(result["status"], "mapped")
        self.assertEqual(result["mapping_receipt"]["counts"]["Not started"], 0)
        self.assertNotIn("stop", result["manifest"])
        self.assertEqual(result["provenance"][-1]["previous_stop"]["kind"], "runtime_deadline")
        self.assertEqual(result["source_checkpoint"], checkpoint())

    def test_canonical_resume_allows_legacy_window_but_requires_full_supplied_identity(self):
        exported = WORKFLOW.export_checkpoint(prepare())
        window = exported["ledger"]["sprint"]
        self.assertEqual(window, {
            "jira_site": "https://jira.example.com", "board_id": 17, "sprint_id": 1,
            "start": "2031-01-01T00:00:00Z", "actual_close": "2031-01-14T12:00:00Z",
        })
        identity = ("jira_site", "board_id", "sprint_id")
        for field in identity:
            with self.subTest(missing=field):
                incomplete = deepcopy(exported)
                incomplete["ledger"]["sprint"].pop(field)
                self.assertEqual(prepare(saved=incomplete)["status"], "invalid")
        for field in identity:
            window.pop(field)
        old_manifest = exported["manifest"]
        old_manifest.pop("inventory_receipts")
        old_manifest.pop("inventory_pagination")
        self.assertEqual(prepare(saved=exported)["status"], "mapped")

    def test_canonical_resume_rejects_window_state_and_identity_conflicts(self):
        exported = WORKFLOW.export_checkpoint(prepare())
        for owner, key, changes in (
            ("ledger", "sprint", {"actual_close": "2031-01-15T00:00:00Z",
                                 "jira_site": "https://other.example.com", "board_id": 18, "sprint_id": 2}),
            ("manifest", "user_selected_sprint", {"state": "active", "originBoardId": 18}),
        ):
            for field, value in changes.items():
                with self.subTest(owner=owner, field=field):
                    conflicting = deepcopy(exported)
                    conflicting[owner][key][field] = value
                    self.assertEqual(prepare(saved=conflicting)["status"], "invalid")

    def test_classification_audit_survives_canonical_resume(self):
        saved = checkpoint()
        saved["outcomes"] = [outcome("validation_result")]
        state = WORKFLOW.apply_classifications(prepare(saved=saved), {
            "proposal": {"kind": "validation_success", "reason": "Explicit source success."},
        })
        result = prepare(saved=WORKFLOW.export_checkpoint(state))
        self.assertEqual(result["classification_decisions"], state["classification_decisions"])

    def test_full_resume_loop_preserves_fourteen_reviews_and_finishes_only_remaining_work(self):
        keys = ["PROJECT%d-%d" % (n % 8, n + 1) for n in range(151)]
        inv, saved = inventory(keys), checkpoint()
        saved["scope"] = {"batch_a": keys[:7], "batch_b": keys[7:14]}
        saved["review"] = {key: review(limited=n >= 10) for n, key in enumerate(keys[:14])}
        saved["outcomes"] = []
        state = prepare(inv=inv, saved=saved)
        self.assertEqual(state["mapping_receipt"]["new_not_started"], 137)
        original = deepcopy(state["manifest"]["reviews"][:14])
        decision = drain_reviews(self, state["manifest"], keys[14:])
        self.assertEqual(state["manifest"]["reviews"][:14], original)
        state["ledger"]["collection_complete"] = decision["collection_complete"]
        report_text = "\n".join(WORKFLOW.SECTIONS)
        final = WORKFLOW.plan_run(state["manifest"], report_text, ledger=state["ledger"])
        self.assertTrue(final["may_render_report"])
        self.assertEqual(final["completion"], "complete_with_source_limits")

    def test_export_refreshes_active_counts_without_overwriting_import_receipt(self):
        state = prepare()
        finish_accessible(state)
        state["inventory_receipts"] = []
        exported = WORKFLOW.export_checkpoint(state)
        self.assertEqual(exported["review_totals"], {
            "Reviewed to scope": 2, "Limited by unavailable evidence": 1, "Pending": 0, "Not started": 0,
        })
        self.assertEqual(exported["mapping_receipt"]["counts"]["Not started"], 1)
        self.assertEqual(exported["inventory_receipts"], exported["manifest"]["inventory_receipts"])
        self.assertEqual(state["inventory_receipts"], [])

    def test_export_missing_review_rows_cannot_claim_complete_collection(self):
        state = prepare()
        state["manifest"]["reviews"] = []
        exported = WORKFLOW.export_checkpoint(state)
        self.assertFalse(exported["ledger"]["collection_complete"])
        restored = prepare(saved=exported)
        self.assertEqual(restored["mapping_receipt"]["counts"]["Not started"], 3)


class NativeInventoryTests(unittest.TestCase):
    def native(self):
        inv = inventory()
        inv["pagination"] = "native-cursor"
        inv["receipts"] = native_receipts(inv["issues"])
        return inv

    def test_native_final_nonempty_page_is_sufficient_terminal_proof(self):
        inv = self.native()
        result = prepare(inv=inv)
        self.assertEqual(result["status"], "mapped", result)
        self.assertEqual(result["mapping_receipt"]["new_not_started"], 1)
        self.assertEqual(result["manifest"]["inventory_pagination"], "native-cursor")
        self.assertEqual(result["manifest"]["inventory_receipts"], inv["receipts"])

    def test_native_cursors_must_continue_and_advance(self):
        for changes in (
            {"next_page_token_in": "wrong"},
            {"is_last": False, "next_page_token_out": "opaque-next"},
            {"is_last": None},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                inv = self.native()
                inv["receipts"][1].update(changes)
                WORKFLOW.validate_inventory(inv)

    def test_native_pagination_requires_one_terminal_page_and_the_base_query(self):
        inv = self.native()
        first, last = inv["receipts"]
        exclusion = 'sprint = 1 AND key NOT IN ("ALPHA-1", "BETA-2") ORDER BY key ASC'
        for name, change in (
            ("page after terminal", {"receipts": [first, last, last]}),
            ("unknown method", {"pagination": "unknown"}),
            ("exclusion applied", {"receipts": [first, dict(last, jql=exclusion)]}),
        ):
            with self.subTest(name=name), self.assertRaises(ValueError):
                WORKFLOW.validate_inventory(inv | change)


if __name__ == "__main__":
    unittest.main()
