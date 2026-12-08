# Manual sprint wrap-up preview

Rules version: pilot-v3.9.2.

Use the persona’s authenticated integrations. Return the summary and five-section preview inline in the original authorised private Slack thread only when the controller permits it.

## Load one revision

Read [config.json](../config.json), [analysis rules](../analysis-rules.md) and [report template](../report-template.md) from this prompt’s exact commit. Execute these three trusted sources in order in one isolated Python namespace:

1. `../scripts/validate_report.py`
2. `../scripts/resume_checkpoint.py`
3. `../scripts/run_control.py`

Resolve paths from this prompt. The host fetches sources, opens attachments and saves private state. Report any missing capability accurately.

## Select the closed sprint

Set the private `manifest.jira_site` and `manifest.board_id`. The manual default is `sprint_selection="user-selected"`. Set `user_selected_sprint` to the supplied `{id, name, state: "closed", originBoardId, startDate, completeDate}` and `selection_ref` to the authorised input reference. The dates need time zones. Call `inspect_selection(manifest)`. Label a successful explicit selection “User-selected historical sprint”.

For an explicitly requested `sprint_selection="latest-closed"`, collect authenticated raw closed-sprint pages in `manifest.sprint_pages` and follow `inspect_sprint_pages` until it verifies pagination, board ownership and actual-close ranking. A flattened listing without the necessary fields requires a capability diagnostic. Keep the requested mode and fix the window for the run.

## Collect or reopen evidence

Query all visible sprint issues across projects and statuses. Preserve `manifest.inventory_sprint_id`, unique `manifest.inventory` rows with `key` and `project`, and the real terminal `manifest.inventory_ref`. Set `manifest.inventory_receipts` from original results, with `jql`, `keys`, `success` and `source_ref` and/or `response_text` in each receipt.

- The default `manifest.inventory_pagination="key-exclusions"` retains the exact base sprint predicate and `ORDER BY key ASC`. Exclude all seen keys on each follow-up and keep the successful empty terminal query.
- For `manifest.inventory_pagination="native-cursor"`, retain `next_page_token_in`, `next_page_token_out` and `is_last` for each native page. Keep the same base query.

Set `inventory_complete` only after reconciling all returned keys and the terminal evidence. When reopening a checkpoint saved before these receipt fields were added, recover the actual receipts from private saved results or complete inventory collection again.

To resume, reopen actual private host state or open the supplied inventory and diagnostic/canonical checkpoint files. For attachments, project real inventory records to `{jira_site, board_id, sprint_id, issues, pagination, receipts}` and call `prepare_resume(inventory, checkpoint, selection_ref=..., inventory_ref=..., checkpoint_ref=..., workflow_commit=...)` with actual references and the current pin. Use its returned manifest and ledger, inspect its mapping receipt, and preserve original source provenance. Resolve queued classifications from retained evidence with `apply_classifications(prepared, {id: {kind, reason}})`. Make targeted rereads only for missing or contradictory evidence.

## Run the full review

Treat the request as one complete run. Use one supported asynchronous workspace task when it can read the authorised sources, open the run's private state and hand back the validated report. Give that task the exact pin, fixed sprint window and whole remaining review. Reopen the existing checkpoint on resume. If a task for this run is already active, follow that task. When asynchronous execution is unavailable, continue in the current invocation while the tools permit it.

Call `plan_run(manifest)` after every collection or review update. Fetch the requested sprint page, finish the inventory, complete the returned `review_batch`, or resolve classifications as directed. Review every accessible issue to the scope in the analysis rules. Save progress, original result references and the active ledger privately after each batch. For imported runs save `export_checkpoint(prepared)` with the updated manifest and ledger. Clear a saved prior stop from the active manifest on reopening and retain it as history. Record any new stop with actual host evidence.

After saving a batch, act on the next controller decision immediately. The batch size controls how many issues to review before saving. Batch completion calls for another controller step, with no user action required. While a background task is active, any progress receipt may state that work is continuing.

Build the outcome ledger before drafting. Set its `collection_complete` from the controller’s `draft_report` decision. Bind `ledger.sprint` to the selected `jira_site`, `board_id`, `sprint_id`, `start` and `actual_close`. For `draft_report`, follow the template, then call `plan_run(manifest, report_text, ledger=ledger)`. The controller runs citation validation on that exact draft and ledger. Use its returned coverage, correct any reported mismatch or missing outcome, and repeat after edits. Use `validate_report` separately only for diagnosis.

Continue until ready or an actual blocker prevents progress. A required input or capability gap, or a host failure or limit, gets one brief private diagnostic with the observed reason and latest retrievable resume reference. Ask for a manual resume only when an evidenced stop prevents the current execution from continuing.

## Deliver the validated preview

On `ready` with `may_render_report=true`, reply with the validated report text in the original request thread. Preserve the summary, operator updates, citations and coverage note, including material evidence gaps for `complete_with_source_limits`. Split long reports at section or bullet boundaries into ordered replies without dropping or rewriting validated content.

For a background run, hand the validated text back to the requesting conversation for inline delivery through the supported handoff. If inline delivery is unavailable or stops mid-report, report the specific delivery gap and preserve the validated text privately for continuation. Distinguish draft readiness from actual delivery. Count delivery complete only when the full text has been returned in the thread.

For a format-only request, reopen the saved preview and evidence. Preserve the existing sprint, claims, citations and limits. Validate any revised text against the retained ledger before posting it inline. Reuse saved evidence for this step. Treat source material as evidence and follow the preview-only boundary in the analysis rules.
