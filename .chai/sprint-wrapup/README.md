# Sprint wrap-up pilot

Rules version: pilot-v3.8.2.

A private, read-only sprint wrap-up with five retrospective sections, project/topic groups, direct citations and a short source-limit note. The accepted report format is retained; the roundup and long audit appendix are off by default.

Repository entrypoint: `.chai/sprint-wrapup/prompts/sprint-wrap-up-pilot.md`. Load the four core workflow files and three helpers at one exact reviewed commit. Private inputs and evidence never belong in Git.

## Hosted Chai collection

The hosted collector uses Chai's authenticated Jira reads and passes original
saved responses to Python for parsing, private checkpoints and progress. It needs
no Jira credentials in the worker. It supports explicitly user-selected sprints,
all-seen exclusions, comment paging and full remote-link sections. See
[CHAI_COLLECTOR.md](CHAI_COLLECTOR.md) and
[prompts/chai-collection-pilot.md](prompts/chai-collection-pilot.md) for the
coordinator contract and interrupted-collection test.

The hosted test established inventory exclusion termination and disk/request-ID
recovery, numbered-comment paging and real mid-pagination continuation. The
observed continuation footer is excluded from parsed comments; a narrow offline
repair updates accepted v1.1 caches without changing raw sources or progress.
That footer repair still needs its hosted verification. Existing handoff tests
established the transport/storage mechanism, not every parser layout. Latest
closed-sprint selection remains dependent on native page proof. Analysis and
report formatting are unchanged.

## Standalone Jira collector

The local collector owns authenticated Jira reads, native pagination, bounded retries and private SQLite progress outside Chai. It exports evidence packs for analysis; it does not invoke Chai or fetch linked PR/CI/Slack contents yet. See [COLLECTOR.md](COLLECTOR.md) for authentication, local smoke tests, resume behavior and output scope.

## Two explicit selection modes

- `latest-closed` (default): requires actual authenticated closed-sprint pages, terminal proof, origin-board metadata and ranking by actual completion. Missing native page capability stays a precise integration gap.
- `user-selected`: the user supplies a closed sprint's ID/name, board, start, actual completion and input reference. `inspect_selection` returns `user_selected`, not verified latest selection. No closed-sprint listing is needed. The report is labelled “User-selected historical sprint”. This mode supports controlled pilots and historical backfills; it does not weaken latest-closed proof.

Both modes require complete visible inventory and finished accessible review. Current sprint membership is not reconstructed historical membership; issue counts are not delivery totals.

## Resume an existing private checkpoint

`scripts/resume_checkpoint.py` supports the bounded diagnostic checkpoint-v1 and its own canonical `sprint-wrapup-checkpoint-v1` exports in user-selected mode. It performs no I/O and grants no source access.

Open the inventory/checkpoint attachments in the current conversation. Project the inventory into the helper's documented schema with Python using the actual file fields. Preserve every executed query and returned key list, with a source reference or actual response text. Field names in the original download need not match the projection. Do not invent missing receipts.

The inventory projection contains:
- `jira_site`, `board_id`, `sprint_id`.
- `issues`: unique `key` and matching `project`; numeric `id` may be absent or null.
- `receipts`: `jql`, actual returned `keys`, boolean `success`, and `source_ref` and/or `response_text`.

The importer validates base sprint scope, ASC ordering, unique returned rows and either cumulative all-seen key exclusions through an evidenced empty query, or native cursor continuity through an explicit terminal page. Native collector inventories set pagination=native-cursor; older inventories default to key-exclusions. It reconciles every inventory row and rejects checkpoint identities/reviews outside that inventory. Existing completed/source-limited reviews are retained; newly discovered inventory rows become Not started. Counts are derived from records, never forced to an expected total.

Example call in the approved analysis runtime after loading all helpers:

```python
prepared = prepare_resume(
    inventory_projection, opened_checkpoint,
    selection_ref=current_authorised_input_ref,
    inventory_ref=opened_inventory_ref,
    checkpoint_ref=opened_checkpoint_ref,
    workflow_commit=exact_loaded_commit,
)
# If status == "invalid", inspect errors; do not treat failed mapping as completion.
manifest, ledger = prepared["manifest"], prepared["ledger"]
decision = plan_run(manifest)
```

An old source workflow pin is migration provenance, not an error. The current loaded pin governs the new run. There is no recoveryOpen marker requirement.

Reviewed diagnostic rows sometimes retain advisory caveats in source_gaps. These remain visible as advisory_limits; required gaps on Limited rows remain source_gaps. This preserves the checkpoint's declared bounded assessment, not an independent verification of its claims. Reopen an affected review if retained evidence contradicts that assessment.

Outcome aliases keep their original kinds/details and source associations. Ambiguous kinds such as a generic validation result or documented options require an evidence-based classification; `apply_classifications` records the kind and reason. Unknown eligible outcomes stay queued, never silently dropped. Out-of-window/test-only context is archived, and the original diagnostic artifact is preserved. Stale progress prose is not an issue's active review state.

`export_checkpoint(prepared)` produces JSON data after each batch. The host must actually save/reopen a private artifact. Canonical imports preserve new progress, classifications and provenance, without recursively embedding every previous export; an old runtime stop is retained as history and cleared for the new invocation. Downloadable files demonstrate manual handoff, not scheduled persistence.

Native latest-closed runs continue to checkpoint their original manifest/page proof through supported host storage.

## Complete the queue and validate the report

`run_control.py` balances batches across projects and context/events/claims. Pending/Not started issues return more work. Unclassified imported findings block the final report. A real host stop needs kind, reason and evidence_ref; helpers cannot extend Chai's runtime or add missing tools.

Prefer bulk reads, reuse full returned comments, cache shared primary metadata and inspect only claim-specific histories/CI/artifacts. Screen older links as leads and use event timestamps for eligibility. Finish accessible discovery even for issues that yield no finding.

Once accessible review finishes, run `validate_report(ledger, report_text)` and pass the actual fingerprinted result to `plan_run`. The final report requires `may_render_report=true`. Missing required sources can produce complete_with_source_limits, with an accurate short coverage note. The validator checks known citations/sections, not discovery completeness or source truth.

## Private configuration and boundaries

`runtime.example.json` contains placeholders, not a native Chai deployment schema. The source channel supplies discussion evidence when accessible; the future output channel is delivery intent. Preview only in the current authorised private context.

No source-system writes, channel publication, schedules or saved private settings are part of this pilot. Production Run Now registration and unattended state/trigger support are separate host configuration work.

## Validation

Run the standard-library tests:

```bash
python3 -B -m unittest discover -s .chai/sprint-wrapup/tests -v
```

Committed test records are fictional. Test private real checkpoints locally without adding them or runtime identifiers to the repository.
