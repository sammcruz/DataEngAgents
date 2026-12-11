# Prompt Cookbook

<p align="center">
  <strong>Copy-paste prompt recipes for real Fabric work.</strong><br>
  Built so teammates can scan, steal, and use a prompt in seconds.
</p>

<p align="center">
  <a href="#before-you-start"><strong>Before You Start</strong></a> ·
  <a href="#using-claude-code"><strong>Using Claude Code</strong></a> ·
  <a href="#recipe-index"><strong>Recipe Index</strong></a> ·
  <a href="#setup"><strong>Setup</strong></a> ·
  <a href="#permissions"><strong>Permissions</strong></a>
</p>

---

## Before You Start

<table>
  <tr>
    <td width="25%" valign="top">
      <h3>Codex</h3>
      <p>Use <code>$skill-name</code>.</p>
      <p>Example: <code>$fab-job-ops</code></p>
    </td>
    <td width="25%" valign="top">
      <h3>GitHub Copilot</h3>
      <p>Use <code>/skill-name</code>.</p>
      <p>Example: <code>/fab-job-ops</code></p>
    </td>
    <td width="25%" valign="top">
      <h3>Claude Code</h3>
      <p>Name the skill in plain words. <code>/skill-name</code> also works in this repo; <code>/dataengagents:skill-name</code> when installed as a plugin.</p>
      <p>Setup: <a href="#using-claude-code">Using Claude Code</a></p>
    </td>
    <td width="25%" valign="top">
      <h3>Always Replace</h3>
      <p>Swap in your own workspace names, item names, table names, and paths before running anything.</p>
    </td>
  </tr>
</table>

> A strong Fabric prompt usually names the skill, the exact path or workspace, the desired action, and any safety rule like "dry run first" or "do not execute yet."

---

## Using Claude Code

Claude Code reads [`AGENTS.md`](../AGENTS.md) through the repo's `CLAUDE.md`, but skills are only loaded from a few places, so pick one:

| You want | Do this | Invoke a skill as |
|---|---|---|
| Work inside a clone of this repo | Nothing. `.claude/skills`, `.claude/agents` and `.claude/commands` link to `skills/`, `agents/` and `prompts/`. On Windows, enable symlinks in git first (`git config --global core.symlinks true`) or use the plugin. | `/fab-bootstrap` |
| Use the skills from any project | In Claude Code run `/plugin marketplace add sammcruz/DataEngAgents`, then `/plugin install dataengagents@dataengagents` | `/dataengagents:fab-bootstrap` |
| Try it once without installing | `claude --plugin-dir /path/to/DataEngAgents` | `/dataengagents:fab-bootstrap` |

Either way you can skip the slash and describe the task: Claude matches a skill by its description, and the prompts below name the skill in plain words so they work with all three routes. The plugin also adds the agents (`/agents`) and the workflow prompts as commands, for example `/dataengagents:fix-bug`.

---

## Recipe Index

<table>
  <tr>
    <td width="25%" valign="top"><a href="#setup"><strong>Setup</strong></a><br>Install, sign in, repair PATH</td>
    <td width="25%" valign="top"><a href="#discovery"><strong>Discovery</strong></a><br>Inspect workspaces and items</td>
    <td width="25%" valign="top"><a href="#semantic-models"><strong>Semantic Models</strong></a><br>Improve and document models</td>
    <td width="25%" valign="top"><a href="#deployments"><strong>Deployments</strong></a><br>Promote safely between environments</td>
  </tr>
  <tr>
    <td width="25%" valign="top"><a href="#jobs"><strong>Jobs</strong></a><br>Run, monitor, and explain failures</td>
    <td width="25%" valign="top"><a href="#onelake"><strong>OneLake</strong></a><br>Inspect files, tables, and paths</td>
    <td width="25%" valign="top"><a href="#architecture"><strong>Architecture</strong></a><br>Design and audit single-workspace or per-stage layouts</td>
    <td width="25%" valign="top"><a href="#apis"><strong>APIs</strong></a><br>Bridge into REST workflows</td>
    <td width="25%" valign="top"><a href="#permissions"><strong>Permissions</strong></a><br>Review ACLs before changing access</td>
    <td width="25%" valign="top"><a href="#workflow"><strong>Workflow</strong></a><br>Daily check, sprint close, profiles, gap analysis</td>
  </tr>
</table>

---

## Setup

### Install Fabric CLI and sign in

Codex:

```text
Use $fab-bootstrap to install Fabric CLI, fix PATH if needed, and help me log in with user auth.
```

GitHub Copilot:

```text
Use the /fab-bootstrap skill to install Fabric CLI, fix PATH if needed, and help me log in with user auth.
```

Claude Code:

