# Hosted Chai collector

The hosted path uses **Chai's existing authenticated Jira integration** for reads.
Python has no network client, API token, browser session or tool credential. It
plans requests, validates the original rendered responses and owns private disk
checkpoints. The optional standalone REST collector is documented in COLLECTOR.md.

Entrypoint: [prompts/chai-collection-pilot.md](prompts/chai-collection-pilot.md).
Load that prompt, this guide and scripts/chai_collect.py at one exact commit.
Rules: pilot-v3.8.2. Transport/checkpoint version: chai-collector-v1.2.

## Supported scope

- An explicitly user-selected closed sprint, supplied board and dated window.
  No board sprint listing or latest-sprint ranking is attempted.
- All currently visible sprint-associated issues across projects and statuses,
  using cumulative all-seen key exclusions and a real successful empty query.
- Full exposed issue context, full supported comment pages oldest first, and
  remote links from a complete unfiltered issue response.
- Original source payloads, SHA-256 hashes, request IDs and private progress.
- Analysis packs and a seed compatible with resume_checkpoint.py/run_control.py.

Collection does not review an issue or establish any PR merge, CI result,
shipment, historical membership or status at closure. Linked URLs are discovery
leads. PR/MR/CI/discussion evidence still follows the existing analysis rules.

Latest-closed native-page selection is a separate capability. The hosted path
does not manufacture REST metadata from formatted text or silently change
selection mode. Explicit inputs do not independently verify board ownership.

## Host contract

The coordinator needs its existing authenticated Jira reads, access to original
stored results (or lossless compaction), trusted source loading at a pinned SHA,
and an approved private writable workspace. These were feasibility-tested on the
test persona for basic listings, issue details, comment pages and remote links.
Those tests do not certify this new implementation's live parser compatibility.

The worker receives original saved-result VALUES, not a model-written summary.
Keep an explicit request-ID -> result-ID/compact-entry mapping. Use the actual
operation equivalent if tool names or argument names differ. Do not invent a
raw REST page, token or tool result. The Python operation names below are logical
operations, not a claim that the host exposes tools with those exact names.

- inventory: execute args.jql with max_results. Preserve every default listing
  block. Do not add project/status filters or substitute key-range paging.
- details: read the complete unfiltered issue response for issue_key.
- comments: read that issue's page at offset, limit, oldest-first.
- remote_links: obtain the complete unfiltered issue response with its full
  Remote Links section or explicit no-links result. Reuse the detail read when
  it already satisfies this task. A fixed excerpt cannot establish completeness.

A get-issue response's recent comment preview is not all comments. A missing
Remote Links section is unknown, not an empty link list. An unavailable required
operation can be recorded as a source limit; an unrecognised response format is
a parser gap, not evidence that the underlying source is inaccessible.

## API in the hosted Python process

Load the trusted module using the host's approved source loader, or save the
original pinned source in the private workspace and import it with importlib.
Do not fetch network data from the module. Below, c is the loaded module.

Initialise once, with actual private runtime inputs:

    c.start(
        STATE,
        jira_site=actual_site,
        board_id=actual_board,
        selected_sprint={
            "id": actual_sprint_id, "name": actual_sprint_name, "state": "closed",
            "originBoardId": supplied_board,
            "startDate": supplied_start, "completeDate": supplied_actual_close,
        },
        selection_ref=current_authorised_request_reference,
        workflow_commit=exact_loaded_commit,
        page_size=50,
        comment_page_size=20,
    )

STATE is an absolute private directory outside the repository. Use a unique
directory for a new snapshot. Repeating start with identical inputs is harmless;
different inputs or pins are rejected. For resume call verify/status/step; do
not start a new snapshot or reset the directory.

One coordinator cycle:

    out = c.step(STATE, limit=4)
    # Host executes each of out["requests"] using its existing integration.
    # Original values are loaded programmatically from their real saved results.
    for request in out["requests"]:
        c.ingest(
            STATE, request["id"], original_result_value_for_this_request,
            source_ref=actual_result_id_or_compact_id_and_entry,
        )

Never construct the source value by retyping the visible answer. Payload may be
original text or a result-only envelope; its original representation is retained.
A successful empty search may have no result ID: use the host's supported
compaction of that actual response, retaining the exact sent JQL.

