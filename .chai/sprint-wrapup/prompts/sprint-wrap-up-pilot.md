# Manual sprint wrap-up preview

Rules version: pilot-v3.1.

Generate the five-section preview from verified dated evidence, with explicit limitations. This version accepts provisional sprint selection and excludes status-at-closure delivery totals.

## Load the reviewed files

Load these files from the same repository commit as this entrypoint:

1. `../config.json`
2. `../analysis-rules.md`
3. `../report-template.md`

Obtain the private runtime block separately from the authorised request or approved private task instructions: `jiraSite`, `boardId`, `sourceChannel`, `outputChannel`. The repository's null-valued example is not a working default. A developer's ignored local file is not delivered to the remote bot.

These inputs do not grant provider permissions. Use them for the current run without claiming persistence when no supported private store exists. Keep shared persona profiles and existing settings unchanged.

## Preview context

An existing authorised DM is valid while future channel onboarding is pending. The answering persona's footer does not establish a target channel's mapping.

Return an ordinary preview reply in the current private conversation. The configured output channel is later delivery intent only; do not require its ID, deployed mapping or posting permission to produce a DM preview.

This revision does not publish a report, create a new report thread, save private settings or configure scheduling. Do not execute those actions even when describing the proposed report format. Verify source access and the current recipient's authorised audience.

## Use supported reads

Use the current executor's configured authenticated Jira, repository, CI and discussion tools. Reuse valid result references; do not retype whole pages from memory. An unauthenticated URL failure says nothing about the authenticated integration's permissions.

Do not block on a missing dedicated sprint lookup, ordered board-column configuration or status-history operation. In this version those reads are optional. Missing optional operations become limitations, not requests for new privileges.

Do not retry an operation through an unauthenticated URL or assume a script can access network credentials. Do not invent hidden tool names or endpoints. Follow provider retry guidance for transient failures; stop repeating an unavailable read and describe the limitation.

## Select a usable closed candidate

1. Read the configured board's closed-sprint listing afresh. Follow available page controls or a documented complete native helper. Retain the result and completion evidence, or mark upstream completeness unknown.
2. Exclude known foreign-origin sprints. Prefer confirmed origin-board matches. Unknown ownership/ranking coverage keeps selection provisional.
3. Choose the most recent actual completion time among usable returned candidates, with numeric ID only breaking exact timestamp ties.
4. Establish the chosen ID, closed state, start and actual completion timestamps from structured authoritative metadata. The listing may already suffice; a matching Jira Sprint field may fill candidate details. A second direct sprint lookup is not mandatory.
5. Use the rules to label selection Verified or Provisional. Keep the selected ID fixed for this run. Do not call an uncertified candidate the guaranteed latest closed sprint.

Missing or conflicting required window metadata still requires a diagnostic. Do not use an active sprint, planned end time or a stale fixed ID as a substitute.

## Collect the supported evidence

1. Query accessible issues for the chosen sprint across projects, including unfinished work. Prefer native continuation tokens/offsets. If unavailable, follow the rules' exclusion-based paging using all saved seen IDs or keys and an unchanged base predicate. Do not use a `key > LAST_KEY`/`key < LAST_KEY` cutoff to claim cross-project completeness. Retain query/order/page evidence and deduplicate each batch; a failed, truncated or no-progress sequence remains Partial or Unknown.
2. A successful empty query is valid: show that no visible records were returned, without asserting the team did no work. A failed/unavailable issue query that produces no usable response is a missing minimum.
3. Inspect available issue context, comment pages and linked PR/CI records. Attempt relevant complete threads and additional pages where supported. Record which issues, comments, PR pages and runs were actually inspected and which remain unread. Keep a reviewed-issue ledger and per-project retrieved/reviewed counts. If continuing the review in batches, retain result references and explicit progress without assuming a cross-run durable store.
4. Use event/message timestamps within the sprint window. Current issue status or assignee is context only. A current PR head or green check badge is not proof of historical state.
5. Search the configured discussion source. Thread start/last-reply times are discovery filters only. A finding needs an individual message timestamp and citation. Missing or empty indexed results with unknown coverage must be disclosed.
6. Preserve raw evidence in authorised result/run storage. Do not commit private content or generated reports to the public repository.

## Process and write

Use the available Python analysis runtime for reproducible record deduplication and calculations when usable raw data is available. Pass original records/result references rather than model-reconstructed pages. Do not call a presumed `sprint_wrapup.py`; no helper file is required by this draft.

If a reliable exact record count cannot be calculated, omit it and state that it was not established. This does not remove supported individual findings. A retrieved-record count is not a sprint-wide or delivery total.

Apply the loaded classification and evidence rules. Keep a finding ledger and group related observations. Describe merges, tested runs, reported setbacks, lessons and actions at the supported level of certainty.

Do not calculate or include historical Done/Open/newly-completed/carryover totals, velocity, reopening totals, time lost or story-point completion percentages. Do not infer that a blocker was still open at closure without historical evidence.

Render the summary, all five exact retrospective headings and coverage notes. Keep empty states where evidence is absent. Do not return another capability inventory merely because optional reads are missing.

## Check the preview

Before replying, verify:

- Minimum private inputs, a usable closed candidate/window and a successful issue query are established.
- Selection is labelled Provisional wherever completeness, ownership or ranking metadata is not established.
- Counts are reproducible retrieved-record counts with valid paging completion evidence, not delivery totals. A changed count is reconciled against the prior query/paging method. Retrieved versus detailed-reviewed scope and project coverage are explicit.
- Every finding has supporting evidence and an eligible timestamp; current fields and thread-level dates are not used as historical proof.
- All five configured headings appear, missing-source limitations are visible and no template tokens remain.
- The result is clearly PREVIEW and stays in the current authorised private conversation, without mentions or report-publishing calls.
- The loaded repository commit/rules version and per-run private-input status are stated accurately.

If a minimum is genuinely missing, return only the concise diagnostic in the template. Otherwise return the supported preview now, including limitations.