```text
Use the fab-bootstrap skill to install Fabric CLI, fix PATH if needed, and help me log in with user auth.
```

### Repair PATH for an existing install

Codex:

```text
Use $fab-bootstrap to check my current fab installation and repair PATH only.
```

GitHub Copilot:

```text
Use the /fab-bootstrap skill to check my current fab installation and repair PATH only.
```

Claude Code:

```text
Use the fab-bootstrap skill to check my current fab installation and repair PATH only.
```

---

## Discovery

### Inspect a workspace

Codex:

```text
Use $fab-discovery to inspect Analytics Dev.Workspace and summarize the items I can work with.
```

GitHub Copilot:

```text
Use the /fab-discovery skill to inspect Analytics Dev.Workspace and summarize the items I can work with.
```

Claude Code:

```text
Use the fab-discovery skill to inspect Analytics Dev.Workspace and summarize the items I can work with.
```

### Check which commands are relevant for an item

Codex:

```text
Use $fab-discovery to inspect Test123.Workspace/nb_silver_customers.Notebook and tell me which fab commands are relevant.
```

GitHub Copilot:

```text
Use the /fab-discovery skill to inspect Test123.Workspace/nb_silver_customers.Notebook and tell me which fab commands are relevant.
```

Claude Code:

```text
Use the fab-discovery skill to inspect Test123.Workspace/nb_silver_customers.Notebook and tell me which fab commands are relevant.
```

---

## Semantic Models

### Improve an open Power BI Desktop model end-to-end

Codex:

```text
Use $fab-semantic-model to connect to my open Power BI Desktop model through the Power BI Modeling MCP Server, improve the semantic model safely end-to-end, and return a Markdown documentation pack with rename mappings, hidden technical fields, measures created, hierarchy changes, and all skipped risky items.
```

GitHub Copilot:

```text
Use the /fab-semantic-model skill to connect to my open Power BI Desktop model through the Power BI Modeling MCP Server, improve the semantic model safely end-to-end, and return a Markdown documentation pack with rename mappings, hidden technical fields, measures created, hierarchy changes, and all skipped risky items.
```

Claude Code:

```text
Use the fab-semantic-model skill to connect to my open Power BI Desktop model through the Power BI Modeling MCP Server, improve the semantic model safely end-to-end, and return a Markdown documentation pack with rename mappings, hidden technical fields, measures created, hierarchy changes, and all skipped risky items.
```

### Review a Fabric semantic model before making changes

Codex:

```text
Use $fab-semantic-model to connect to the semantic model Sales Analytics in workspace Analytics Dev through the Power BI Modeling MCP Server, assess star schema quality, naming, measures, folders, and descriptions, and separate safe direct fixes from risky recommendations before changing anything.
```

GitHub Copilot:

```text
Use the /fab-semantic-model skill to connect to the semantic model Sales Analytics in workspace Analytics Dev through the Power BI Modeling MCP Server, assess star schema quality, naming, measures, folders, and descriptions, and separate safe direct fixes from risky recommendations before changing anything.
```

Claude Code:

```text
Use the fab-semantic-model skill to connect to the semantic model Sales Analytics in workspace Analytics Dev through the Power BI Modeling MCP Server, assess star schema quality, naming, measures, folders, and descriptions, and separate safe direct fixes from risky recommendations before changing anything.
```

---

## Deployments

### Promote a notebook into Test

Codex:

```text
Use $fab-deploy to export Analytics Dev.Workspace/nb_silver_customers.Notebook and import it into Test123.Workspace with overwrite safety checks.
```

GitHub Copilot:

```text
Use the /fab-deploy skill to export Analytics Dev.Workspace/nb_silver_customers.Notebook and import it into Test123.Workspace with overwrite safety checks.
```

Claude Code:

```text
Use the fab-deploy skill to export Analytics Dev.Workspace/nb_silver_customers.Notebook and import it into Test123.Workspace with overwrite safety checks.
```

### Generate commands from a deployment manifest

Codex:

```text
Use $fab-deploy to turn this deployment manifest into fab commands and explain what each step does.
```

GitHub Copilot:

```text
Use the /fab-deploy skill to turn this deployment manifest into fab commands and explain what each step does.
```

Claude Code:

```text
Use the fab-deploy skill to turn this deployment manifest into fab commands and explain what each step does.
```

---

## Jobs

### Inspect recent pipeline runs

Codex:

```text
Use $fab-job-ops to inspect the latest runs of Analytics Dev.Workspace/pl-main.DataPipeline and summarize failures or recent issues.
```

GitHub Copilot:

```text
Use the /fab-job-ops skill to inspect the latest runs of Analytics Dev.Workspace/pl-main.DataPipeline and summarize failures or recent issues.
```

