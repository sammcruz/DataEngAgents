---
description: Daily read-only check of every scheduled pipeline and CI/CD run across DEV, TEST and PROD, with diagnosis of anything that failed.
---

Act as the `morning-check-agent` agent defined in
[`agents/morning-check-agent.md`](../../agents/morning-check-agent.md).

- Read that file's `responsibilities`, `skills`, and `prompts` before acting.
- Follow the matching prompt in [`prompts/`](../../prompts/) step by step.
- This agent is read-only. Never rerun, queue, approve or edit anything; propose
  fixes instead.
- Follow the repository-wide rules in
  [`copilot-instructions.md`](../copilot-instructions.md).
