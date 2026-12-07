# Sprint wrap-up pilot

Rules version: pilot-v3.6.

A manual private sprint wrap-up with five retrospective sections, project/topic groups, direct citations and a short material-coverage note. The accepted retro block format is retained. The project index and detailed audit appendix are off by default.

Source: [openshift-eng/oape-ai-e2e](https://github.com/openshift-eng/oape-ai-e2e). Repository entrypoint: `.chai/sprint-wrapup/prompts/sprint-wrap-up-pilot.md`.

## Completion before presentation

Minimum inputs are collection prerequisites only; they do not complete accessible work in the queue. A completed report requires the offline controller's ready decision with may_render_report=true.

The controller validates real sprint-page receipts, advances by returned row count, balances batches across projects and phases, counts missing review rows as Not started, and requires terminal states to have evidence and no accessible remaining reads. It also binds the final gate to the exact draft validated by the citation checker.

Neither helper calls APIs, reads/writes files, publishes, extends the host runtime or provisions missing tools. Chai must execute the next source reads through its exposed authenticated integrations. A fresh DM tests that persona's capabilities; it does not prove another channel's deployment.

## Pinned package

Load the entrypoint and all referenced files at the same exact commit:

- [config.json](config.json)
- [analysis-rules.md](analysis-rules.md)
- [report-template.md](report-template.md)
- [scripts/run_control.py](scripts/run_control.py)
- [scripts/validate_report.py](scripts/validate_report.py)

In an existing approved Python analysis runtime:

```python
namespace = {"__name__": "sprint_wrapup_pilot"}
exec(controller_source, namespace)
exec(validator_source, namespace)
selection = namespace["inspect_sprint_pages"](board_id, raw_sprint_pages)
decision = namespace["plan_run"](manifest)
# Execute the returned authenticated reads outside the Python sandbox.
# Update/checkpoint the manifest after each batch; call plan_run again.
coverage = namespace["validate_report"](outcome_ledger, report_text)
decision = namespace["plan_run"](manifest, report_text, coverage)
```

The docstrings define the input schemas. Feed original tool records/result references rather than manually reconstructed pages. The controller returns actions; the executor must keep following them, and may emit a completed report only when may_render_report is true. A fake or merely narrated execution result is not validation.

## Private inputs and audience

Provide jiraSite, boardId, sourceChannel and outputChannel privately for the run or through an actually deployed authorised private configuration. These are workflow input names, not native Chai YAML fields or access grants. The [runtime example](runtime.example.json) contains null placeholders.

Keep real values, checkpoints, evidence and reports out of Git. An ignored runtime.local.json is not delivered to Chai. Use the current authorised private conversation; the output channel is later delivery intent only. Do not publish, schedule, modify source systems or save settings. An appendix labelled Private does not change host access controls.

## Verify pagination first

Use the exposed authenticated closed-sprint operation with state=closed, startAt and maxResults. Preserve response startAt/values and terminal isLast/total, or a successful explicit empty offset page. A request for 100 can return a server-capped page of 50; the next offset is based on the returned rows.

A flattened listing without page controls/receipts cannot prove completeness. The default full run stops at preflight with a precise integration gap instead of collecting a long partial report. Required source contract: authenticated GET /rest/agile/1.0/board/{boardId}/sprint or an exposed equivalent retaining those controls and receipts. No new credential flow or grant is inferred by that requirement.

Verified selection also needs origin-board and actual start/completion metadata for eligible candidates. Exclude foreign origins and rank actual completion instants, not sprint IDs/names. Never fabricate missing metadata or reuse another run's proof. Explicit provisional/debug previews are separate from a completed fresh-run test.

## Finish the queue efficiently

Prefer supported bulk issue context and full comment bodies, then page only missing comments. Zero-comment fields may omit the comments array. Do not reread a complete bulk thread issue by issue.

Run breadth first: context/comments/links across projects, primary source event metadata, then required claim-specific CI/review/doc evidence. Cache shared PR/MR and dated run/revision records. Keep remote/development and older comment URLs as discovery leads; verify the primary event's own date. A merged proposal is a milestone, not proof of implementation or shipment.

Checkpoint after every batch using actual supported private host storage. Missing review rows count as Not started. Pending rows list remaining_reads and next_phase=context/events/claims. Reviewed/Limited rows need evidence_refs and no remaining accessible reads. Limited also needs the actual unavailable required source. The default batch size remains 15.

Call plan_run after every batch. More work means more work, even if a readable draft is already possible. A genuine host tool budget, deadline or provider failure needs a reason and observed evidence reference and yields a collection checkpoint with its resume action. Do not invent a runtime limit or quietly stop after selected projects. Automatic multi-invocation continuation needs host support and is not assumed.

## Report and gates

Keep every substantive verified eligible outcome in its proper retro section. Positive proposal/design/implementation/release milestones belong in What went well. There are no hard report/action count ceilings. Use concise project/topic groups and preserve all citations; a roundup, Lesson or appendix mention cannot replace the required section.

Set outcome-ledger collection_complete from the controller. Required unavailable sources keep it false, but once every accessible read is finished the run may return complete_with_source_limits. Keep those limits visible instead of describing the accessible review as unfinished.

The section validator checks known-record placement, not upstream discovery or semantic truth. Incomplete input stays Partial; missing known outcomes must be repaired. Its report fingerprint prevents an old validation receipt from approving an edited draft.

Normal output is summary + five retro blocks + short material-coverage note. No project roundup or long appendix by default. A blocked/incomplete run returns a compact checkpoint/integration diagnostic instead of a completed-looking partial wrap-up. Explicit format-only or unfinished debug requests do not pass the fresh-run completion test.

## Local validation and host limits

`python3 -B -m unittest discover -s .chai/sprint-wrapup/tests -v`

Tests use fictional records for capped pages, terminal receipts, offset conflicts, unfinished work, state evidence, actual stop receipts, exact-draft validation and section coverage. Live operation through this session's Jira MCP does not establish that Chai exposes the same capability; the fresh-chat preflight must confirm that separately.

Use the open PR URL, exact head SHA and entrypoint for the manual pilot. Chai support confirmed that a merge is not required for this manual test. Keep the PR draft and unmerged. Production registration, channel delivery, recurring schedules and durable cross-run recovery remain separate validation.
