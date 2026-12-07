# Sprint wrap-up preview template

Rules version: pilot-v3.8.2.

Use with the [analysis rules](analysis-rules.md) and [config.json](config.json). Replace or omit all double-brace placeholders as instructed. The default output is a short summary, five retrospective sections containing the actual outcomes, and a short coverage note. Omit the project roundup/index unless explicitly requested. Include the detailed private appendix only when explicitly requested. Reply only in the existing authorised private conversation or private artifact.

## Rendering conventions

- Keep the five exact retrospective headings, with outcomes grouped by project/topic; a simple icon before each heading is optional. Use Slack bold topic titles, spacing and ordinary bullets. Do not create a report parent/thread or assume interactive/collapsible Slack components.
- Keep the summary to two sentences and each finding to one or two sentences. There is no hard count limit for substantive verified findings or supported actions. Group related items by project/topic and split ordinary replies in the same private conversation when needed. Do not remove outcomes to meet an old three-item ceiling.
- Lead with the supported outcome, setback or decision. Add impact only when recorded. Keep technical names the team needs without reproducing audit narration.
- Omit bracketed finding IDs and Recorded fact labels from the main report. Retain the IDs and classifications in the private ledger. Attribute reported claims in prose; mark interpretations with wording such as “This suggests…” so uncertainty remains visible.
- Use compact real clickable Slack-native citations beside each finding, for example `<https://example.atlassian.net/browse/DEMO-123|DEMO-123>`. Useful labels identify the issue, PR/MR or CI run. The example is syntax only. Every event in a grouped finding needs its own link; do not hide citations in the appendix or invent a URL.
- Use readable UTC dates for the actual sprint window. Keep exact start/actual-close and event timestamps in the evidence record/audit appendix. Display event dates or clock times when they matter to interpretation; omit repeated ISO timestamps.
- Keep claim-specific caveats in plain language beside the claim, such as “We could not verify the decision by sprint closure.” Do not remove important qualifications for readability.
- Under Action distinguish recorded follow-ups from suggestions. Show documented owner/date values when useful; do not assign new owners, invent deadlines or use automatic mentions. One note for suggested owners/dates is enough.
- Omit unknown/unreproducible counts or call them unknown; never substitute zero. Counts describe visible issue records, not completed deliveries. Historical delivery totals remain excluded.
- Render the completed wrap-up only after the run controller returns ready with may_render_report=true. Pending/Not started work requires another batch or an evidenced checkpoint; missing latest-closed pagination requires an integration-gap diagnostic in that mode. Explicit user-selected mode uses the supplied closed-sprint window and input provenance without listing sprints. A format-only continuation preserves its existing sprint/window and source gaps. Include a short reformat note, not a fresh-analysis claim.
- Return readable content without authoring notes, placeholder braces or example fences. Include the appendix only on request, in the same private conversation/artifact. Do not promise saved details without actual retrievable storage.

## Main preview

