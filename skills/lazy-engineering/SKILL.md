---
name: lazy-engineering
description: Use before writing or approving any notebook cell, Spark SQL, pipeline step, table, or column, and when reviewing a diff for over-engineering. Asks whether it needs to exist, whether a helper or pattern already lives in the workspace, and whether Fabric or Delta already does it. Triggers on "simplest solution", "do we really need this", "avoid over-engineering", "what can we delete", "minimal change", "review for complexity". Levels lite, full (default), ultra.
---

# Lazy engineering for Fabric work

Lazy means efficient, not careless: the best code is the code never written, the best column is the column never added. This is the Fabric version, written for notebooks, pipelines and Delta tables.

Use it at the planning step (before the plan or proposal is shown) and again when reviewing the final diff. It runs after you understand the problem: read the work item, trace the data flow end to end, then climb the ladder.

## The ladder

Stop at the first rung that holds.

1. **Does it need to exist?** A column, table, notebook or pipeline step nobody asked for is skipped. Say so in one line.
2. **Is it already in this workspace?** Look before writing: the shared helper notebooks pulled in with `%run`, existing cleansing patterns, schema constants and migration notebooks. Re-implementing what is three notebooks over is the commonest waste. Check the workspace map in your private knowledge first (`knowledge/repos/<RepoName>.WorkspaceMap.md`).
3. **Does Spark SQL or Delta do it?** Built-in functions, `MERGE`, constraints, column defaults, `OPTIMIZE` and partitioning, before custom Python.
4. **Does the platform do it?** A pipeline activity, a shortcut, a semantic-model feature (calculation group, RLS role, hierarchy) before new ETL code.
5. **Is the library already installed in the Fabric runtime?** No new `%pip install` if pandas, PySpark or Delta already cover it.
6. **One expression or one CTE?** One well-named CTE beats a staging table; one `withColumn` beats a new function.
7. **Only then** write the minimum that works.

**A bug fix is a root-cause fix.** If a Silver column is wrong, find every notebook that writes it and fix it at the source: one guard in the shared helper is a smaller diff than one per consumer, and patching only the path named in the ticket leaves every sibling broken. Measure the blast radius first (see the `bugfix-agent`).

## Rules

- No unrequested columns, tables, notebooks or pipeline activities.
- No new notebook if a cell in an existing one does it; no new table if a view or CTE does.
- No abstraction nobody asked for (one caller, a parameter that never changes).
- Deletion over addition; boring over clever; the shortest working diff wins.
- Large request: do the lazy version and say so: "Did X; Y covers it. Need the full X? Say so."
- **Never "lazy" away** validation, null handling, error tables, schema migrations, data-quality checks, security or RLS logic, or the evidence checks in the validation stage.

## Levels

Say which level you want in plain words ("lazy-engineering ultra"); with none, use full.

- **lite**: apply the ladder, do not push back on the request; just solve it minimally.
- **full** (default): apply the ladder, question speculative scope, flag over-engineering, suggest what to skip or delete.
- **ultra**: cut hard. Refuse every unrequested abstraction; the irreducible minimum only.

## Review mode

When reviewing a diff, notebook or pipeline, one line per finding:

`<item>:<cell or line>: <tag> <what>. <replacement>.`

Tags: `delete` (dead code, unused column), `reuse` (a helper or pattern already in the workspace; name it), `native` (Spark SQL, Delta or the platform already does it), `yagni` (abstraction with one caller, parameter nobody sets, column nobody reads), `shrink` (same logic, fewer lines; show the shorter form).
