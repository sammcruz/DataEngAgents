# Using the checks from different providers

`scripts/workflow_check.py` and `scripts/learnings.py` are plain Python (standard library). The checks do not depend on any provider. A hook is only a convenience that calls them automatically; running the command yourself always works.

| Provider | How it reads this repository | How the checks run |
|---|---|---|
| Claude Code | The `dataengagents` plugin, or the `.claude/` links in a clone, plus `CLAUDE.md` | The agent runs the commands itself; optional PostToolUse hook (below) |
| Codex, Cursor, Gemini CLI | `AGENTS.md` at the repository root | The agent runs the commands in the terminal |
| GitHub Copilot (VS Code chat or CLI) | `AGENTS.md` and `.github/` | The agent runs the commands in the terminal; optional hook (below, unverified) |
| Local model (Ollama, LM Studio, Continue, Aider, ...) | Point the tool's system prompt or rules file at `AGENTS.md` | Run the commands by hand, or call them from a git hook or task runner |

Rules that apply to every provider live in `AGENTS.md` and in your standing instructions (see `docs/standing-instructions.template.md`).

## Optional hook: Claude Code

A hook is protected configuration: it changes what runs on every tool call, so add it yourself and keep it in your own settings, never in a shared repository. Wording for `~/.claude/settings.json`:

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write|Edit|Bash",
        "hooks": [
          {
            "type": "command",
            "command": "python3 /path/to/DataEngAgents/scripts/workflow_check.py hook --format claude-json",
            "timeout": 10
          }
        ]
      }
    ]
  }
}
```

It prints a short warning back to the agent when (a) a `handoffs/<ticket>/NN-*.yaml` file was just written and does not satisfy its contract, or (b) a command that looks like a delivery step ran (`commitToGit`, `pr create`, `create_pr`, `git push`, a pull-request API call) while the newest manifest is not ready. It always exits 0 and never blocks.

## Optional hook: GitHub Copilot

Copilot plugins can run a shell command on `PostToolUse` and pass the tool call as JSON on stdin (`tool_name`, `tool_input.file_path`, `tool_input.command`). `workflow_check.py hook` reads the same fields, so the same command line should work: `python3 <repo>/scripts/workflow_check.py hook`. It has not been run under Copilot here; check where your Copilot version looks for hooks before relying on it.

## Local models

No hooks needed. Put these two lines in the model's rules file:

- Before you close work on a live workspace, run `python3 scripts/workflow_check.py delivery <ticket>` and fix what it lists.
- Before opening a PR, run `python3 scripts/learnings.py touches <names you changed>` (in your private knowledge repository) and read the hits.

Small models do better with short stage files: use `workflow_check.py template <stage> <ticket>` to start from the skeleton and `workflow_check.py stage ... completed` to be told exactly which fields are missing.
