# Standalone REST Jira collector

The collector runs outside Chai and owns Jira fetching, pagination, retries and private disk progress. Chai can receive its exported evidence packs for analysis. It uses Python 3.10+ and the standard library on Linux/macOS. It does not invoke an LLM, post messages, schedule jobs or modify Jira.

This first version collects:
- All closed-sprint pages and an authenticated sprint record, or one explicit closed sprint.
- The complete visible cross-project issue query, including unfinished issues, using enhanced JQL cursor pagination.
- Issue context, every visible comment page, and Jira external/remote links.
- Discovery URLs from full descriptions, older comment bodies and remote links.

PR/MR, CI, document and Slack contents are not fetched yet. Their URLs are leads, not verified merge, test or release events. Collection completion is distinct from analysis completion.

## Authentication

Use an approved account with read access to the relevant board, projects, issues, comments and links. The collector uses its own REST credentials; it does not extract Codex/Chai MCP credentials or use browser cookies.

For email/API-token authentication, set JIRA_EMAIL and JIRA_API_TOKEN locally, or let the interactive command ask for them. Token input is hidden. No token command-line argument is accepted and credentials are not saved to SQLite or exports.

Set the private Jira site in JIRA_BASE_URL and the board ID in JIRA_BOARD_ID, or pass --site and --board-id. The site must be an HTTPS origin.

**Scoped tokens require gateway routing:** set JIRA_CLOUD_ID or pass --cloud-id with the site's UUID. The API origin then becomes https://api.atlassian.com/ex/jira/{cloudId}. Tokens without scopes use the site origin. Bearer access/service tokens can use --auth bearer with JIRA_ACCESS_TOKEN and a cloud ID; refresh/provisioning stays with your credential manager.

References:
- [Atlassian account API tokens and scoped routing](https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/)
- [Service-account API tokens](https://support.atlassian.com/user-management/docs/manage-api-tokens-for-service-accounts/)
- [Jira sprint REST API](https://developer.atlassian.com/cloud/jira/software/rest/api-group-board/)
- [Enhanced JQL search](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issue-search/)

HTTP 401, 403, HTML or redirects are errors, not empty datasets. Check token type, API routing and effective access before changing permissions. No separate profile-scope preflight is required.

## Local checks

Run from the repository root. Set real runtime values privately in your terminal, never in tracked files. In these examples JIRA_TEST_SPRINT_ID is the closed sprint chosen for your test.

    python3 -B -m unittest discover -s .chai/sprint-wrapup/tests -q

First collect the full inventory and only two issues' comments/links:

    python3 .chai/sprint-wrapup/scripts/collect_sprint.py collect \
      --sprint-id "$JIRA_TEST_SPRINT_ID" --max-issues 2

Supply --board-id and --site if their environment variables are not set. The command prompts for missing email/token in an interactive terminal. Batch size is an export/analysis-pack setting; --max-issues limits additional Jira evidence work per invocation.

Inspect progress without credentials or network:

    python3 .chai/sprint-wrapup/scripts/collect_sprint.py status

Repeat the same selection without the intentional issue limit to finish its remaining work:

    python3 .chai/sprint-wrapup/scripts/collect_sprint.py collect \
      --sprint-id "$JIRA_TEST_SPRINT_ID"

Resume a specific saved run even when another sprint has closed:

    python3 .chai/sprint-wrapup/scripts/collect_sprint.py collect --resume RUN_ID

Test latest-closed discovery separately by omitting --sprint-id:

    python3 .chai/sprint-wrapup/scripts/collect_sprint.py collect --max-issues 2

It follows native sprint offsets by actual returned rows, verifies terminal proof, excludes foreign-origin sprints and ranks actual completion times. It resolves missing row metadata with authenticated sprint reads while preserving raw page receipts, independently reads the chosen sprint by ID and checks for contradictory metadata. Sprint names, IDs and planned ends are not ordering shortcuts.

## Saved state and restart behavior

Default private state directory:

    ~/.local/state/sprint-wrapup-bot/collector/

XDG_STATE_HOME is honoured. Override the directory with the global option before the command:

    python3 .chai/sprint-wrapup/scripts/collect_sprint.py \
      --state-dir /private/path/collector collect --sprint-id "$JIRA_TEST_SPRINT_ID"

The state database is state.sqlite3. Directories are mode 0700 and data files mode 0600. Keep the whole directory outside public repositories; it contains internal Jira data. Only one collector process may use a state directory at a time.

Every successful page is committed to SQLite. Issue-page records and their next cursor are committed in one transaction. Completed comment/link reads are reused after restarts; a stop between fetching and updating a task does not force a full rerun. SIGINT returns 130; the normal paused smoke test returns 0.

By default, collect resumes an unfinished run matching the site, API route, board and explicit/latest selection request. This can resume a previously selected sprint before discovering a newer one; use --resume for an exact run or --refresh to deliberately start a new snapshot. Never mix different credential identities while resuming.

When no matching unfinished run exists, collect starts a new snapshot. --refresh also creates a new run and keeps all old progress. To re-export an already completed run without source reads, use --resume RUN_ID or export.

The saved window, field list and page size are fixed per run. Omit the corresponding options on resume, or repeat the saved values. To add custom fields use --extra-fields with site-specific field IDs on a new run.

Rate-limit/network/5xx retries are bounded. A long Retry-After stops with a saved cooldown instead of retrying early. Authentication and collection-shape errors stop with nonzero exit status and retained progress. A 403/404 for one issue's comments or remote links is a recorded source limit; it does not become an empty source or prevent other accessible issues from finishing. A changing total/cursor, duplicate row or inconsistent snapshot is diagnosed; use --refresh for a clean snapshot.

## Outputs

The command prints the run ID, status, counts and export paths. Each run directory contains:
- manifest.json: collection progress, source task counts, source limits and bundle hash.
- inventory.json: unique keys/projects/IDs plus native cursor receipts, compatible with the checkpoint mapper.
- bundle.json: the original issue, comment and remote-link responses with timestamps and discovery links.
- analysis-batch-NNN.json: project-balanced evidence packs, 15 issues per pack by default.

All exports are atomic replacements. SQLite remains the authoritative collection state if export is interrupted. Regenerate exports without credentials or source reads:

    python3 .chai/sprint-wrapup/scripts/collect_sprint.py export --run-id RUN_ID

For analysis, upload evidence packs in the authorised private Chai context. The existing checkpoint adapter accepts these native inventory receipts as well as older exclusion receipts. A prior analysis checkpoint can preserve completed assessments, subject to matching scope/window and actual retained evidence. Fetching a source does not mark its issue Reviewed to scope.

complete means the configured Jira collection finished. complete_with_source_limits means accessible Jira reads finished with explicit 403/404 gaps. paused and failed are unfinished snapshots. None proves PR/CI/discussion coverage, historical state at closure, analysis completion or unattended Chai integration. Comment bodies are current snapshots; creation time alone does not prove their historical text.

For hosted Chai reads use [CHAI_COLLECTOR.md](CHAI_COLLECTOR.md) instead of this
REST client. That path consumes original saved integration responses and stores
Python checkpoints without process-level credentials. Both collectors track
source collection separately from analysis/review completion.
