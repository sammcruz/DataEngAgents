# Evals: did a change to the agents, skills or knowledge help, and what did it cost?

**Plan-only.** We never re-implement past tasks: Fabric and Azure DevOps are live and keep changing. A case asks for a *plan* for a frozen task description, so what varies between runs is mainly your agent setup.

## Files

- `cases/<case-id>.md` - the frozen prompt and the checklist of what a good plan contains. Copy `cases/_TEMPLATE.md`.
- `results.csv` - the log, one row per run (created by the first `record`). Commit it.
- `prices.json` - optional, to get cost in USD. USD per million tokens, copied by hand from the current official price list (do not fill it from memory):
  `{"<model id>": {"input": 0, "cache_write": 0, "cache_read": 0, "output": 0}}`. It has one cache-write price, so cost is approximate if cache lifetimes are priced differently.

## Procedure

1. **Before** changing your setup, run the case (this is the baseline). **After** the change, run it again. Change one thing between measurements, or the saving can't be attributed to it.
2. Each run: a **new** Claude Code session, **plan mode**, same model and effort every time. Paste only the case's prompt. Don't approve the plan and don't send follow-ups.
3. Score the plan against the case checklist (`hits/total`), ideally without looking at which version produced it.
4. Record it (the session id is in `claude --resume`'s list or the session's scratchpad path):
   `python3 scripts/agent_eval.py record --case <id> --session <sid> --change "learnings index" --score 7/9 --effort high`
5. `python3 scripts/agent_eval.py report` shows the median per change and tokens saved against the previous change and the baseline.

Runs cost real usage. Agents don't start eval runs on their own.

Keep your real cases in your **private** repository: they describe real work. This public repository ships only the template (`cases/_TEMPLATE.md`) and the tool. Eval cases are protected files: an agent never edits them without being asked.

## Reading the numbers

- **A saving only counts if the score held.** A cheaper, worse plan is a regression.
- Runs vary even with nothing changed. Use **3 runs per change** where it matters; the report marks fewer as low confidence. A small difference between single runs is noise.
- The report compares only runs with the same case file contents, model and effort. Editing a case starts a new series.
- "Saved" is the measured difference on that case, not a promise for other work. It is not tokens saved across your daily sessions.
- Every case file carries the answer-key marker line (it is in `cases/_TEMPLATE.md`). `record` marks a run INVALID if any tool result contained it. This catches reading or searching the checklist, not other ways the answer could leak.
- Tokens come from the local session files (main session plus subagent logs), each request counted once. Model calls not written to those files are not counted. Session files may be deleted later; the CSV keeps the numbers.
- `record` warns if a run had follow-up prompts, live `fab`/`fntk`/`az`/SQL calls, or several models. The live-call check is a simple text match and can miss calls.
- Changes made before the first baseline have no measured saving.
