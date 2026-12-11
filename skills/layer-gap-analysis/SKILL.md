---
name: layer-gap-analysis
description: Use during grounding or design when a change adds or changes a field, column or table in a bronze/silver/gold lakehouse setup, to find out which layers already have it and which need work, before planning any new ingestion. Triggers on "add field", "new column", "gap analysis", "which layers", "is it already in bronze".
---

# Layer gap analysis

A procedure, not a script, because access to the layers differs per environment and PROD stays read-only.

**Rule: prove the field is missing from Bronze before planning new ingestion.** Ingesting something that already sits in a `_history` table is the most expensive wrong plan.

## Layers

| Layer | Typical objects |
|---|---|
| Bronze | raw tables and `_history` tables, ingestion notebooks, a schema-constants notebook |
| Silver | cleansed tables, error tables, shared helper notebooks, cleanup notebooks |
| Gold | reporting-shaped tables, gold builders, a schema-constants notebook plus a migration notebook |
| Consumption | semantic models and reports: measure and column references |

The names differ per customer. Read the workspace map in your private knowledge (`knowledge/repos/<RepoName>.WorkspaceMap.md`) for them.

## Procedure

1. **Name the field** as the source calls it, and as a likely renamed or snake_case variant. Note the source table.
2. **Search the knowledge first** (cheap): the workspace map, the workspace logic notes, and `python3 scripts/learnings.py touches <field> <table>` in your private knowledge repository.
3. **Check each layer live, in DEV, then TEST** (read-only):
   - Preferred: a SQL endpoint query, `SELECT COLUMN_NAME, DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = '<table>'`. The endpoint can lag behind lakehouse changes by minutes, so a column missing right after a schema change may only be lag.
   - Or a `fabric-notebook-toolkit` session: `spark.table("<lakehouse>.<table>").columns`. Delete the session afterwards.
   - Also check where the field is **written**: search the notebooks' code (`fntk cell list` or `fab export`), because a column can exist and always be null.
4. **Check the schema constants and the migration gate.** DEV is often ahead of TEST, so "exists in DEV" is not "exists in TEST or PROD". A table that exists only through `CREATE OR REPLACE ... AS SELECT` bypasses the constants.
5. **PROD:** do not query PROD without the user's go-ahead. Compare the notebooks' git state (the `main` and `test` branches) instead, or ask the user to confirm.
6. **Fill the table and the action:**

| Bronze | Silver | Gold | Action |
|---|---|---|---|
| yes | no | no | Add to Silver, then Gold |
| yes | yes | no | Add to Gold only |
| no | no | no | Bronze extraction first; confirm the source really has the field |
| yes | yes | yes | No change; check the semantic model and the report |
| no | yes | any | Suspicious: the field comes from somewhere else (a join, a constant, a manual table); find the writer before planning |

7. **Write the result** into the grounding file (`affected_artifacts`, `summary`) with the evidence: the literal column lists, with environment and date. Mark anything you did not check as unverified.

## Watch out

- A column in a `_history` table is not proof it is in the current-state table; check the table the consumer reads.
- Name mismatches (a renamed field, text versus code values, a country token versus a business unit) look like gaps. Compare the values, not only the names.
- New permanent tables go through the schema constants plus the migration notebook, never ad hoc.