Claude Code:

```text
Use the fab-job-ops skill to inspect the latest runs of Analytics Dev.Workspace/pl-main.DataPipeline and summarize failures or recent issues.
```

### Start a notebook and watch it finish

Codex:

```text
Use $fab-job-ops to start Test123.Workspace/nb_silver_customers.Notebook, monitor the run, and tell me the final status.
```

GitHub Copilot:

```text
Use the /fab-job-ops skill to start Test123.Workspace/nb_silver_customers.Notebook, monitor the run, and tell me the final status.
```

Claude Code:

```text
Use the fab-job-ops skill to start Test123.Workspace/nb_silver_customers.Notebook, monitor the run, and tell me the final status.
```

---

## OneLake

### Check whether a set of paths exists

Codex:

```text
Use $fab-onelake-ops to check whether these Test123 lakehouse paths exist and summarize what is missing.
```

GitHub Copilot:

```text
Use the /fab-onelake-ops skill to check whether these Test123 lakehouse paths exist and summarize what is missing.
```

Claude Code:

```text
Use the fab-onelake-ops skill to check whether these Test123 lakehouse paths exist and summarize what is missing.
```

### Inspect files and tables in a lakehouse

Codex:

```text
Use $fab-onelake-ops to inspect Test123.Workspace/lakehouse.Lakehouse/Files and Test123.Workspace/lakehouse.Lakehouse/Tables and explain the current structure.
```

GitHub Copilot:

```text
Use the /fab-onelake-ops skill to inspect Test123.Workspace/lakehouse.Lakehouse/Files and Test123.Workspace/lakehouse.Lakehouse/Tables and explain the current structure.
```

Claude Code:

```text
Use the fab-onelake-ops skill to inspect Test123.Workspace/lakehouse.Lakehouse/Files and Test123.Workspace/lakehouse.Lakehouse/Tables and explain the current structure.
```

---

## Architecture

### Design a single-workspace medallion layout

Codex:

```text
Use $fab-workspace-architecture to propose a single-workspace Fabric architecture with one lakehouse, bronze/silver/gold schemas, and clear folders for notebooks, pipelines, and shared assets.
```

GitHub Copilot:

```text
Use the /fab-workspace-architecture skill to propose a single-workspace Fabric architecture with one lakehouse, bronze/silver/gold schemas, and clear folders for notebooks, pipelines, and shared assets.
```

Claude Code:

```text
Use the fab-workspace-architecture skill to propose a single-workspace Fabric architecture with one lakehouse, bronze/silver/gold schemas, and clear folders for notebooks, pipelines, and shared assets.
```

### Design a per-stage workspace layout

Codex:

```text
Use $fab-workspace-architecture to propose a Fabric architecture with separate Dev, Test, and Prod workspaces, explain what belongs in each stage, and show how notebooks, pipelines, lakehouses, and deployment flow should be organized.
```

GitHub Copilot:

```text
Use the /fab-workspace-architecture skill to propose a Fabric architecture with separate Dev, Test, and Prod workspaces, explain what belongs in each stage, and show how notebooks, pipelines, lakehouses, and deployment flow should be organized.
```

Claude Code:

```text
Use the fab-workspace-architecture skill to propose a Fabric architecture with separate Dev, Test, and Prod workspaces, explain what belongs in each stage, and show how notebooks, pipelines, lakehouses, and deployment flow should be organized.
```

### Audit an existing workspace against the pattern

Codex:

```text
Use $fab-workspace-architecture to inspect Analytics Dev.Workspace and tell me where it violates a one-lakehouse bronze/silver/gold architecture.
```

GitHub Copilot:

```text
Use the /fab-workspace-architecture skill to inspect Analytics Dev.Workspace and tell me where it violates a one-lakehouse bronze/silver/gold architecture.
```

Claude Code:

```text
Use the fab-workspace-architecture skill to inspect Analytics Dev.Workspace and tell me where it violates a one-lakehouse bronze/silver/gold architecture.
```

---

## APIs

### Inspect a Fabric API response safely

Codex:

```text
Use $fab-api-bridge to call the workspaces endpoint, inspect the response shape, and then suggest a good query for just the names and IDs.
```

GitHub Copilot:

```text
Use the /fab-api-bridge skill to call the workspaces endpoint, inspect the response shape, and then suggest a good query for just the names and IDs.
```

Claude Code:

```text
Use the fab-api-bridge skill to call the workspaces endpoint, inspect the response shape, and then suggest a good query for just the names and IDs.
```

### Build a reusable API spec

Codex:

```text
Use $fab-api-bridge to create a JSON request spec for this Fabric API call and render the final fab api command before executing it.
```

GitHub Copilot:

