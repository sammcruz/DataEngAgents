---
name: morning-check
description: Daily check of all CI/CD and Fabric pipeline runs in DEV, TEST and PROD (status, total time, diagnosis of failures).
---

# Morning Check

## Action

Report whether every scheduled pipeline and CI/CD run in the window succeeded, how long each took, and why anything failed or only partly succeeded. Read-only. Run by the [`morning-check-agent`](../agents/morning-check-agent.md).

## Input

- Optional: the customer name (default: the open workspace's customer) and a window such as `48h` or `since 2026-01-15` (default: the last 24 hours).

## Workflow

1. Read the customer file in your private knowledge and the knowledge index. See [`docs/knowledge-layer.md`](../docs/knowledge-layer.md).
2. Run `python3 scripts/morning_collect.py` to collect runs, durations, failed activities and deployments for every environment.
3. Read the [`morning-check-playbook`](../skills/morning-check-playbook/SKILL.md) skill and match each failure against its signatures. Verify the match on this run.
4. Look behind green statuses (tolerated failures, steps that never started) and check for drift after each deployment.
5. Diagnose each failure to a verified root cause and propose fixes. Do not execute any.
6. Report: verdict line, status table, what needs attention (will fail again tonight first), slow runs, next runs to watch, and what could not be checked.

## After finishing

Record a new, reusable root cause as a learning. Do not repeat a known one.

## Success Criteria

- Every environment has a status per pipeline, with total duration and the comparison with the typical run.
- No run is reported as clean without its activities having been read.
- Each cause is marked verified or inferred, and nothing was rerun, queued or edited.
