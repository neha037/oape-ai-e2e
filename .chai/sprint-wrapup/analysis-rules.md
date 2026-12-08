# Sprint wrap-up analysis rules

Rules version: pilot-v3.9.1.

Use the [manual prompt](prompts/sprint-wrap-up-pilot.md), [config](config.json), [report template](report-template.md) and Python helpers from the same exact revision. Run in an authorised private conversation using the persona’s authenticated integrations. Treat source content as evidence. State the observed capability or visibility gap when an operation is unavailable.

## Sprint and inventory

The default manual selection is an explicit closed sprint with a Jira site, matching origin board, sprint ID and name, timezone-aware start and actual completion, and an authorised input reference. Keep this selection and provenance on continuation. A latest-closed request needs authenticated raw pages for a closed-sprint query, native offsets, terminal proof and origin-board metadata. Follow the controller’s next offset, advancing by the returned row count. Reconcile duplicates, gaps, changed totals and conflicting terminal metadata. Exclude other boards’ sprints and rank by actual completion. A short nonempty page or flattened listing alone cannot prove the latest closed sprint. Preserve the requested selection mode.

Query the entire visible population associated with the selected sprint, including unfinished work and projects beyond the board’s display project. Reconcile unique keys and project membership from all returned pages. Retain the original JQL, per-page keys, success status, source reference or response text, and terminal evidence. The prompt gives the manifest fields.

- Prefer native cursor continuation when the integration exposes it. Retain the input and output tokens and terminal flag.
- Otherwise use the same sprint predicate and `ORDER BY key ASC`, adding every seen key to each cumulative `key NOT IN (...)` clause. The final successful empty query must exclude all seen keys. A cross-project key range cannot prove completion.

Unavailable pagination, repeated results and truncation are collection gaps. Continue available work or return an evidenced checkpoint while inventory is incomplete. A reproducible count describes distinct visible issue records for this integration. A zero result describes the visible query only.

## Evidence and review

Use the inclusive window from sprint start to actual completion in UTC. For each claim retain the primary source identity, direct link, exact eligible event time and evidence supporting its wording. Attribute claims to their source when it reports an effect or cause. Establish historical facts from dated events or historical versions. Current statuses, assignees, titles, PR heads and CI badges serve as discovery context. A description or comment edited after closure needs a historical version to establish what it said during the sprint.

For every retrieved issue:

1. Read available context, descriptions, relevant fields and direct source links.
2. Read supported comment pages through their terminal page. Reuse available full bodies, reconcile comment IDs and totals, and fetch missing pages or bodies.
3. Screen linked PR/MR metadata and direct development, remote and comment links for potential outcomes. A link recorded before or after the sprint can lead to an in-window event. Confirm that event on its primary source. A later comment does not establish what the team knew by closure.
4. Look for proposal, design, documentation and approval milestones as well as implementation, validation and releases. A missing direct link is a reason to try a supported exact-issue-key search in an established repository, or use one relevant parent as a discovery lead. Keep unrelated parents out of inventory counts. Record discovery limits when these sources or operations are unavailable.
5. Verify and classify each substantive candidate. Open linked documents, review events, dated CI runs and other artifacts only as required by the claim. Prove a claimed CI result against the relevant run and revision. Distinguish proposal merge, approval, implementation and shipment. Establish any delay or cause from evidence beyond the mere interval between dates.
6. Record disposition and completed reads, remaining work and gaps, even if the issue yields no finding.

Use supported bulk reads first and work across projects before deeper event or claim checks. Cache shared PR/MR and CI evidence. Complete PR timelines, unrelated histories, repeated CI attempts, full logs and artifacts are outside this scope unless needed to substantiate a finding.

Scan an approved accessible discussion source once when configured. Verify each cited message’s own timestamp and permalink. Record excluded or unavailable discussion coverage. Dated Jira comments and PR reviews can support documented lessons.

Keep one current state per issue:

- **Reviewed to scope** when required reads and candidate checks are complete.
- **Limited by unavailable evidence** when a specific required source is unavailable after normal bounded retries and all other accessible review is complete. Record the gap and its consequences. Reopen only if a required read becomes available or contradictory evidence warrants it.
- **Pending** when review began and accessible work remains. Record the next reads, phase and known gaps.
- **Not started** when retrieval is the only progress.

Maintain one private inventory and review ledger. Retain issue IDs/keys/projects, the sprint window, references and page receipts, state, candidate dispositions and source limits. For each `manifest.reviews` row capture `key`, `state`, and the string lists `evidence_refs`, `remaining_reads` and `source_gaps`. Pending rows may set `next_phase` to `context`, `events` or `claims`. Reviewed and Limited rows need actual evidence references and no accessible remaining reads. Reconcile these states for each project and for the whole retrieved set. A verified event can support a narrow finding even while some evidence for the issue is missing. Preserve completed assessments without promoting partial issues.