```text
*Sprint wrap-up | {{SPRINT_NAME}}*
_Preview · {{READABLE_START_DATE}}–{{READABLE_ACTUAL_CLOSE_DATE}} UTC_
{{SELECTION_NOTE}}

{{ONE_OR_TWO_SUPPORTED_SUMMARY_SENTENCES}}

✅ *What went well*
*{{PROJECT_KEY_AND_VERIFIED_PRODUCT_LABEL_IF_AVAILABLE}}*
• *{{SHORT_TOPIC}}* — {{SUPPORTED_OUTCOME_AND_NECESSARY_QUALIFICATION}} {{COMPACT_DIRECT_SOURCE_LINKS}}

⚠️ *What didn’t go well*
• *{{SHORT_TOPIC}}* — {{DOCUMENTED_SETBACK_AND_RECORDED_EFFECT_WITH_ATTRIBUTION}} {{COMPACT_DIRECT_SOURCE_LINKS}}

🚧 *Where are you stuck / confused? Challenges / Blockers?*
• *{{SHORT_TOPIC}}* — {{REPORTED_CHALLENGE_AND_SUPPORTED_RESOLUTION_OR_UNCERTAINTY}} {{COMPACT_DIRECT_SOURCE_LINKS}}

💡 *What have you learnt?*
• *{{SHORT_TOPIC}}* — {{EXPLICIT_DISCOVERY_DECISION_OR_CONCLUSION_AND_RECORDED_IMPLICATION}} {{COMPACT_DIRECT_SOURCE_LINKS}}

🎯 *Action*
*Recorded follow-ups*
• *{{SHORT_TASK}}* — {{DOCUMENTED_FOLLOW_UP_AND_SUPPORTED_PROGRESS}} {{DOCUMENTED_OWNER_DATE_IF_AVAILABLE}} {{COMPACT_DIRECT_SOURCE_LINKS}}

*Suggestions for the team*
• *{{SHORT_TASK}}* — {{CONCRETE_NEXT_STEP_LINKED_TO_A_SUPPORTED_FINDING}} {{COMPACT_DIRECT_SOURCE_LINKS}}
Suggested owners and dates need team agreement.

_About this preview: {{SHORT_VISIBLE_ISSUE_SCOPE_AND_MATERIAL_REVIEW_SOURCE_DISCUSSION_GAPS}}_
{{FORMAT_ONLY_NOTE_IF_APPLICABLE}}
```

Keep project coverage in the private audit record. Show the actual findings in the five retrospective sections and material project evidence gaps in the short coverage note; do not add a separate navigation index by default. Under each retrospective heading, group actual outcomes by project/topic as useful. Every substantive verified positive milestone, including each proposal merge, must be named in What went well with its own direct source citation. Related milestones may share a concise bullet, but a generic headline with an unexplained list of links is insufficient. A roundup, Lesson or Action mention does not replace it. Preserve cross-project deduplication references and do not truncate any section to three findings. Include only supported actions, without inventing a quota. Omit an action sublabel when no actions of that type exist. If an entire section is empty, keep its exact heading with the corresponding empty state below. Do not repeat a long owner/date disclaimer for every suggestion.

For latest-closed, the completed fresh-run default requires verified native selection; do not render a report as a substitute for its failed preflight. For explicit user-selected mode, render the note “User-selected historical sprint” and keep its supplied window/input provenance in the audit record. This mode needs no sprint-list proof and must not claim latest ranking or independently verified ownership. For an explicitly requested unfinished debug preview only, use a visible note such as “Sprint selection is provisional: we could not verify the complete closed-sprint list.” Tailor the reason to the actual ownership/ranking/coverage gap. Keep the word provisional and do not say guaranteed latest. In latest-closed mode omit that warning only when selection was verified. In user-selected mode use its explicit historical-selection note without a provisional latest-selection warning. Keep the applicable provenance in the audit record.

Run the pinned section validator on the exact rendered report before returning it; correct missing known outcomes and rerun after report edits. Its actual result goes in the audit record/requested appendix, never a guessed Pass. The About this preview note states material source limits and unfinished accessible review as applicable, even when the appendix is omitted. For example, say that some linked sources were inaccessible or Slack search coverage was unknown; do not imply that all sources were checked or no team discussions occurred.

For a format-only output, use “Reformatted from the existing preview; sprint evidence was not refreshed.” If targeted citation checks were performed, qualify the note accurately without implying a full new analysis. Preserve the original evidence selection/collection times in the audit record and record formatting time separately.

Do not state that a blocker remained open at closure without historical evidence. A passing lab exercise alone is an outcome, not a lesson; a merge is not shipment. Preserve the actual order of a mitigation and a setback report.

## Empty states

If no projects were retrieved successfully, state in the coverage note: “No visible issue records were returned; project outcome coverage could not be established.” Partial inventory belongs in a checkpoint or an explicitly requested unfinished debug preview, with its missing-project risk disclosed; it is not a completed fresh-run report.

Use a short source-scoped sentence instead of a fabricated finding:

