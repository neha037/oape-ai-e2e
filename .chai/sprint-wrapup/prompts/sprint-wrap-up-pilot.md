# Manual sprint wrap-up preview

Rules version: pilot-v3.8.2.

Finish accessible review and validate the exact draft before returning the five retrospective sections. Preserve material source limits. Reply in the current authorised private conversation.

## Load one pin

Load these relative to this entrypoint at the same exact repository commit:

1. `../config.json`
2. `../analysis-rules.md`
3. `../report-template.md`
4. `../scripts/run_control.py`
5. `../scripts/validate_report.py`
6. `../scripts/resume_checkpoint.py`

Execute the three trusted helper sources in an approved Python analysis namespace. These are pure helpers: source fetching, attachment access, persistence and publication are host operations. Report actual unavailable execution/read capabilities; never invent helper results.

Obtain Jira site, board, source-channel and future output-channel inputs privately. These inputs grant no access and do not establish stored settings. The current conversation is the preview destination. Omit the roundup and audit appendix unless requested.

## Hosted collection when requested

For Chai's integration-to-Python path, use the separate
[collection entrypoint](chai-collection-pilot.md), ../CHAI_COLLECTOR.md and
../scripts/chai_collect.py at this same pin. It supports user-selected mode.
Its original payloads and inventory/analysis-seed exports can supply this
analysis workflow through the existing checkpoint mapper. Source collection
does not mark issues Reviewed. A bounded collection/resume test must not
continue into retrospective generation unless explicitly requested.

## Choose the requested selection mode first

Default `sprintSelection=latest-closed`: follow `inspect_sprint_pages(board_id, pages)` using actual authenticated offset pages until terminal proof, ownership and actual-close ranking are verified. Preserve raw startAt/values and isLast/total or an evidenced empty offset page. Advance by returned rows. A flattened listing is a capability gap in this mode.

Explicit `sprintSelection=user-selected`: use the user's closed-sprint ID, name, supplied board, timezone-aware start and actual completion, and the current authorised input reference. Populate `manifest.sprint_selection="user-selected"`, `user_selected_sprint={id,name,state:"closed",originBoardId,startDate,completeDate}` and `selection_ref`. Call `inspect_selection(manifest)`. Its successful status is `user_selected` with `latest_verified=false`. Start issue collection/import directly; no closed-sprint listing or latest-ranking proof is required. Label the report “User-selected historical sprint”; never claim latest selection or independently verified ownership. Contradictory metadata needs reconciliation, not fabricated native pages.

Both modes fix the reporting window and require complete visible issue collection, completed accessible review and exact-draft validation. Missing selection-specific requirements cannot be repaired by silently changing modes.

## Import inventory and checkpoint attachments when supplied

Open and parse the actual files in this conversation. A missing attachment is a concrete missing input; earlier conversation references alone do not establish recovery.

Use `prepare_resume` from `resume_checkpoint.py` for a user-selected resume. It accepts the diagnostic checkpoint schema or its own canonical exports. The older source workflow pin is retained as provenance; use the currently loaded pin as `workflow_commit`.

Project the opened inventory losslessly in Python into this documented input shape, using its real field names and actual batch records:

```python
inventory = {
    "jira_site": actual_site, "board_id": actual_board, "sprint_id": actual_sprint,
    "issues": actual_issue_rows,  # each: key, project key (or project.key), optional/null id
    "receipts": actual_receipts,  # each: jql, actual returned keys, success,
                                 # source_ref and/or actual response_text
}
prepared = prepare_resume(
    inventory, opened_checkpoint,
    selection_ref=current_authorised_input_ref,
    inventory_ref=opened_inventory_ref,
    checkpoint_ref=opened_checkpoint_ref,
    workflow_commit=exact_loaded_commit,
)
```

Field names in the download may differ from this projection. Inspect them and extract the existing records/queries programmatically, including keys from retained issue URLs if needed. Do not manually reconstruct a whole inventory, invent a successful read, replace a missing empty reply with a guessed receipt, or use another account's record count as proof.

The mapper verifies site/board/sprint, all-seen key exclusions, final empty-query evidence, unique keys/projects and checkpoint scope. Null numeric issue IDs are supported. Missing inventory reviews become Not started. Keep source-limited reviews terminal until the source/access condition changes; an actual newly discovered required accessible read reopens only the affected issue.

