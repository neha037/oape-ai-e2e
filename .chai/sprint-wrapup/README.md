# Chai sprint wrap-up

Chai reads the issues and linked evidence for a closed sprint through approved
integrations. It prepares a private, five-section retrospective with dated
sources and a short coverage note. The Python helpers track review, reconcile
saved checkpoints, and validate the draft.

## Run a private preview

1. In the private channel served by Chai, ask for a sprint wrap-up using
   [the manual prompt](prompts/sprint-wrap-up-pilot.md) from the open PR or
   reviewed default branch. Give the exact commit SHA. Chai loads the config,
   rules, template and three helpers at that commit.
2. Supply the Jira site, board, closed sprint ID and name, start and actual
   completion with time zones. Chai can use the private request as the
   selection reference. Use [runtime.example.json](runtime.example.json) for
   field names. Supply a discussion channel only if the persona can read it.
3. Review the five sections and coverage note. Chai reconciles the visible
   issue inventory across projects and finishes accessible review before
   rendering. Review counts and material source limits are available in the
   private audit.

User-selected is the manual default. The optional latest-closed mode requires
native sprint pages with terminal proof and verified board ownership. The
current test persona can use the supplied closed-sprint window.

## Resume a private preview

If a run stops, resume in the same private thread from the saved checkpoint
reference. For a user-selected sprint, you can also attach the inventory and
checkpoint files in a new private thread. The
[checkpoint helper](scripts/resume_checkpoint.py) validates scope and inventory
receipts before restoring review. Latest-closed runs retain their native page
proof in the host checkpoint. A manual pilot finished after a same-thread
resume. Unattended recovery still needs a hosted test.

## Scheduling follow-up

After peer review and a default-branch merge, give the Chai maintainers the
merged SHA and [entrypoint path](prompts/sprint-wrap-up-pilot.md) for a private
**Run Now** test. For a recurring task, confirm an authoritative sprint-close
input with the origin board ID, sprint ID, start and actual completion. Verify
the destination permissions, one report per site/board/sprint, and a visible
failure alert when review or validation cannot finish. Enable recurring
delivery after those checks pass.

## Tests

```bash
python3 -B -m unittest discover -s .chai/sprint-wrapup/tests -v
```

The tests use fictional data. Keep real runtime inputs, source evidence and
checkpoints in private storage.