- What went well: “No supported positive outcome was identified in the reviewed evidence.”
- What didn’t go well: “No supported setback was identified in the reviewed evidence.”
- Where are you stuck / confused? Challenges / Blockers?: “No documented challenge was identified in the reviewed evidence.”
- What have you learnt?: “No explicit lesson or decision was documented in the reviewed evidence.”
- Action: “No supported follow-up was identified in the reviewed evidence.”

An empty section describes the collected evidence, not everything the team did or discussed.

## Optional private coverage appendix

Render this only when explicitly requested. It is omitted from the normal report. The Private heading does not apply access controls; the host conversation/artifact determines visibility. Evaluate the checks regardless. Use compact project lines instead of wide Slack tables, preserve exact timestamps here or in an actual retrievable ledger, and keep full issue-key lists/raw results out of the main preview.

```text
*Private coverage appendix — pilot-v3.8.2*
Board: {{BOARD_LABEL_AND_ID}} | Sprint: {{SPRINT_ID}}
Evidence selected: {{ORIGINAL_SELECTED_AT_UTC}} | Collected: {{ACTUAL_COLLECTION_TIME_OR_RANGE}}
Output generated/reformatted: {{CURRENT_RENDER_TIME_UTC}}
Window: {{EXACT_START_UTC}} → {{EXACT_ACTUAL_CLOSE_UTC}}
Selection: {{LABEL_METADATA_SOURCES_AND_LISTING_OWNERSHIP_RANKING_LIMITS}}.
Execution: {{NEW_ANALYSIS_OR_FORMAT_ONLY_WITH_ANY_TARGETED_SOURCE_CHECKS}}.

Inventory: {{REPRODUCIBLE_UNIQUE_COUNT_OR_UNKNOWN}} distinct visible issues.
Coverage: {{COMPLETE_FOR_VISIBLE_QUERY_PARTIAL_OR_UNKNOWN}} — {{PAGING_AND_TERMINAL_RECEIPT_OR_GAP}}.
{{PRIOR_COUNT_CHANGE_AND_OBSERVED_REASON_IF_APPLICABLE}}

Scope: issue context/comment pages, direct PR/MR screening and claim-specific linked evidence.
Review states: Reviewed to scope {{R}}; Limited by unavailable evidence {{L}}; Pending {{P}}; Not started {{N}}.
Projects:
• {{PROJECT}}: retrieved {{TOTAL}}; reviewed {{R}}; limited {{L}}; pending {{P}}; not started {{N}}.
Reconciliation: {{ACTUAL_CHECK_OF_UNIQUE_STATES_AND_PROJECT_TOTALS_OR_UNKNOWN}}.
Outcome/project coverage: {{RETRIEVED_PROJECTS_VS_ACTUAL_RETRO_GROUPS_OR_EXPLICIT_GAPS_AND_OUTCOME_SECTION_DISPOSITIONS}}.
Run controller: {{ACTUAL_NEXT_ACTION_MAY_RENDER_AND_COMPLETION_STATUS}}.
Sprint pages: {{ACTUAL_CONTIGUOUS_PAGE_RECEIPTS_AND_TERMINAL_PROOF}}.
Section validator: {{ACTUAL_STATUS_REPORT_FINGERPRINT_AND_MISSING_OUTCOMES_OR_NOT_RUN}}.
Discovery gaps: {{MISSING_MILESTONE_LINKS_SEARCH_CAPABILITY_OR_PRIMARY_EVENT_RECORDS}}.

Source limits: {{UNAVAILABLE_REQUIRED_READS_AND_THEIR_EFFECT}}.
Remaining accessible work: {{PENDING_READS_OR_NONE}}.
Stop reason: {{SCOPE_FINISHED_FOR_RETRIEVED_SET_OR_SPECIFIC_EXECUTION_LIMIT}}.
PRs/CI: {{CLAIM_SPECIFIC_EVIDENCE_AND_MATERIAL_GAPS}}.
Discussions: {{SEARCH_SCOPE_CITATIONS_OR_NO_USABLE_HITS_AND_COVERAGE_FRESHNESS_LIMITS}}.
Finding audit: {{MAIN_BULLET_TOPIC_TO_STABLE_ID_CLASSIFICATION_EXACT_EVENT_TIMES_AND_NEW_OR_VERIFIABLY_REUSED_REFERENCES}}.
Action ownership: {{RECORDED_VALUES_OR_NOT_RECORDED_AND_PROPOSALS_REQUIRING_AGREEMENT}}.
Private ledger: {{ACTUAL_RETRIEVABLE_LOCATION_REFERENCE_OR_STORAGE_LIMITATION}}.
{{NOTE_THAT_FINDINGS_ARE_A_SELECTION_IF_APPLICABLE}}

Acceptance:
• Workflow and window: {{PASS_PARTIAL_OR_FAIL_AND_REASON}}.
• Inventory: {{PASS_PARTIAL_OR_FAIL_AND_REASON}}.
• Review scope: {{PASS_PARTIAL_OR_FAIL_AND_REASON}}.
• Evidence and classification: {{PASS_PARTIAL_OR_FAIL_AND_REASON}}.
• Outcome and project coverage: {{PASS_PARTIAL_OR_FAIL_AND_REASON}}.
• Presentation and boundary: {{PASS_PARTIAL_OR_FAIL_AND_REASON}}.

Historical delivery totals: excluded.
Loaded: {{REPOSITORY_AND_EXACT_COMMIT}} | pilot-v3.8.2.
Private inputs/storage: {{ACTUAL_RUN_ONLY_OR_VERIFIED_CONFIGURATION_AND_STORAGE_STATUS}}.
```