Inspect `mapping_receipt` and reconcile counts before continuing. Imported Reviewed rows retain advisory caveats separately; Limited rows retain required source gaps. Raw imported evidence remains in `source_checkpoint`. No `recoveryOpen` field or invented marker is required.

Known diagnostic outcome aliases map without promoting a proposal to implementation or shipment. Outside-window and explicit test-only context records remain archived. Unknown or ambiguous in-window kinds remain in `classification_queue`. Resolve them using retained source evidence with `apply_classifications(prepared, {id: {"kind": canonical_kind, "reason": evidence_based_reason}})`; do not discard them or ask the user to classify routine evidence. Missing supporting evidence needs a precise source gap, not an invented classification.

The returned `manifest` and `ledger` are the active run state. Reuse imported assessments and evidence. Make targeted rereads only for missing/contradictory proof; record the reason. Do not rerun completed batches or requeue unchanged unavailable documents. Current issue states come from `manifest.reviews`, not old progress sentences in evidence notes.

## Drive collection and all remaining batches

For a new collection, use native issue pagination or cumulative all-seen ID/key exclusions through an actual terminal result. Include all visible sprint-associated projects/statuses. Never use key-range cutoffs.

Call `plan_run(manifest)`. Follow every returned action:
- `fetch_sprint_page`: fetch the requested page in latest-closed mode.
- `collect_inventory`: finish collection and retain its terminal receipt.
- `review_batch`: execute the returned batch, 15 by default, without confirmation between batches.
- `classify_outcomes`: resolve retained classifications from source evidence.
- `draft_report`: accessible scope is finished; draft all supported outcomes.
- `validate_report` / `repair_report` / `reconcile_*`: perform the requested correction.
- `ready` with `may_render_report=true`: return the completed scoped report.
- `checkpoint` / `capability_gap` / `invalid`: return the precise evidenced checkpoint/gap.

Work breadth first across projects: context/full supported comments/source links, primary event metadata, then claim-specific evidence. Reuse complete bulk comment bodies and cache shared PR/MR and dated CI records. Older comment URLs remain discovery leads; the primary event date determines eligibility. Do not expand into exhaustive unrelated CI histories or artifacts.

Update review states, remaining reads, source gaps and the full outcome ledger after every batch. The count of imported completed issues is not new work. Review every remaining accessible issue, including those producing no report finding.

For imported runs, checkpoint with `export_checkpoint(prepared)` after updating `prepared["manifest"]` and `prepared["ledger"]`. Save the returned JSON through supported private host attachment/storage and record the real reference; returning a Python object is not persistence. Preserve the entire current inventory, reviews, evidence, classification and archived records. Reopen the saved artifact when supported. Expiring downloads/manual uploads do not prove unattended recovery. Native latest-closed manifests retain their page proof through supported host checkpointing.

Continue while required accessible work remains. Only an observed host/provider limit justifies a stop; record its kind, reason and evidence_ref. A saved old stop is history, not a reason to stop the resumed invocation again. Do not invent a runtime limit. Multi-invocation automatic continuation requires host support.

Attempt the configured discussion scan once, retaining message-level dated citations or its coverage limitation. It does not restart completed issue work.

## Validate and render

Use the controller's collection_complete result. Required unavailable sources keep it false after accessible work finishes. Build the ledger before selecting findings. Use the selected sprint's start and actual completion timestamps for the ledger window. Run `validate_report(ledger, report_text)` on the exact draft and pass its result to `plan_run(manifest, report_text, coverage)`. Revalidate after editing the draft or correcting the ledger window.

No Pending/Not started work or unresolved classification may be concealed by a finished-looking report. A ready result can be complete_with_source_limits; keep those limits visible. The validator checks supplied-record placement, not undiscovered work or semantic truth.

Keep the accepted five exact headings with project/topic groups and direct clickable citations. Positive proposal, design, implementation, release and validation milestones belong in What went well with correct qualifications; there is no hard finding-count cap. Distinguish reported results, shipment, recorded follow-ups and suggestions. No invented owners, deadlines or historical delivery totals.

## Boundary

No publication outside this conversation, new report thread, scheduling, saved private settings or source-system changes. A selected-sprint full review is a valid scoped run with the user-selected label; it does not claim latest selection. Explicit unfinished/debug and format-only requests remain accurately labelled continuations and cannot masquerade as completed full review.