If the tool reports an actual failure, pass its original response and an observed
failure={"kind": KIND, "reason": REASON}. Kinds:
- transient: bounded retry, then failed with progress retained.
- unavailable: a specific required source cannot be read; source-limited, while
  other issues continue. An inventory failure cannot become a complete inventory.
- authentication: stop new requests and report the observed authentication gap.

Do not label a parser mismatch or unattempted read as unavailable. Errors are
never empty sources. The parser allows two attempts for an invalid response and
retains both original answers and diagnostics. It does not retry indefinitely.

step creates at most the requested number of outstanding reads. Accepted reads
are never reissued. An issued but unanswered read is returned with the SAME
request ID after interruption. Deliver its retained original answer if available;
if an interrupted host lost the answer, repeating that uncommitted read is safe.
Replaying identical data is idempotent; answering the same ID differently fails.

## Rendered response validation

The adapter handles the documented Chai-style issue blocks, full issue sections,
and rendered oldest-first comment ranges. It validates listing counts and
Type/Status lines; exact-query empty results; issue identity; section boundaries;
comment range when exposed, total, IDs, timestamps, order and continuation; duplicate IDs and
changed totals. Full rendered comment blocks are retained without rewriting
bodies. Remote-link source lines preserve titles and URLs separately from parents.

No parser can prove upstream fields that the integration did not return. Renderer
notices, ambiguous sections or unknown layouts remain explicit gaps with original
sources saved. Do not edit pinned code or fabricate receipts to make a live test
pass. Report a minimal redacted header/layout example when compatibility fails.

## Interrupted collection and recovery

For a bounded two-issue smoke test AFTER completing the full inventory:

    c.step(STATE, limit=2, issue_keys=actual_two_inventory_keys)

The subset must be inside the retrieved inventory. It only limits evidence work;
it does not reduce the sprint inventory or claim a full-sprint collection.

Use comment_page_size=2 at start to exercise multi-page comments. Save one
non-final page, then end that hosted execution before fetching its next offset.
Keep at least one emitted request unanswered to test outstanding-ID recovery.

In a separate execution with a fresh Python process, reload the SAME pinned
module and use the SAME private directory:

    before = c.verify(STATE)  # reads disk only; no old result handles
    progress = c.status(STATE)
    out = c.step(STATE, limit=2, issue_keys=actual_two_inventory_keys)

verify rehashes saved sources and reparses accepted responses from disk. It
returns checkpoint and evidence hashes, counts and path. Compare the evidence
digest and run ID before/after reopening. Calling step saves planning changes,
so checkpoint.json's hash can legitimately change AFTER planning the next reads.

An outstanding request is resumed with its saved ID; accepted comment offsets
are skipped. Finish only the requested subset for this smoke test. Report focused
and global counts separately. Global pending work outside the subset is expected
and must remain visible. No retrospective is produced by this test.

Disk persistence has been observed across executions/pods within a thread's
workspace. It does not prove new-thread access or scheduled-run workspace
ownership. New-thread recovery needs access to the whole private directory or
an approved private transfer of checkpoint AND payload files. Result IDs are
conversation-scoped; raw files make disk recovery independent of old result IDs.

## Files and exports

checkpoint.json is atomically replaced after each transition. Original payloads
are content-addressed under payloads/. Task counts include individual comment pages, not only issues.
Raw private data stays outside Git;
directories are 0700, files 0600. A nonblocking file lock prevents simultaneous
writers. Retain the whole directory, not checkpoint.json alone.

    c.status(STATE)
    c.verify(STATE)
    c.export_analysis(STATE, batch_size=15)

Exports require terminal inventory proof, but can expose partial source
collection accurately. They include inventory.json, bundle.json, balanced
analysis-batch-NNN.json and analysis-seed.json. The seed starts every issue at
Not started; collection completion never promotes analysis review states.
Use prepare_resume with inventory and seed to start analysis, then persist
subsequent analysis separately using export_checkpoint. Do not overwrite
in-progress analysis with a newly exported seed.

Partial exports must retain pending tasks and source gaps. Full comment/remote
payload files remain necessary; bundle.json references them. No automatic
checkpoint upload, channel delivery, schedule or cross-thread recovery is implied.
Keep customer identifiers and raw descriptions/comments out of public replies,
repositories and download artifacts unless an approved private sharing route is
established.

