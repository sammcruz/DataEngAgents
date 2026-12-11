---
name: morning-check-playbook
description: Use during the daily morning check (morning-check-agent) and any "why did the nightly pipeline fail" investigation. Gives a recipe for collecting DEV, TEST and PROD pipeline runs and durations, the ways a pipeline can look green while data is stale, and a catalogue of generic failure signatures with the usual cause and the standard fix proposal. Read-only guidance; every fix is a proposal for the user to approve.
---

# Morning check playbook

Companion to [`agents/morning-check-agent.md`](../../agents/morning-check-agent.md). Match a failure by its **signature**, then **verify** the cause on this run (same activity, same error text, same time) before calling it a known case. Your private knowledge (`knowledge/learnings/INDEX.md`, `knowledge/errors/`) holds the customer-specific causes; this file holds the ones that recur everywhere.

## 1. Collection recipe (what works, what does not)

- **Run lists:** `fab job run-list "<Workspace>/<pipeline>.DataPipeline" --output_format json`. The default table output wraps and is unreadable. Useful fields: `id`, `invokeType` (`Scheduled` or `Manual`), `status`, `startTimeUtc`, `endTimeUtc` and `failureReason.message`. Duration is end minus start. `scripts/morning_collect.py` does all of this for every environment in one read-only pass.
- **Always show `invokeType`.** A green manual run in the middle of the day does not mean the scheduled run was fine. A manual success never clears a failed scheduled run.
- **Per-activity detail:** a pipeline can show `Completed` while activities failed. Read the activity runs for every run, not just the status (see section 2).
- **Azure DevOps runs:** read the PAT from an environment variable inside a script and never print it. The runs API gives the branch and commit that were deployed (`resources.repositories.self.refName` and `.version`), which tells you which code reached which environment. `az` is often not signed in to Azure DevOps, so do not rely on it.
- **Live versus branch drift:** export the notebook with `fab export` (one at a time; exports started in the background often finish late or not at all) and compare a hash of the cell sources with the same notebook on the branch (the repos API `items` endpoint with the notebook's path).
- **Table reads:** use the Fabric SQL endpoint MCP. If it reports that it needs authentication, say so under "Not checked" and tell the user to sign in again (`az login`, then a fresh session); `fab table schema` still works for column checks. The endpoint can lag behind Spark writes, so a stale result right after a load is not proof.
- **Schedules:** verify them live instead of trusting a note. TEST and DEV often share one small capacity. A run that starts 30 minutes late or a missing instance is itself a finding.
- **Durations:** compare with the median of the last 7 runs of the same pipeline in the same environment. A run that ends in `Failed` after a duration that matches no normal run sits at a failing step, it is not a slow one. A step that always ends at the same round number of hours is hitting a timeout.

## 2. Silent failures (status looks fine, data is not)

1. **Tolerated failures.** When a final "catch" activity depends on earlier steps with `Completed`, the steps after a failed one still run and the pipeline shows `Completed` while activities failed. List every failed or skipped activity per run and say how many nights each has been failing.
2. **The same entities fail every night** behind a green pipeline. Count consecutive failing nights per activity, not per pipeline.
3. **Skipped downstream.** When a run fails early, everything after it is skipped: historisation, Silver and Gold, delivery steps, RLS clean-up, model refreshes. State what did not run, and that reports still show the previous load. Fabric does not record activities that never started, so compare the activity list with the last good run.
4. **Missing shortcuts or items in a lower environment** can make a pipeline succeed while a table stays empty.
5. **A tolerated failure of an identity or reference extract** (users, groups, rates) means downstream security or conversion logic runs on an old snapshot, with no alert.

## 3. Known failure signatures

| # | Signature (text to look for) | Usual cause | Verify | Standard fix proposal |
|---|---|---|---|---|
| 1 | `AADSTS7000222 ... client secret keys ... are expired` in a notebook that reads a secret from Key Vault | The app registration's secret expired. Every environment that uses it fails the same day | Same error in the other environments; secret versions and their expiry attributes (attributes only, never values); the target table still holds yesterday's rows | New secret on the app registration, stored as a new version in each vault with an expiry date and a reminder. Also update every Fabric connection that keeps its own copy of the secret |
| 2 | `NameError: name '<fn>' is not defined`, or `UNRESOLVED_COLUMN` right after a deployment | Partial deployment: a notebook was deployed without the helper, schema or migration it needs (or the other way round). Two deployment pipelines can each put an older version back | Pipeline run times and `sourceVersion` against the first failing run; diff the notebook and its helpers across environments; `fab table schema` for the columns | Commit the caller and its dependencies together (selective commit through Fabric Git integration), then deploy. Do not hand-edit PROD unless the user asks |
| 3 | A migration version is recorded as applied, but the columns it should add are missing | A recorded migration was extended afterwards, and the runner only applies versions above the highest recorded one | `fab table schema` against the migration code; read the migrations table through the SQL endpoint | Add a **new** version above the highest applied one, in every environment |
| 4 | A fix applied live in PROD or TEST is gone the next day | A later deployment, or an update from git plus a commit from another workspace, replaced it | Pipeline runs since the edit; hash of the live notebook against the branch | Commit the change to every branch the deployments read, then re-apply |
| 5 | `TooManyRequestsForCapacity` or HTTP 430 on an unrelated notebook | Capacity throttling; a stalled step on a shared capacity makes it worse | Other pipelines running in the same hour on that capacity; the failing step differs from yesterday | Not a code bug. Stagger schedules, check the capacity metrics app, rerun only the remaining steps after the capacity recovers |
| 6 | `[GET] page N failed after retries; aborting the load` in an API ingestion | A full pull fails at one page | Message text; whether an incremental load exists yet | Report how many nights it has failed and whether a tolerance hides it. Fix the pull, then run a complete full load |
| 7 | `Column '<name>' specified in column mapping cannot be found in source data` on a copy activity | A source column was renamed, so the whole mapping fails | Latest row in the history table against today | Fix the mapping or the column name in the copy activity, and commit it so it reaches PROD |
| 8 | A notebook fails with a syntax error that points into a `%run` helper | The first notebook to load a broken helper fails, whichever it is | The same error in several different notebooks | Fix the helper, not the notebooks |
| 9 | CI/CD stage `Execute deploy` fails with `Dataset_Import_FailedToImportDataset` | Several unrelated causes behind generic wording | Read the full log; see `docs/gotchas.md` | Use the `devops-pipeline-agent` for the fix |
| 10 | A deployment from a non-DEV branch ignores ids, or PROD reports and models reference fields that no longer exist | `parameter.yml` replacements skipped for that branch; model and report deployed out of step | The deployment log; the `parameter.yml` entry | Fix the parameter file, then redeploy the model and its reports together |
| 11 | A post-deployment sync step fails as a whole | One listed pair (for example a report and its twin) has no source or no target yet | Which entry is missing | Create the missing item first, then rerun the step |
| 12 | A partial ingestion produces mass deletes (tombstones) | A truncated pull is read as "deleted at the source" | Row counts in silver and gold against bronze | Make sure the guards exist (skip tombstoning when the raw count is far below the active count); report any drop larger than normal |
| 13 | `[DELTA_MERGE_UNRESOLVED_EXPRESSION] Cannot resolve <col> in UPDATE clause` | A `whenMatchedUpdateAll` merge: the target has a column the source lacks, because a column map or select list in a shared helper was not extended together with the schema | The first failing night against the commit or deploy time; `fab table schema`; the column map in the helper | Add the column to the helper in the same selective commit as the schema, and hold promotion to PROD until it is fixed (PROD fails the same way once it arrives) |

## 4. New or unknown failure

1. Quote the exact error text and the failing activity; search your knowledge base and `docs/gotchas.md` for both.
2. Search the exact string online.
3. Compare with the same pipeline in the other environments and with the previous successful run (what changed: deployment, secret, source data, capacity).
4. Mark each statement **verified** or **inferred**.
5. If it is reusable, add a learning (`scripts/learnings.py new ...` in your private knowledge repository) and a row to the table above, instead of leaving it in the chat.

## 5. Report shape (matches the agent's output section)

Verdict line, status table (environment, pipeline, scheduled or manual, status, start, end, total duration, versus typical), "will fail again tonight" first, failed and silently failed activities with since-when, fix proposal and who acts, what did not run, and what could not be checked.
