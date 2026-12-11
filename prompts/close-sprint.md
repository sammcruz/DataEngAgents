---
name: close-sprint
description: End-of-sprint routine: readiness report, stakeholder follow-up drafts, post-deployment verification and release notes.
---

# Close Sprint

## Action

Run the end-of-sprint routine: report which stories are ready to deploy, draft the follow-ups for the people who still need to test, wait while the user deploys, then verify what reached PROD and update the release notes. Run by the [`sprint-close-agent`](../agents/sprint-close-agent.md).

## Input

- The customer and the sprint (name or number). If either is missing, ask.

## Before starting

Read the customer file in your private knowledge (ownership rule, how PROD is released, release-notes conventions). See [`docs/knowledge-layer.md`](../docs/knowledge-layer.md).

## Workflow

1. **Readiness report.** Read the sprint from the board with `fab-ado-board` and sort every story and bug into ready, waiting on testing, not ready, or needs a decision. Use evidence (pipeline runs, commit ancestry), not board states.
2. **Follow-up drafts, then stop.** Draft one plain-language message per person who still needs to test. Never send. Present the table, the drafts and the proposed deploy set, then wait for the user.
3. **Verify after the deployment.** Only after the user says it ran: check what actually reached PROD and report the differences from what was expected.
4. **Release notes.** Follow the [`release-notes`](release-notes.md) prompt, and show the proposed page changes before writing.
5. **Board states.** Propose state changes as a list; apply only what the user approves.
6. Optional: refresh the code graph if the repository has one.

## After finishing

Summarise what shipped, what is still open and why, and what you recorded in the knowledge base.

## Success Criteria

- Every item is in exactly one bucket, with evidence.
- Nothing was deployed, approved, merged or sent without the user.
- Stakeholder text contains no work-item ids or pipeline jargon.