```text
Use the /fab-api-bridge skill to create a JSON request spec for this Fabric API call and render the final fab api command before executing it.
```

Claude Code:

```text
Use the fab-api-bridge skill to create a JSON request spec for this Fabric API call and render the final fab api command before executing it.
```

---

## Permissions

### Inspect workspace access

Codex:

```text
Use $fab-acl-audit to inspect the ACLs on Test123.Workspace and summarize who has which role.
```

GitHub Copilot:

```text
Use the /fab-acl-audit skill to inspect the ACLs on Test123.Workspace and summarize who has which role.
```

Claude Code:

```text
Use the fab-acl-audit skill to inspect the ACLs on Test123.Workspace and summarize who has which role.
```

### Prepare a safe permission change

Codex:

```text
Use $fab-acl-audit to inspect the current ACLs, then render the command I would use to grant Viewer access to a specific user without executing it yet.
```

GitHub Copilot:

```text
Use the /fab-acl-audit skill to inspect the current ACLs, then render the command I would use to grant Viewer access to a specific user without executing it yet.
```

Claude Code:

```text
Use the fab-acl-audit skill to inspect the current ACLs, then render the command I would use to grant Viewer access to a specific user without executing it yet.
```

---

## Workflow

### Run the daily morning check

Codex:

```text
Use $morning-check-playbook and follow prompts/morning-check.md to check every scheduled pipeline and CI/CD run in DEV, TEST and PROD for the last 24 hours. Read-only: report status and total duration per run, look behind green statuses, and propose fixes without running any.
```

GitHub Copilot:

```text
Use the /morning-check-playbook skill and follow prompts/morning-check.md to check every scheduled pipeline and CI/CD run in DEV, TEST and PROD for the last 24 hours. Read-only: report status and total duration per run, look behind green statuses, and propose fixes without running any.
```

Claude Code:

```text
Run the morning check (the morning-check prompt, or /dataengagents:morning-check) for the last 24 hours across DEV, TEST and PROD. Read-only: report status and total duration per run, look behind green statuses, and propose fixes without running any.
```

### Close a sprint

Codex:

```text
Follow prompts/close-sprint.md for Sprint 12 of <ClientName>. Stop after the readiness report and the follow-up drafts and wait for me. Never deploy, approve or send anything.
```

GitHub Copilot:

```text
Follow prompts/close-sprint.md for Sprint 12 of <ClientName>. Stop after the readiness report and the follow-up drafts and wait for me. Never deploy, approve or send anything.
```

Claude Code:

```text
Run the close-sprint prompt for Sprint 12 of <ClientName>. Stop after the readiness report and the follow-up drafts and wait for me. Never deploy, approve or send anything.
```

### Start work with a profile and a delivery check

Codex:

```text
Use $workflow-profiles for work item 1234. Pick a profile, write the grounding file, and do not implement anything until I approve the proposal. Run the delivery check before you say it is done.
```

GitHub Copilot:

```text
Use the /workflow-profiles skill for work item 1234. Pick a profile, write the grounding file, and do not implement anything until I approve the proposal. Run the delivery check before you say it is done.
```

Claude Code:

```text
Use the workflow-profiles skill for work item 1234. Pick a profile, write the grounding file, and do not implement anything until I approve the proposal. Run the delivery check before you say it is done.
```

### Find out which layers already have a field

Codex:

```text
Use $layer-gap-analysis to find out whether the field customer_segment already exists in bronze, silver or gold in DEV, read-only, and tell me which layers need work before anything is planned.
```

GitHub Copilot:

```text
Use the /layer-gap-analysis skill to find out whether the field customer_segment already exists in bronze, silver or gold in DEV, read-only, and tell me which layers need work before anything is planned.
```

Claude Code:

```text
Use the layer-gap-analysis skill to find out whether the field customer_segment already exists in bronze, silver or gold in DEV, read-only, and tell me which layers need work before anything is planned.
```

### Review a change for over-engineering

Codex:

```text
Use $lazy-engineering in review mode on the notebook changes in this branch. One line per finding with a tag and a shorter replacement. Do not remove validation, error tables or migrations.
```

GitHub Copilot:

```text
Use the /lazy-engineering skill in review mode on the notebook changes in this branch. One line per finding with a tag and a shorter replacement. Do not remove validation, error tables or migrations.
```

Claude Code:

```text
Use the lazy-engineering skill in review mode on the notebook changes in this branch. One line per finding with a tag and a shorter replacement. Do not remove validation, error tables or migrations.
```

---

## Simple Rules That Help

- Start with discovery if you are unsure about a path or item.
- Ask for a dry run before copy, move, delete, import, or ACL changes.
- For API work, inspect one raw response before writing a query.
- For job work, look at recent runs before restarting workloads.
