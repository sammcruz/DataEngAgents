---
name: notebook-run-livy-fallback
description: Last-resort way to run code or one notebook cell on Fabric through the Livy REST API, only when neither fntk nor the fab CLI can do the job. Read this to decide; normally use fabric-notebook-toolkit (fntk) or fab job start/run instead.
---

# Livy REST fallback (backup only)

**Prefer, in this order:**

1. **`fntk`** (`fabric-notebook-toolkit`): a live Spark session, run an existing notebook cell by cell, ad-hoc queries, per-cell edit, real tracebacks. Microsoft-supported, and it keeps the session open across calls.
2. **`fab` CLI**: `fab job start <nb>.Notebook --wait [--timeout N]` (fab 1.9.0 and later) or `fab job run`, then `fab job run-status`. Use it for the final end-to-end run (a warm interactive kernel can hide state) and for pipelines.
3. **Only if both fail** (for example `fntk` authentication is not available and a full run is far too heavy), use the Livy REST calls below.

Do not build a script around this. It is a way to unblock one task, not a tool to keep.

## What Livy is

Livy is Apache Spark's REST service. Fabric exposes it per lakehouse, so a program can open a Spark session, send code and read the output with plain HTTPS. No `fab` CLI is involved; the token comes from `az login`.

## The sequence (verify against Microsoft's current documentation before relying on it)

Base: `https://api.fabric.microsoft.com/v1/workspaces/{workspaceId}/lakehouses/{lakehouseId}/livyApi/versions/2023-12-01/sessions`

1. `POST <base>` with body `{"kind": "pyspark"}` (or `spark` / `sql`) returns a session `id`.
2. `GET <base>/{id}` until `state` is `idle`. `dead`, `error` and `killed` mean failure.
3. `POST <base>/{id}/statements` with body `{"code": "...", "kind": "pyspark"}` returns a statement `id`.
4. `GET <base>/{id}/statements/{sid}` until `state` is `available` (or `error`). The result is under `output`: `data["text/plain"]`, or `ename`, `evalue` and `traceback`.
5. `DELETE <base>/{id}` always, also after errors.

Token scope: `https://api.fabric.microsoft.com/.default` (`az account get-access-token --resource https://api.fabric.microsoft.com`).

## Rules when you do use it

- **A session holds capacity.** Always delete it. List and clean up sessions you started.
- **Same safety as `fntk`:** DEV and TEST only, never PROD. A writer cell writes for real.
- **A Livy or Spark session on one lakehouse has been reported to expose every lakehouse of the workspace as a schema** (so bronze shows up beside silver). Unverified here. Never loop over `SHOW SCHEMAS` to drop or overwrite; scope to one named schema and assert its name first.
- To run a cell that depends on earlier cells, send those cells first in the same statement; the state does not exist otherwise.
- No secrets in the code you send. Read only what you need.
