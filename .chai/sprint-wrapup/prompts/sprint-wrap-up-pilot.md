# Manual sprint wrap-up preview

Rules version: pilot-v3.5.

Generate a readable project roundup and five-section retrospective preview from verified dated evidence with a short coverage note. Include the detailed private coverage appendix only when explicitly requested. Use the bounded review scope and finite stopping rules; retain provisional sprint selection and exclude status-at-closure delivery totals.

## Load the pinned files

Load these files from the same repository commit as this entrypoint:

1. `../config.json`
2. `../analysis-rules.md`
3. `../report-template.md`
4. `../scripts/validate_report.py`

Obtain `jiraSite`, `boardId`, `sourceChannel` and `outputChannel` privately from the authorised request or approved private task instructions. The null example is not a working default; an ignored local file is not available to the bot. These workflow inputs do not grant source permissions or establish persistent configuration.

## Preview context and supported reads

An existing authorised DM is valid while channel onboarding is pending. The footer identifies the answering persona, not a target channel mapping. Return the preview, and any requested appendix, in the same private conversation or private artifact. The future output channel is later delivery intent.

Keep shared settings unchanged. Do not publish a channel report, create a new report thread, save private settings, schedule work or modify source systems.

Use the configured authenticated Jira, repository, CI and discussion tools and retain valid result references. Do not invent internal tool names, endpoints, scripts or network credentials. An unauthenticated URL failure is not an authenticated permission result. Follow normal provider retry guidance; do not repeatedly retry an unavailable read.

Dedicated sprint lookup, board-column configuration and changelogs are optional here. Their absence is a limitation, not a reason to withhold a supported preview.

## Formatting an existing preview

If the user explicitly asks for a format-only update, keep the existing selected sprint/window, evidence age, ledger and qualifications. Reuse only verifiable retained source records and recover real clickable source links. Make targeted source reads if necessary; do not repeat full collection or select a new sprint just to restyle the report.

Skip the new-selection and full-collection steps for a format-only request. It uses the original verifiable context, not a fresh runtime setup. If that context cannot be recovered, return a short diagnostic. State that the report was reformatted from existing evidence. Keep the original selection/collection times separate from the current formatting time in the audit record. Missing references require narrower/omitted claims and disclosure, not invented links or fresh-analysis claims. Follow the full format-only rules in analysis-rules.md, then apply the rendering/check steps below.

## Select and fix the reporting window

For a new analysis invocation, read the board's closed-sprint listing afresh and follow supported continuation controls. Exclude known foreign-origin sprints, prefer confirmed ownership and rank usable candidates by actual completion time. Retain the candidate ID, closed state, start, actual completion, metadata sources and selection time.

Listing metadata or a matching structured Jira Sprint field may supply candidate details. A separate lookup is not mandatory. Use Verified only with the rules' coverage, ownership and ranking proof; otherwise say Provisional and identify the missing guarantee.

Missing/conflicting required window metadata needs a diagnostic. Do not substitute an active sprint, planned end or stale fixed ID. Keep the selected sprint/window fixed within this run. Reuse earlier evidence only for that same window; an explicit continuation keeps its original selection.

## Collect and assess in bounded batches for analysis runs

