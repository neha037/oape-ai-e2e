# Chai sprint wrap-up

Chai reads issues and linked evidence for a closed sprint through approved integrations. It replies in the original Slack thread with a short summary, five retrospective sections with named operator updates, dated citations and a coverage note.

## Run a private preview

1. In the private channel served by Chai, use [the manual prompt](prompts/sprint-wrap-up-pilot.md) from the open PR or reviewed default branch. Give the exact commit SHA. Chai loads the config, rules, template and all three helpers from that same pin.
2. Supply the Jira site, origin board, closed sprint ID and name, start and actual completion with time zones. Chai can use the private request as the selection reference. See [runtime.example.json](runtime.example.json). Add a discussion source only if the persona has approved access.
3. Read the report in the thread. A full preview requires terminal issue-query evidence, finished accessible review across projects and a validated exact draft. Long reports continue in ordered thread replies.

User-selected is the manual default. Request latest-closed explicitly when the persona exposes native sprint pages with terminal proof and board ownership. Both modes preserve the selected sprint window for the run.

The request covers the entire review. When available, Chai runs long reviews as one asynchronous workspace task and saves private progress between batches. A manual resume is needed only after an actual stop.

## Resume a private preview

Reopen the saved private checkpoint, or supply the inventory and diagnostic or canonical checkpoint files for an explicit user-selected sprint in another authorised private thread. The [checkpoint helper](scripts/resume_checkpoint.py) checks scope and inventory receipts before restoring review. Latest-closed continuation also needs its original sprint-page proof. A manual pilot finished after a same-thread resume. Unattended recovery needs separate hosted validation.

## Handoff to Chai maintainers

After peer review and merge to the default branch, share the merged SHA, [entrypoint](prompts/sprint-wrap-up-pilot.md) and dependency paths with Chai maintainers in the private onboarding thread. Configure and test **Run Now** in the authorised private test channel first. Verify that the task loads all seven files at the same revision, passes the review and draft gate, and delivers the full inline report.

For recurring delivery, verify that Chai can bind Jira's Sprint completed event to the task. The trigger needs to supply the Jira site, origin board ID, sprint ID and name, start and actual closure. Test that binding privately. A calendar can prompt a check for closure, and Jira must establish the actual close.

Configure the destination and report thread in the Chai task. Preview inputs stay private. Test replay of the same site, board and sprint and verify that it produces at most one report. Verify that unfinished review, failed validation or failed delivery produces a visible private alert and preserves retrievable progress when supported. Enable delivery after the trigger, destination and failure checks pass.

## Tests

```bash
python3 -B -m unittest discover -s .chai/sprint-wrapup/tests -v
```

Test data is fictional. Use private storage for runtime values, source evidence and checkpoints.
