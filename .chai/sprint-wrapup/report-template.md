# Sprint wrap-up preview template

Rules version: pilot-v3.1.

Use this with the [analysis rules](analysis-rules.md). All double-brace tokens are placeholders and must be replaced or omitted as instructed. This template is the content of one logical private preview response. It does not authorise channel publication.

## Rendering conventions

- Return an ordinary reply in the current authorised DM/private conversation, or a private host artifact.
- Show the proposed summary, the five exact retrospective sections and coverage notes. Do not create an actual report parent/thread.
- Use Slack-native links, for example `<https://example.atlassian.net/browse/DEMO-123|DEMO-123>`. This example is syntax, not a finding.
- Send readable content, without these authoring notes or the code fences used below to show the format.
- Label observations Recorded fact or Interpretation and actions Recorded action or Suggested action.
- Use at most the configured five findings per non-action section and five suggested actions. Split long ordinary replies if the host requires it, keeping the same private conversation.
- Use plain owner names only; no automatic user/channel mentions.
- Omit exact record counts when not reproducible; never fill unavailable values with zero.
- Do not introduce historical Done/Open/completion totals or historical check-state claims.
- Keep evidence and limitations concise. Keep full raw results and the evidence ledger in authorised run storage.

## Proposed summary

```text
*PREVIEW — {{SPRINT_NAME}} wrap-up*
Board: {{BOARD_LABEL_AND_ID}}
Sprint ID: {{SPRINT_ID}} | Selected: {{SELECTED_AT_UTC}}
Selection: {{VERIFIED_OR_PROVISIONAL_LABEL_AND_REASON}}
Evidence window: {{START_UTC}} → {{ACTUAL_CLOSE_UTC}}
Rules: pilot-v3.1 | Generated: {{GENERATED_UTC}}

Retrieved issue records: {{REPRODUCIBLE_UNIQUE_COUNT_OR_NOT_ESTABLISHED}}.
Issue-list coverage: {{COMPLETE_FOR_VISIBLE_QUERY_PARTIAL_OR_UNKNOWN_AND_REASON}}.

{{ONE_OR_TWO_SUPPORTED_SUMMARY_SENTENCES}}
This preview omits status-at-closure delivery totals.
```

When selection is not certified, use: “Provisional — most recent usable returned closed candidate; {{MISSING_GUARANTEE}}.” Never shorten that to an unqualified “latest closed sprint.”

“Verified — latest closed sprint” is allowed only with the selection evidence required by the rules. The summary must be supported by findings below. No findings is a valid outcome; do not manufacture a positive or negative overall judgement.

## What went well

```text
*What went well*
• [{{FINDING_ID}}] [{{RECORDED_FACT_OR_INTERPRETATION}}] {{SUPPORTED_OUTCOME_OR_IMPROVEMENT}}
  Event: {{EVENT_UTC}}. Evidence: {{DIRECT_SOURCE_LINKS}}.
  {{NECESSARY_QUALIFICATION}}
```

If empty: “No qualifying positive outcome or improvement was documented in the collected evidence.”

## What didn’t go well

```text
*What didn’t go well*
• [{{FINDING_ID}}] [{{RECORDED_FACT_OR_INTERPRETATION}}] {{DOCUMENTED_SETBACK_AND_EFFECT}}
  Event/report: {{EVENT_UTC}}. Evidence: {{DIRECT_SOURCE_LINKS}}.
  {{NECESSARY_QUALIFICATION}}
```

If empty: “No qualifying setback was documented in the collected evidence.” This is a statement about the inspected evidence.

## Where are you stuck / confused? Challenges / Blockers?

```text
*Where are you stuck / confused? Challenges / Blockers?*
• [{{FINDING_ID}}] [{{RECORDED_FACT_OR_INTERPRETATION}}] {{REPORTED_CHALLENGE_OR_QUESTION}}
  Reported: {{EVENT_UTC}}. Resolution: {{SUPPORTED_RESOLUTION_OR_UNVERIFIED}}.
  Evidence: {{DIRECT_SOURCE_LINKS}}. {{NECESSARY_QUALIFICATION}}
```