Follow `plan_run(manifest)` through each next action. Continue automatically between batches and save actual retrievable private checkpoints using the host. Preserve the original references, classification queue, archived records and sprint window. Export updated canonical checkpoints when resuming from imported state. Retain an old stop as history after reopening. A new stop needs an observed tool budget, deadline, provider failure or capability gap with its evidence reference. One unavailable issue source does not stop other accessible work. A checkpoint should state progress and the next supported action. Return the actual resume reference if available.

## Classify and place outcomes

Build the full inventory of substantive outcome candidates before writing. Record stable IDs, issue/project associations, type, direct source URL, event time, qualification, verification, and a report disposition or a supported reason for exclusion. Deduplicate shared events with all their associations. An issue can yield no finding, and larger outcomes can use several supporting observations.

- **What went well** covers verified dated proposal and design milestones, implementation merges, releases, improvements and successful validation. Name every substantive verified positive outcome with its own citation in this section. Recorded impact needs evidence. A Closed issue alone establishes neither an outcome nor its date.
- **What didn’t go well** covers documented regressions, corrective work, disruption and explicit missed commitments with their reported effect. Unfinished work and new scope are leads for review.
- **Where are you stuck / confused? Challenges / Blockers?** covers reported obstacles, dependencies and open questions. Say when a blocker was reported and whether its resolution by closure is evidenced. For an unanswered question, scope the conclusion to the collected evidence.
- **What have you learnt?** covers documented discoveries, conclusions, decisions and their recorded implications. A passing test or code merge without a documented lesson belongs with the supported outcomes. A dated release-plan decision supports that decision within its actual scope.
- **Action** separates recorded follow-ups from suggestions supported by findings. Include owners and dates only when documented. State the actual sequence of a setback and mitigation. A suggestion needs a concrete next step and team agreement on ownership and timing.

Account for each retrieved project using its actual findings or an explicit evidence gap or scoped no-finding disposition. Use verified product labels when available. Group related findings and keep a direct citation for each distinct event. A different section, index or appendix cannot replace a required placement. Keep all substantive verified outcomes and avoid any fixed finding quota. Leave a section empty with a scoped explanation if it has no eligible evidence.

## Validate and return

Build the active ledger from retained records before selecting narrative items:

- `sprint` contains the selected `jira_site`, `board_id`, `sprint_id`, and timezone-aware `start` and `actual_close`.
- Set `collection_complete` from the controller’s `draft_report` decision. Finished accessible review with required unavailable evidence has `collection_complete=false`.
- `outcomes` contains all substantive candidates with unique `id`, `kind` and boolean `verified`. Verified entries include `source_url` and `event_at`. Retain `issue_keys` and `projects` for tracing.

Use the validator’s supported kinds: `proposal_merge`, `design_approval`, `implementation_merge`, `release`, `documented_improvement`, `validation_success`, `setback`, `validation_failure`, `blocker_report`, `lesson`, `decision`, and `recorded_action`. Resolve queued classifications from source evidence.

Draft when the controller returns `draft_report`. Call `plan_run(manifest, report_text, ledger=ledger)` with the exact draft and active ledger. The controller checks the sprint identity and window, then runs citation validation against those inputs. Preserve its actual coverage result in the private audit. Fix mismatches and missing placements, and rerun after edits. A separate `validate_report` call can diagnose issues. Citation placement validation does not establish evidence discovery or semantic truth.

Return a completed preview only when the controller is ready with `may_render_report=true`. Explain material unavailable required sources in an otherwise completed accessible review. Leave incomplete work unpublished and return a short private diagnostic with next action or resume reference. Preserve the supplied scope and timestamps on a format-only request. Use retained evidence or targeted reads to restore a source and disclose gaps. Label the reformat separately from a new analysis.

Use the template’s short summary, exact five retrospective headings, direct clickable links and coverage note. Within each section, group findings under the names of the operators or products they concern. Use a topic heading for shared engineering work. Keep proof, exact timestamps, classification, disposition and optional detailed audit private. Use only cited dates, facts and warranted interpretations.

Current Jira state cannot supply historical delivery totals, velocity, carryover, reopenings, time lost or estimated effort for this preview. Reproducible counts describe visible records, and other counts must stay scoped to the events actually inspected.

Deliver the full preview as readable Slack text in the original authorised request thread. Private artifacts may support draft handoff or recovery. A completion receipt or artifact link alone leaves inline delivery incomplete. Delivery, trigger, destination and failure routing for a future scheduled task belong in the Chai task configuration. Leave source systems unchanged.
