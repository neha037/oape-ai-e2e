# Sprint wrap-up pilot

Prepare a manual, five-section retrospective preview from verified dated evidence. The pilot uses accessible Jira issues and comments, linked PR/CI records, and relevant discussions. It discloses incomplete sources and omits status-at-closure delivery totals.

Source repository: [openshift-eng/oape-ai-e2e](https://github.com/openshift-eng/oape-ai-e2e). Entrypoint: [prompts/sprint-wrap-up-pilot.md](prompts/sprint-wrap-up-pilot.md). Rules version: pilot-v3.5.1.

Repository entrypoint for Chai: `.chai/sprint-wrapup/prompts/sprint-wrap-up-pilot.md`.

## What this version does

Chai gathers evidence through its existing integrations, preserves result references, uses its available Python analysis runtime for record checks and calculations, and writes a preview in the existing authorised private conversation.

The preview uses a short summary and five retrospective sections containing every substantive verified eligible outcome in its proper section. The redundant project roundup/index is off by default. Positive proposal/implementation/release milestones belong under What went well. There is no hard three-finding limit; project/topic groups and concise bullets keep it readable. The default Slack-friendly report uses bold topic-led bullets, compact clickable sources and a short coverage note. Detailed coverage, review provenance and acceptance checks are shown in a private appendix only when requested. Missing board-column configuration, issue changelogs or Slack coverage does not prevent supported findings.

The repository supplies instructions, a [report template](report-template.md), [analysis rules](analysis-rules.md) and generic [configuration](config.json). It does not contain an automated collector. It includes an offline pure-Python validator that checks whether the collected outcomes have direct source citations in their required retrospective sections. The live pilot must still be exercised and reviewed.

## Private runtime inputs

Provide these workflow inputs privately to the bot:

- `jiraSite`: the Jira site for its configured integration.
- `boardId`: the numeric team board ID.
- `sourceChannel`: the discussion source to search.
- `outputChannel`: the intended later test-report destination.

These are this workflow's input names, not native Chai YAML fields. Use an authorised manual request or approved private task instructions. Per-run inputs are sufficient for testing; the bot must not claim persistence without an actual supported save.

[runtime.example.json](runtime.example.json) contains null placeholders, not working defaults. An ignored `runtime.local.json` can preserve a developer's copy for the private handoff. It is not committed or delivered to a remote bot automatically.

Keep real runtime inputs and generated evidence out of Git. This repository contains generic workflow files.

## Sprint selection and its limitations

On every new analysis invocation, attempt to identify the configured board's latest closed sprint from a fresh listing. Prefer candidates whose originating board is verified to match; exclude known foreign-origin sprints. Rank eligible returned candidates by actual completion time, not name, numeric ID or page position.

Call the selection verified only when all relevant listing pages and ownership/ranking metadata are accounted for, or an authoritative native helper demonstrably guarantees that completeness. An untruncated displayed list alone does not prove upstream completeness.

When that guarantee is unavailable, use the most recently completed usable returned candidate and label the selection **Provisional** in the preview. Explain any unknown ownership or ranking metadata. This preview does not certify the latest closed sprint.

A candidate needs a known ID, closed state, usable start time and actual completion time. Complete listing metadata may supply these fields; a matching structured Jira Sprint field may fill candidate details without proving listing completeness. Do not require a separate sprint lookup when the necessary metadata is already established. Conflicting or missing reporting-window metadata remains a diagnostic.

## Preview in a DM

An authorised DM using an existing persona is valid for the pilot while channel onboarding is pending. Its footer identifies the answering persona, not a target-channel mapping. Do not block a DM preview on the future channel's mapping or posting permission.

Return the report as an ordinary reply in that same private conversation, or as a private host artifact. This revision does not publish a channel report, create a report thread, persist private inputs, or configure scheduling. Test the eventual channel persona's integrations separately when it is ready.

## Run and review

Register or explicitly load the entrypoint and all referenced files from the same pinned commit. Supply the real runtime inputs separately. A suitable request is:

> Load the pinned pilot-v3.5.1 workflow and private runtime inputs. Resolve the most recent usable returned closed-sprint candidate, label selection provisional unless completeness is established, and generate the five-section preview here. Include source limitations and no status-at-closure totals.

The minimum for a new analysis includes the private runtime inputs, a usable closed candidate/window and a successful issue query, even when that query returns no visible records or only a partial listing. Follow supported inventory pagination and the bounded evidence scope below. Explain unfinished collection and do not claim the whole sprint was analysed.

Review the findings against their sources, check provisional-selection wording and assess readability. The preview must remain useful without invented lessons, causal claims or delivery figures.

## Review scope and stopping

For each issue, inspect available context and supported comment pages, screen directly linked PR/MR metadata, and verify the dated linked evidence needed for candidate findings. Complete historical CI attempts, artifacts and unrelated timelines are outside the default scope. Missing evidence narrows or excludes a claim; it does not require endless investigation.

Use batches of 15 and one mutually exclusive issue state: Reviewed to scope, Limited by unavailable evidence, Pending, or Not started. Limited means the other accessible required work is finished; Pending means accessible required work remains. All four counts reconcile to the retrieved inventory. This revision replaces ambiguous detailed/partial labels without automatically upgrading old work.

Reuse verifiable source references and re-evaluate prior findings. On a new analysis invocation resolve the sprint afresh; reuse only matching-window evidence. Stop when the retrieved set has no Pending or Not started issues, or state the actual execution limit and preserve remaining work privately. Do not requeue inaccessible sources without a changed condition.

The main report contains short topic-led findings with direct clickable citations and plain-language uncertainty. Keep stable IDs/classifications, new/reused provenance, review states, exact timestamps and acceptance checks in the audit record and any requested private appendix, with full issue lists in the private ledger. A passing lab exercise alone does not establish a lesson.

## Coverage across projects and retrospective sections

Build an outcome inventory before writing the retrospective. Proposal/design merges and approvals are milestones even when their issues have no comments or the proposal was opened before the sprint. Use older comment URLs for discovery and the linked primary event time for eligibility. A provisional proposal merge does not establish implementation or final design approval.

When likely milestone links are missing, attempt supported exact-key search in established source repositories or one relevant parent lookup. If that capability is unavailable, record the gap instead of claiming no work occurred. No additional integration or unrestricted repository search is assumed.

Each retrieved project is mapped internally to its actual retro sections or an honest evidence-gap statement. That coverage check remains required even though the project index is not displayed by default. Put every substantive verified eligible outcome in its required retrospective section. In particular, proposal merges must appear in What went well even if also discussed as decisions under Lessons. A roundup reference alone is insufficient. Review completion and section representation are separate acceptance checks.

## Executable coverage validation

Load [scripts/validate_report.py](scripts/validate_report.py) at the same pinned commit and call validate_report(ledger, report_text) in the available Python analysis runtime. It uses only the standard library and performs no file/network/publishing actions. The module docstring documents its input; the analysis rules define how to build the full ledger from source records.

The function checks direct citations inside the required section. It rejects a proposal merge mentioned only in the project roundup, Lessons or an appendix. It checks every supplied eligible substantive outcome without a count limit, including cross-project outcomes, and keeps the result Partial when collection/unverified candidates remain incomplete.

This validates placement, not upstream discovery, evidence truth or semantic wording. Keep the source reconciliation and classification checks. If the runtime cannot execute it, disclose Not run and do not mark coverage Pass. Do not infer missing helper execution from a successful report render.

For an in-memory host, use the original complete validator source returned by the pinned repository read:

```python
namespace = {"__name__": "sprint_wrapup_coverage"}
exec(validator_source, namespace)
coverage = namespace["validate_report"](ledger, report_text)
```

ledger must come from the source inventory before narrative selection, and report_text must match the complete rendered report. Keep the actual coverage result; rerun after any edits that change section content or source links.

Local regression checks: `python3 -B -m unittest discover -s .chai/sprint-wrapup/tests -v`. Cases use fictional records; private team evidence stays outside Git.

## Restyle an existing preview

An explicit format-only request keeps the original selected sprint and exact window. Reuse verifiable evidence references and actual source URLs; do not select another sprint or repeat full collection to change the layout. Targeted source checks may restore missing citations. Disclose that the evidence was not refreshed, retain its original selection/collection times and never upgrade review states based on appearance.

The main report has a readable date range, a two-sentence summary, all five original retrospective headings with concise project/topic groups. No fixed count ceiling may truncate verified substantive outcomes or supported actions. Bold topic titles and compact source links replace bracketed IDs and repeated fact labels. Keep important caveats beside their findings and use readable dates only where useful. Recorded follow-ups and suggestions stay distinct.

includeCoverageAppendixByDefault is false: the detailed appendix is on request. That changes display only, not evidence checks or required disclosure. Do not promise that an appendix or ledger was saved unless supported storage actually exists.

## Normal report and debug output

The normal report contains the summary, five retro blocks grouped by project/topic, and a short material-coverage note. Both includeProjectRoundup and includeCoverageAppendixByDefault are false. An explicit validation/debug request may ask for the appendix; the current authorised audience still applies, and the Private heading itself grants no additional privacy.

Partial review and provisional selection are evidence states, not decorative labels. Keep them accurate until the underlying review or listing proof is complete. A display-only change does not complete unfinished source work or establish exhaustive sprint selection.

## Pilot acceptance

Evaluate workflow/window, inventory, review scope, evidence/classification, outcome/project coverage, and presentation/boundary for every run. Show the full checklist only in a requested private appendix; disclose material gaps in the main report regardless. Inventory or unfinished assessment can be Partial while supported findings remain useful. Source limitations stay visible, and an accurately qualified provisional sprint is allowed. These checks do not establish production scheduling or publication readiness.

## Review cases

- A later listing page cannot be verified: produce a provisional selection, not a certified latest-sprint claim.
- A known foreign-origin sprint closed later: exclude it. Unknown ownership keeps selection provisional.
- The selected candidate's actual completion time is missing or conflicts: return a diagnostic.
- A current issue is Closed with no historical transitions: use it as current context, not as proof of completion during the sprint.
- A PR merged within the window: report that merge; do not infer release.
- CI checks are green now but historical state is unknown: do not call the sprint-end checks green.
- A comment was edited after closure: do not assert its current body was known at closure without a historical version.
- A Slack thread timestamp is in range but individual message times are absent: use it for discovery, not as a dated finding.
- Cross-project key-range continuation returns an empty batch: do not infer the original query is complete. Use native paging or validated seen-ID/key exclusions.
- An accessible required comment page is unread: mark the issue Pending and preserve the next read privately.
- A required source is inaccessible after normal bounded retries and all other accessible work is finished: mark Limited by unavailable evidence; retain supported findings and stop requeueing it.
- All required checks are complete but unrelated CI history is unread: Reviewed to scope is valid; do not claim exhaustive CI coverage.
- An old partial label has no recoverable references: reassess it; do not upgrade from the label alone.
- An issue is Pending but has a verified merge event: that event may support a scoped finding without upgrading the issue.
- A proposal link was posted before the sprint but merged inside it: discover it from the older comment and verify the primary merge event.
- A proposal has no comment/direct link: attempt supported exact-key search in an established repository; an unavailable search is a gap, not proof of no outcome.
- A provisional proposal merged: report the merge without claiming final approval, implementation or shipment.
- More than three substantive outcomes or projects exist: retain them in the proper retrospective sections, grouped concisely, without a hard cap.
- A proposal merge appears only in the roundup or Lessons: fail section coverage and place its dated merge in What went well.
- Known outcomes are placed but source collection is incomplete: the validator result stays Partial; do not claim complete discovery.
- A validator runtime is unavailable: disclose Not run; do not invent a Pass.
- A project has no eligible verified outcome: state the reviewed scope or source gap instead of inventing progress.
- One outcome spans projects: describe it once and retain cross-project references.
- Every issue was reviewed but a verified major milestone was omitted: fail the separate outcome/project coverage check and correct the required retrospective section.
- A finding groups several merges: link each merge directly and retain its exact date/time in the evidence record.
- A report hides all source links in an appendix: restore compact clickable citations beside the findings.
- A format-only request arrives after the sprint: preserve the original window and disclose evidence age; do not call it a fresh analysis.
- The appendix is not requested: show only the readable preview and short material-coverage note, while still evaluating acceptance checks.
- Plain-language formatting removes fact labels: retain reported-claim attribution and explicit uncertainty.
- A lab validation passed without an explicit discovery: classify it as an outcome, not a lesson.
- A mitigation predates a setback comment: preserve that order and do not invent the trigger.
- An actual tool/runtime limit stops review: give the limit and reconciled remaining states; return the supported preview.
- No accessible in-scope work remains: generate the report; do not continue into unrelated histories.
- A later preview changes the retrieved count: reconcile the actual paging/query difference and correct the earlier completeness claim.
- No usable discussions or lessons were found: retain the section and describe the evidence gap.
- The future channel is not configured: return the preview in the current authorised DM.
- The issue query returns zero visible records successfully: show empty sections without asserting that the team did no work.

Verified latest-closed selection, historical metrics, private configuration persistence, channel delivery and cross-run scheduling controls remain later validation work.

## Use the manual pilot PR

Chai support confirmed that this manual pilot can use an open PR targeting the organisation repository, with the exact PR head commit SHA and entrypoint path. A formal GitHub review or merge into the default branch is not required for this manual preview. The four core workflow files and the coverage validator must be readable at that same commit.

Send the PR link, full head SHA and entrypoint path when invoking Chai. Branch updates do not change an already pinned revision. Keep private runtime values in the authorised conversation or private task configuration. This manual-pilot confirmation does not establish the requirements for registering a production skill or scheduled task.