1. Query the selected sprint across projects, including unfinished work. Use native paging or validated all-seen ID/key exclusions with the unchanged base predicate. Never use a key-range cutoff as proof of cross-project completeness. Retain page receipts, deduplicate and reconcile prior counts. A successful empty query is valid; an unavailable issue query with no usable response is a missing minimum.
2. Recover prior raw records, evidence references and ledger entries when verifiable. Reassess them under pilot-v3.5. Do not automatically turn old detailed/partial labels into new completion states or use an earlier report as independent evidence.
3. Use reviewBatchSize (15) from config.json. Prioritise projects without assessment, then remaining accessible work. Continue between batches without asking for approval.
4. Discover outcomes from issue/remote/development/comment links regardless of comment date. Screen enhancement/design proposals as milestones. When a likely milestone lacks links, use supported exact-key repository search within established source repositories or one relevant parent lookup; record unavailable discovery explicitly. Verify primary event times, relationships and proposal/implementation/release distinctions. Do not assume these discovery operations are exposed.
5. Apply the rules' bounded scope: inspect issue context and supported comment pages, screen direct PR/MR metadata, and check the dated linked events/runs needed for candidate findings. Do not require unrelated timelines, all CI attempts or artifacts. Do not silently skip an accessible required page.
6. Give each retrieved issue one state: Reviewed to scope, Limited by unavailable evidence, Pending, or Not started. Record actual reads, source gaps and next required work. Limited means the other accessible required work is finished; do not endlessly requeue inaccessible sources.
7. Validate each finding independently of its issue's progress. Retain exact eligible timestamps, direct links for every grouped event, source qualifications and new/reused provenance. An issue can finish without yielding a finding. Missing claim evidence requires omission or narrower wording.
8. Search the discussion source with supported filters. A thread timestamp is discovery only; a finding needs its message time and citation. Unknown indexing/freshness or unavailable live reads remain explicit source gaps.
9. Stop when all retrieved issues are Reviewed or Limited, or a real execution/tool limit prevents more work. If stopping early, name that limit and preserve remaining accessible work privately. Do not continually expand review to optional history.

## Process, classify and render

Use the available Python analysis runtime for lossless deduplication, timestamp checks and ledger/count reconciliation when raw records are available. Do not reconstruct authoritative pages from memory or assume the sandbox has network access. Omit exact counts that cannot be reproduced.

Reconcile the four exclusive states per project and globally against the retrieved records. Re-evaluate carried-forward findings under the new rules. Build the private outcome inventory and account for every retrieved project before writing the report. Every verified substantive eligible outcome needs its correct retrospective-section bullet and direct source citation. Positive milestones must appear under What went well; the roundup, Lessons or Actions alone do not cover them. Use no hard finding/action limits. Group by project/topic and keep each bullet concise rather than dropping outcomes.

A lesson needs a documented discovery, decision or conclusion. A passing lab exercise or linked guide alone is an outcome, not a lesson. Preserve event order in action/setback narratives. Distinguish a reported cause from an independently verified cause and a recorded action from a suggestion.

Use the Slack-friendly template: a readable date range, short summary, a short Project roundup index accounting for each retrieved Jira project, all five exact retrospective headings with project/topic groups, bold topic-led bullets and compact direct clickable citations. Remove bracketed IDs/fact labels from the main report while preserving plain-language attribution and uncertainty. Show dates/times only when useful to understand the finding. Separate recorded follow-ups from suggestions; do not invent owners or dates. Include the short About this preview note and keep material gaps beside affected claims. Keep exact times, review states, provenance, counts and acceptance checks in the audit record; show the detailed appendix only when requested.

Do not infer historical status from current fields, historical CI state from current badges, or shipment from a merge. Omit Done/Open/newly-completed/carryover/velocity/story-point delivery totals. Use the template's empty states wherever evidence is absent.

## Verify and return

Run validate_report(ledger, report_text) from the pinned coverage validator in the available Python analysis runtime. Feed all scoped primary-source outcome records before narrative selection, the exact selected window and actual collection completeness. Preserve the function result in the private audit record. Correct missing known outcomes/citations and run it again after report edits.

A citation only in the project roundup or appendix cannot cover a missing retrospective finding. If the runtime/check cannot run, disclose that limitation and do not claim coverage Pass. Partial collection and undiscovered outcomes remain a separate limitation even when every supplied outcome is placed.

Apply the six acceptance checks, including the executable section-placement result in the analysis rules. Correct unsupported claims and missing citations before replying. Report Partial coverage honestly; do not claim all-sprint completeness from a partial inventory or complete review while accessible required work remains.

Return the readable PREVIEW with its short coverage note when the minimum is established. Render the detailed private appendix only when explicitly requested. Missing optional reads should not produce another capability inventory. A genuinely missing minimum uses only the template's concise diagnostic. Keep the loaded commit/version and actual private-input/storage status in the audit record or requested appendix; do not clutter the main report or claim storage that does not exist.