## Local verification

All fixtures are fictional and network-free:

    python3 -B -m unittest discover -s .chai/sprint-wrapup/tests -q

Tests cover all-seen exclusions, exact terminal replies, request/result binding,
bounded retries, mismatched issues, count drift, duplicate comment IDs, original
payload hashes, private permissions, idempotency, separate-process recovery,
mid-comment-page resume and compatibility with the existing analysis controller.
The fresh hosted interruption/resume test remains necessary after this change.

## Compatible parser upgrades and saved-response reuse

Collector v1.1 recognises Chai's numbered records:
"1. (comment id <id>, <timestamp>, <author>) <body>".
Only the primary issue identity is checked; parent/linked keys remain ordinary
context. Paging metadata comes from the Comments summary, not the description.

When a displayed range is absent, advance from the requested offset by the
actual returned count. This is explicitly derived continuation. Fixed totals,
returned-count limits, distinct IDs, order and terminal count reconciliation
remain required. It is not native Jira pagination metadata.

For an existing v1 checkpoint rejected only by this parser mismatch, load the
new pinned module in the SAME private workspace, then:

    before = c.verify(STATE)
    c.upgrade_checkpoint(
        STATE,
        from_commit=original_checkpoint_workflow_commit,
        workflow_commit=exact_new_loaded_commit,
    )

The upgrade verifies retained sources and accepted parse results, writes a
private backup, records both pins/version/hash provenance and preserves run ID,
scope, request IDs, inventory and raw payloads. It never resets progress.
Use verify/status to inspect an older checkpoint; new step/ingest operations
require the explicit upgrade when the saved collector version differs.

An issued retry can reuse the original rejected response from disk:

    c.reuse_saved(
        STATE,
        source_request_id=actual_original_rejected_request_id,
        request_id=actual_matching_outstanding_retry_id,
    )

Both IDs must come from the actual checkpoint. The operation and all arguments
(including issue, offset and page size) must match, and the saved payload hash
must verify. A tool-level failure cannot be relabelled as successful data.
The original rejection remains unchanged; the retry records reused_from and the
source timestamp. No new Jira call or old result-reference reload is performed.

Inspect ingestion before continuing. If it still rejects the payload, retain
the precise gap rather than resetting attempts or fabricating pagination.
After a compatible upgrade, checkpoint.json's hash changes intentionally;
the source evidence digest must remain unchanged until genuinely new data is
collected. A different source layout can require another reviewed adapter fix.

## Repair accepted v1.1 comment caches

Collector v1.2 removes the observed final renderer line:

    <remaining> newer comments not shown. Next page: comment_offset=<next>, comment_order="oldest" (comment_limit up to 20).

It must be unindented, separated by exactly one empty line, and at the end of the
response. Remaining count, next offset and order must agree with the page.
Quoted, indented and nonfinal examples remain authored content. Original source
files retain the footer; only the parsed comment block excludes it.

For a checkpoint whose accepted v1.1 pages already include this footer, load the
new pinned module in the SAME private workspace and call:

    receipt = c.repair_comment_footers(
        STATE,
        from_commit=actual_old_workflow_commit,
        workflow_commit=exact_new_loaded_commit,
    )
    checked = c.verify(STATE)

Use this repair before the new parser's ordinary verify/upgrade path: ordinary
verification intentionally rejects an old cached parse that differs from the
corrected parser. The repair verifies ALL original payload hashes and existing
cached-parse fingerprints itself. Each accepted response is reparsed from disk.
Only an exact removal of a validated renderer suffix from the last comment is
allowed; any other content/metadata change aborts before a checkpoint is written.

The repair saves a byte-identical private backup, records both pins and the
changed parse fingerprints, and preserves run ID, inventory, request IDs, source
bytes, task states and collection progress. The returned repaired_request_ids
identify the actual affected pages. Raw source hashes/evidence digest remain
unchanged; checkpoint and affected parsed-record hashes change intentionally.

Reopen the same directory and pinned module in a separate Python process and
call verify again. Repeating repair_comment_footers with the same pins is
idempotent. No Jira requests, old result-reference loads, reinitialisation or
collection reruns are required. If the expected private workspace is unavailable,
report that concrete gap instead of reconstructing it from chat.
