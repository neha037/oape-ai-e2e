# Sprint wrap-up pilot

Prepare a manual, five-section retrospective preview from verified dated evidence. The pilot uses accessible Jira issues and comments, linked PR/CI records, and relevant discussions. It discloses incomplete sources and omits status-at-closure delivery totals.

Source repository: [openshift-eng/oape-ai-e2e](https://github.com/openshift-eng/oape-ai-e2e). Entrypoint: [prompts/sprint-wrap-up-pilot.md](prompts/sprint-wrap-up-pilot.md). Rules version: pilot-v3.1.

Repository entrypoint for Chai: `.chai/sprint-wrapup/prompts/sprint-wrap-up-pilot.md`.

## What this version does

Chai gathers evidence through its existing integrations, preserves result references, uses its available Python analysis runtime for record checks and calculations, and writes a preview in the existing authorised private conversation.

The preview keeps all five retrospective sections. A section with no qualifying evidence uses an explicit empty state. Missing board-column configuration, issue changelogs or Slack coverage no longer prevents a preview from supported dated evidence.

The repository supplies instructions, a [report template](report-template.md), [analysis rules](analysis-rules.md) and generic [configuration](config.json). It does not contain an automated collector or a required Python helper script. The live pilot must still be exercised and reviewed.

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

On every invocation, attempt to identify the configured board's latest closed sprint from a fresh listing. Prefer candidates whose originating board is verified to match; exclude known foreign-origin sprints. Rank eligible returned candidates by actual completion time, not name, numeric ID or page position.

Call the selection verified only when all relevant listing pages and ownership/ranking metadata are accounted for, or an authoritative native helper demonstrably guarantees that completeness. An untruncated displayed list alone does not prove upstream completeness.

When that guarantee is unavailable, use the most recently completed usable returned candidate and label the selection **Provisional** in the preview. Explain any unknown ownership or ranking metadata. This preview does not certify the latest closed sprint.

A candidate needs a known ID, closed state, usable start time and actual completion time. Complete listing metadata may supply these fields; a matching structured Jira Sprint field may fill candidate details without proving listing completeness. Do not require a separate sprint lookup when the necessary metadata is already established. Conflicting or missing reporting-window metadata remains a diagnostic.

## Preview in a DM

An authorised DM using an existing persona is valid for the pilot while channel onboarding is pending. Its footer identifies the answering persona, not a target-channel mapping. Do not block a DM preview on the future channel's mapping or posting permission.

Return the report as an ordinary reply in that same private conversation, or as a private host artifact. This revision does not publish a channel report, create a report thread, persist private inputs, or configure scheduling. Test the eventual channel persona's integrations separately when it is ready.

## Run and review

Register or explicitly load the entrypoint and all referenced files from the same pinned commit. Supply the real runtime inputs separately. A suitable request is:

> Load the pinned pilot-v3.1 workflow and private runtime inputs. Resolve the most recent usable returned closed-sprint candidate, label selection provisional unless completeness is established, and generate the five-section preview here. Include source limitations and no status-at-closure totals.

The minimum is a usable closed candidate and a successful issue query for it, even when that query returns no visible records or only a partial listing. Collect all accessible pages and relevant evidence where supported. Explain unfinished collection and do not claim the whole sprint was analysed.

Review the findings against their sources, check provisional-selection wording and assess readability. The preview must remain useful without invented lessons, causal claims or delivery figures.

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
- Some comments or PR pages remain unread: disclose reviewed issue keys and per-project retrieved/reviewed coverage; do not imply complete review.
- A later preview changes the retrieved count: reconcile the actual paging/query difference and correct the earlier completeness claim.
- No usable discussions or lessons were found: retain the section and describe the evidence gap.
- The future channel is not configured: return the preview in the current authorised DM.
- The issue query returns zero visible records successfully: show empty sections without asserting that the team did no work.

Verified latest-closed selection, historical metrics, private configuration persistence, channel delivery and cross-run scheduling controls remain later validation work.

## Use the manual pilot PR

Chai support confirmed that this manual pilot can use an open PR targeting the organisation repository, with the exact PR head commit SHA and entrypoint path. A formal GitHub review or merge into the default branch is not required for this manual preview. All four workflow files must be readable at that same commit.

Send the PR link, full head SHA and entrypoint path when invoking Chai. Branch updates do not change an already pinned revision. Keep private runtime values in the authorised conversation or private task configuration. This manual-pilot confirmation does not establish the requirements for registering a production skill or scheduled task.
