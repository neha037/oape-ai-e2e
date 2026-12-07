# Hosted Chai collection pilot

Rules: pilot-v3.8.2. Collector: chai-collector-v1.2.
This entrypoint collects sources and tests checkpoint recovery; it does not
generate a retrospective, select the latest sprint, or invoke the REST collector.

## Load the pinned implementation

Load this prompt, ../CHAI_COLLECTOR.md and ../scripts/chai_collect.py from the
SAME exact commit supplied in the current request. Use Chai's approved source
loader/download path and preserve the original trusted source. Do not replace
the pinned implementation with a handwritten script.

Save/import the module in the private workspace. In a fresh worker process load
that same pinned module again; do not depend on previous Python variables.
No script network calls or process-level Jira credentials are required.

Obtain the explicit closed-sprint ID/name, supplied board, timezone-aware start,
actual closure and authorised selection reference from the current request.
Call start as documented in CHAI_COLLECTOR.md. Use one private absolute STATE
directory outside any repository; save the actual path and run ID in this thread.

## Coordinator loop

1. Call step. Execute only its emitted logical Jira operations through your
   existing authenticated integration, with the supplied scope, order, offsets
   and page sizes. Use the documented operation equivalents; these are not
   assumed internal tool names.
2. Bind every executed call/result to its emitted request ID. Load original
   result values programmatically using supported stored references, lossless
   compaction or downloads. Do not reconstruct descriptions/comments into JSON.
3. Call ingest for each result. Preserve source references, errors and exact
   queries. A no-match listing may need compaction because it has no result ID.
4. Inspect actual ingestion/status. Continue independent accessible requests
   while they remain; an observed authentication failure stops new reads.
   Do not turn unknown formats or absent fields into zero results.
5. For interruption tests, follow the requested stop point. Persist partial work
   and outstanding IDs, end the execution, then reopen disk in a fresh process.
   Call verify before step and compare the saved evidence digest/run ID.
6. After resume, execute only unfinished requests in the requested scope.
   An already accepted result must not be fetched again. If an outstanding call
   had no committed answer, it can be executed with its saved request ID.
7. Return a compact receipt of inventory proof, offsets/IDs resumed, hash checks,
   focused/global task counts and real source/parser gaps. Preserve raw records
   privately. No body text or customer identifiers in the receipt.

## Resume after a parser fix

For an older compatible collector checkpoint, follow the explicit upgrade and
saved-response reuse section of ../CHAI_COLLECTOR.md. Verify disk first, preserve
a backup and both pins, and reuse a rejected response only for a matching
outstanding retry. Do not call start with changed pins or refetch accepted data.
A retry accepted from disk is a reused source, not a new Jira read.

For already ACCEPTED v1.1 comments containing renderer footers, use the separate
repair_comment_footers procedure in ../CHAI_COLLECTOR.md. It verifies raw sources
and old cache fingerprints, then permits only the exact known footer removal.
Call ordinary verify after that repair, then reopen in a fresh process. No Jira
reads or request replays are needed for accepted-cache cleanup.

## Selection and completion boundaries

Use user-selected mode for this pilot. Do not list board sprints, rank candidates,
request latest-page proof or invoke the analysis entrypoint. Inventory completion
uses cumulative exclusions through a real empty exact-query response. Discover
counts afresh; previous issue counts are not an acceptance condition.

A complete focused subset is not a complete sprint collection. Exporting sources
does not establish analysis completeness. Leave remaining tasks visible.
The accepted five retrospective sections/rules are unchanged for later analysis.

Only actual tool/provider limits justify an unplanned early stop; report the
saved state and precise reason. Do not ask for permission between batches.
Do not invent a capability test, source result, saved file or hash receipt.

## Boundary

Use existing approved access. No credentials requested/extracted, Jira or GitHub
changes, scheduling, settings changes or posts outside the current authorised
test thread. Keep checkpoints and payloads in private workspace storage.