For unresolved historical state: “Blocker reported during the sprint; resolution by closure unverified.”

If empty: “No qualifying challenge or question was found in the collected evidence.” Do not describe unknown discussion coverage as an absence of team discussion.

## What have you learnt?

```text
*What have you learnt?*
• [{{FINDING_ID}}] [Recorded fact] {{EXPLICIT_DISCOVERY_DECISION_OR_LESSON}}
  Recorded: {{EVENT_UTC}}. Evidence: {{DIRECT_SOURCE_LINKS}}.
  {{SUPPORTED_IMPLICATION_IF_RECORDED}}
```

If empty: “No explicit lesson was documented in the collected evidence.”

## Action

```text
*Action*
• [{{ACTION_ID}}] [Recorded action] {{DOCUMENTED_FOLLOW_UP}}
  Recorded: {{EVENT_UTC}}. Owner/date: {{DOCUMENTED_VALUES_OR_NOT_RECORDED}}.
  Evidence: {{DIRECT_SOURCE_LINKS}}.

• [{{ACTION_ID}}] [Suggested action] {{CONCRETE_NEXT_STEP}}
  Addresses: {{FINDING_ID_AND_DIRECT_SOURCE_LINKS}}.
  Owner/date to agree.
```

Omit either pattern when there are no actions of that type. If both are empty: “No recorded follow-up or sufficiently supported suggested action was identified.”

## Coverage and limitations

```text
*Coverage and limitations*
Sprint selection: {{LISTING_SCOPE_COMPLETION_EVIDENCE_AND_OWNERSHIP_LIMITS}}.
Jira: {{QUERY_PAGING_METHOD_COMPLETION_EVIDENCE_AND_RETRIEVED_RECORD_SCOPE}}.
Detailed review: {{REVIEWED_ISSUE_COUNT_OR_UNKNOWN}} of {{RETRIEVED_UNIQUE_COUNT_OR_UNKNOWN}} retrieved issues; {{REVIEWED_KEYS_OR_PRIVATE_LEDGER_REFERENCE}}.
Projects: {{PER_PROJECT_RETRIEVED_AND_REVIEWED_COUNTS_OR_UNKNOWN}}.
{{PRIOR_COUNT_CORRECTION_AND_OBSERVED_REASON_IF_APPLICABLE}}
PRs/CI: {{EXAMINED_RECORDS_PAGES_RUNS_COMMITS_AND_UNREAD_LIMITS}}.
Discussions: {{SOURCE_CHANNEL_SEARCH_SCOPE_MESSAGE_CITATIONS_AND_KNOWN_OR_UNKNOWN_FRESHNESS}}.
Historical status: {{AVAILABLE_OR_UNAVAILABLE}}; no status-at-closure delivery totals calculated.
{{OTHER_LIMITATIONS_AND_EFFECT_ON_FINDINGS}}
{{SELECTION_NOTE_IF_ADDITIONAL_FINDINGS_EXIST}}
Loaded: {{REPOSITORY_AND_COMMIT}} | pilot-v3.1.
Private inputs: {{USED_FOR_THIS_RUN_OR_CONFIRMED_EXISTING_PRIVATE_CONFIGURATION}}.
```

An untruncated displayed sprint list alone is not upstream completion proof. Current-head checks are not a historical check snapshot. An empty indexed search with unknown freshness does not establish no discussion.

## Diagnostic only when minimum inputs are missing

Use this instead of the five-section preview only when the minimum cannot be established. Missing changelogs, board-column configuration or Slack coverage alone must not trigger this outcome.

```text
*PREVIEW — Sprint wrap-up unavailable*
Board: {{BOARD_ID_OR_UNKNOWN}}
Missing minimum: {{RUNTIME_INPUT_USABLE_CLOSED_CANDIDATE_TIME_WINDOW_OR_SUCCESSFUL_ISSUE_QUERY}}
Observed: {{VERIFIED_PROGRESS}}
Needed next: {{SPECIFIC_READ_OR_CLARIFICATION}}
```

Return the diagnostic in the current authorised private conversation. Do not publish it as a new channel post.
