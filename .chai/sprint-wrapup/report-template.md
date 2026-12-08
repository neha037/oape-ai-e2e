# Sprint wrap-up preview template

Rules version: pilot-v3.9.

Use the [analysis rules](analysis-rules.md) and [config](config.json). Draft the main preview below and replace all placeholders. Return it only when the controller permits it. Group findings by project or topic, use at most two sentences per finding, and retain every substantive verified outcome.

Give each distinct event a compact clickable citation, such as `<https://example.atlassian.net/browse/DEMO-123|DEMO-123>` for Slack. Cite primary evidence where available. Keep precise status and timing qualifications beside their claims, and use exact timestamps in the private record. Attribute reported effects. For suggestions, include a next step tied to a finding. Add recorded owners and dates only when the source supplies them.

Use the five headings exactly. Icons are optional. Show “User-selected historical sprint” for the explicit manual mode. A completed latest-closed report requires verified native selection. An explicitly requested unfinished diagnostic must identify its provenance or selection gap. On a format-only request mark the reformat separately and retain the prior evidence scope.

## Main preview

```text
*Sprint wrap-up | {{SPRINT_NAME}}*
_Preview · {{START_DATE}}–{{ACTUAL_CLOSE_DATE}} UTC_
{{SELECTION_NOTE}}

{{ONE_OR_TWO_SUPPORTED_SUMMARY_SENTENCES}}

✅ *What went well*
*{{PROJECT_OR_TOPIC}}*
• {{VERIFIED_OUTCOME_AND_QUALIFICATION}} {{DIRECT_SOURCE_LINKS}}

⚠️ *What didn’t go well*
• {{DOCUMENTED_SETBACK_AND_REPORTED_EFFECT}} {{DIRECT_SOURCE_LINKS}}

🚧 *Where are you stuck / confused? Challenges / Blockers?*
• {{REPORTED_CHALLENGE_AND_EVIDENCED_RESOLUTION_OR_UNCERTAINTY}} {{DIRECT_SOURCE_LINKS}}

💡 *What have you learnt?*
• {{DOCUMENTED_LESSON_OR_DECISION_AND_IMPLICATION}} {{DIRECT_SOURCE_LINKS}}

🎯 *Action*
*Recorded follow-ups*
• {{DOCUMENTED_FOLLOW_UP_AND_ANY_RECORDED_OWNER_OR_DATE}} {{DIRECT_SOURCE_LINKS}}

*Suggestions for the team*
• {{CONCRETE_NEXT_STEP_LINKED_TO_A_FINDING}} {{DIRECT_SOURCE_LINKS}}
Suggested owners and dates need team agreement.

_About this preview: {{VISIBLE_ISSUE_SCOPE_AND_MATERIAL_REVIEW_SOURCE_DISCUSSION_GAPS}}_
{{FORMAT_ONLY_NOTE_IF_APPLICABLE}}
```

Use readable dates, ordinary Slack formatting and short bullet groups. Omit unsupported action subgroups and unused placeholders. Keep issue-level audits, IDs and classifications in the private ledger. Omit the optional roundup and appendix by default. Every positive milestone, including a proposal merge, belongs in What went well with its own citation. Split a long preview into ordinary replies in the same authorised private conversation.

For a section with no eligible finding, keep its heading and use the matching scoped sentence:

- What went well: “No supported positive outcome was identified in the reviewed evidence.”
- What didn’t go well: “No supported setback was identified in the reviewed evidence.”
- Where are you stuck / confused? Challenges / Blockers?: “No documented challenge was identified in the reviewed evidence.”
- What have you learnt?: “No explicit lesson or decision was documented in the reviewed evidence.”
- Action: “No supported follow-up was identified in the reviewed evidence.”

The coverage note reports the visible Jira scope, material unavailable evidence and excluded or limited discussion coverage. Use only reproducible counts and describe zero visible issues as a query result. State historical uncertainty about blockers and other claims plainly. For an explicit format-only request, use “Reformatted from the existing preview” and say whether any targeted evidence checks occurred.

## Optional private audit

Include only on request. Use the actual loaded revision and rules version, selected site/board/sprint and window, selection source, collection and rendering times, inventory proof, reconciled issue states per project, outcome placement and excluded sources. Record the controller decision and its actual coverage, report fingerprint and missing placements. Include evidence references, recorded action ownership and known limits. Cite a retrievable private checkpoint or ledger only if one exists. Keep raw records out of the reply. Access depends on the authorised host destination.

## Checkpoint or integration gap

When the run cannot produce a completed preview, return a brief status in the current private conversation:

```text
*Sprint wrap-up — {{CHECKPOINT_OR_INTEGRATION_GAP}}*
Phase: {{CONTROLLER_ACTION_OR_RESUME_ACTION}}
Observed: {{VERIFIED_PROGRESS_AND_REMAINING_WORK}}
Reason: {{ACTUAL_LIMIT_OR_MISSING_OPERATION}}
Next: {{CONTROLLER_NEXT_STEP_OR_REQUIRED_INPUT}}
Checkpoint: {{PRIVATE_REFERENCE_OR_STORAGE_LIMITATION}}
```

Use this format for a missing minimum input, unfinished inventory or review, and failed validation that cannot be resolved during the run. An accessible review that finished with source limits uses the main template and discloses those limits.
