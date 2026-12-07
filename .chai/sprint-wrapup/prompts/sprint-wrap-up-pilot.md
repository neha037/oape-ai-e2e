# Manual sprint wrap-up preview

Rules version: pilot-v3.6.

Complete the accessible review before returning the five-section wrap-up. The run controller gates selection, remaining batches and the exact validated report. A real execution limit returns a collection checkpoint; missing pagination capability returns an integration gap before full analysis.

## Load one pinned revision

Load these from the same repository commit as this entrypoint:

1. `../config.json`
2. `../analysis-rules.md`
3. `../report-template.md`
4. `../scripts/run_control.py`
5. `../scripts/validate_report.py`

Use the existing approved Python analysis runtime to evaluate the trusted controller and validator source in a namespace and call their pure functions. Neither helper fetches data, accesses files, publishes, extends the host budget or provisions tools. The executor must call its exposed authenticated source tools for each requested action. If helper execution is not available, report that integration gap; do not invent an execution result.

Obtain `jiraSite`, `boardId`, `sourceChannel` and `outputChannel` privately for this run. These workflow inputs do not grant permissions or establish saved settings. Reply in the current authorised private conversation. Omit the project roundup and audit appendix by default; an explicitly requested compact test receipt is allowed.

## Preflight sprint pagination before issue review

Start with `inspect_sprint_pages(board_id, [])`. Follow its next_request through the exposed authenticated closed-sprint listing operation. Save the actual raw response metadata and values, then call the function again.

The required operation supports state=closed, startAt and maxResults and returns the real page values plus paging receipts. A requested limit is not an effective page size. If 100 is requested but 50 rows return at offset zero with isLast=false, the next offset is 50. Follow the controller until a terminal receipt is verified; exclude foreign-origin candidates and rank actual completion times.

A flattened listing without usable offset/terminal proof is a capability gap. Use only supported discovery to locate an authenticated paginated operation. If it is unavailable, return the exact required contract and observed missing fields/controls. Do not begin the expensive issue review, repeat an unauthenticated URL, request broader grants without evidence, or conceal the gap behind another provisional full report.

Full-run selection must be verified. Missing candidate identity, origin, start or actual completion is a metadata gap needing an exposed authenticated read/adapter; do not invent values. Keep the selected sprint/window fixed in this run.

## Collect efficiently and drive the queue

1. Collect the full accessible cross-project issue inventory with valid native paging or the rules' validated all-seen exclusions. Retain the terminal-query receipt and selected sprint ID. Do not restrict the query to the board's display project or use key-range cutoffs.
2. Prefer a supported bulk read of issue context, descriptions, project fields, comments and links. If a returned comment field contains every reported unique comment ID and its full body, reuse it; do not refetch that thread issue by issue. A zero total with no comment array is valid. Page only missing/truncated comment bodies. If bulk fields are not exposed, use the supported detail reads and record that execution cost.
3. Retain raw result references. Build the issue review manifest from the real inventory. Missing review rows are Not started, not omitted from totals. Run `plan_run(manifest)` to choose the next work.
4. Execute each returned batch (15 by default) without asking for confirmation between batches. Work breadth first: context/comments/source links across projects, then primary PR/MR event metadata, then necessary claim-specific CI/review/doc checks. Pending rows name next_phase as context, events or claims and list their remaining accessible reads.
5. Cache shared source metadata by canonical source identity and cache CI by its specific run/revision. Keep original citations and exact timestamps. Do not repeatedly fetch one shared PR for several issues, inspect optional histories before required core work, or expand into all CI attempts/artifacts.
6. Follow external/development links and comment URLs regardless of comment date as discovery leads. Verify each primary event's own date. Inspect proposal/design milestones as well as implementation/release outcomes; missing links use supported bounded discovery or a recorded source gap.
7. Update evidence_refs, remaining_reads and source_gaps from actual results. Reviewed to scope requires evidence and no remaining required reads/gaps. Limited requires evidence, an actual unavailable required source and no remaining accessible reads. Inaccessible optional artifacts do not create required work.
8. After every batch, checkpoint the updated manifest, source cache/outcome inventory and raw result references using supported private run/conversation storage. Record the real checkpoint reference if available; do not claim durable cross-run persistence. Call `plan_run` again. A review_batch decision means continue, even if a readable report could already be written.
9. Attempt the configured discussion scan once through supported reads, preserving dated message citations or its coverage/source limitation. It does not justify repeatedly restarting issue work.
10. If an actual host/provider limit prevents more work, supply stop={kind, reason, evidence_ref} from the observed result. plan_run returns a checkpoint and resume_action, never a completed report with pending accessible work. Explain the actual limit and remaining queue. If checkpoint storage is unavailable, disclose it and preserve a compact recoverable record in this private conversation.

Minimum inputs permit collection to begin; they never authorise early finalisation. Do not stop because a batch, project, selected set of findings or self-imposed time target is finished.

## Draft and enforce the completion gate

When plan_run returns draft_report, build the complete source-backed outcome ledger and draft the readable five-section report. Keep every substantive verified eligible outcome in its required section, grouped by project. Positive proposal/implementation/release milestones belong in What went well, with no hard finding-count ceiling.

Set the outcome ledger's collection_complete from the controller's actual result. Required source gaps keep it false even though accessible work may be finished. Run `validate_report(ledger, report_text)`, then pass the actual result and exact report_text to `plan_run(manifest, report_text, coverage)`.

Follow the returned action:
- review_batch / collect_inventory / fetch_sprint_page: continue the required work.
- repair_report / validate_report / reconcile_*: correct the stated issue and rerun the checks.
- checkpoint / capability_gap / invalid: return the concise checkpoint/integration diagnostic, with no completed wrap-up.
- ready with may_render_report=true: return the five-section report and short material-coverage note.

Validation is fingerprinted to the exact draft; rerun it after any edit. Unavailable required sources may produce complete_with_source_limits after all accessible work is finished. That is different from unfinished review: name the source limits, and keep the actual coverage status Partial where warranted.

Apply the evidence, classification and six acceptance checks. Do not infer historical state from current fields or shipment from a merge. Do not invent facts, lessons, owners, deadlines or delivery totals.

## Boundary and explicit debug requests

Keep everything in the current authorised private context. Do not publish a channel report, create a new report thread, schedule, save private settings or modify source systems.

A user may explicitly request an unfinished diagnostic preview or a format-only continuation. Label it accurately and preserve its original window/evidence age; it is not a completed fresh run and cannot pass the completion test. The normal fresh-run request uses the gate above and does not depend on earlier chats.