The four review states are mutually exclusive and reconcile per project and globally to retrieved issues. Limited is unavailable required evidence after other accessible work finished; Pending means accessible required work remains. An issue state does not alone determine whether one specific finding is valid. No Pending/Not started issues allows a scoped completion claim, subject to inventory and source limits.

Appendix visibility does not change evidence standards or authorise wider publication. Do not mark missing citations as Pass, treat formatting as evidence refresh, or claim durable ledger storage that was not verified.

## Collection checkpoint or integration gap

Use this instead of the completed five-section report when the controller is not ready. Keep it short. Do not include a long partial wrap-up to obscure the unfinished queue.

```text
*Sprint wrap-up — {{COLLECTION_CHECKPOINT_OR_INTEGRATION_GAP}}*
Phase: {{ACTUAL_CONTROLLER_ACTION_OR_RESUME_ACTION}}
Observed: {{VERIFIED_PROGRESS_AND_REMAINING_COUNTS}}
Reason: {{ACTUAL_HOST_TOOL_LIMIT_WITH_EVIDENCE_OR_MISSING_OPERATION_CONTRACT}}
Next: {{CONTROLLER_NEXT_BATCH_PAGE_REQUEST_OR_MAINTAINER_CAPABILITY_CHANGE}}
Checkpoint: {{ACTUAL_PRIVATE_REFERENCE_OR_STORAGE_LIMITATION}}
```

Do not describe an operation not exposed by the persona as a permission denial. Do not invent checkpoint persistence or claim these helpers can extend runtime limits. A stopped run has not passed the completion test. A fully finished accessible review with source limits instead uses the normal report and a short accurate source-limit note.

## Diagnostic only when minimum inputs are missing

Use for a genuinely missing analysis minimum. Missing optional historical reads or missing discussion evidence alone do not trigger it. A format-only request with missing references must first narrow/omit the affected claims and explain the limitation.

```text
*Sprint wrap-up preview unavailable*
Missing: {{MISSING_MINIMUM_IN_PLAIN_LANGUAGE}}
Checked: {{VERIFIED_PROGRESS}}
Next step: {{SPECIFIC_READ_OR_CLARIFICATION}}
```

Return the diagnostic only in the existing authorised private conversation.
