---
name: workflow-profiles
description: Use at the start of any work item, bug or investigation that will touch a live Fabric workspace, to pick a workflow profile (full, fix, validate-only, analysis), write one small stage file per stage that satisfies a contract, and run the delivery gate before closing. Provider-neutral - works the same in Claude Code, Codex, GitHub Copilot and local models.
---

# Workflow profiles and handoff files

Decide up front which stages a piece of work needs, write one small file per stage, and let a script check the files. The check catches "I said it was done" without evidence, and it works for any model because it is a plain command.

Everything runs through `python3 scripts/workflow_check.py` (standard library only). Stage files go to `handoffs/<ticket>/`, which is git-ignored because it can hold customer names. Set `WORKFLOW_HANDOFFS` to keep them somewhere else, for example in your private knowledge repository.

## 1. Pick the profile

| Profile | Stages | Use when |
|---|---|---|
| `full` | grounding, design, implementation, validation, delivery | A new feature, or a change that spans layers or needs design first |
| `fix` | grounding, proposal, implementation, validation, delivery | A bug or a cross-environment difference: root cause first, then one approved change |
| `validate-only` | grounding, validation, delivery | The change is already built or merged and only needs proof and a write-up |
| `analysis` | grounding, findings | A data question or investigation; nothing is changed |

The user can override the profile. A stage is waived only with a reason in the manifest (`stage <ticket> <stage> waived --note "why"`). `design` and `proposal` both end with an `approval` field. It stays `pending` until the user approves in the conversation, and nothing is implemented before that.

The profiles live in `contracts/profiles.yaml`. Add your own line there if your team has another shape of work.

## 2. Work through the stages

```
python3 scripts/workflow_check.py init <ticket> --profile fix [--environment DEV]
python3 scripts/workflow_check.py template grounding <ticket>      # skeleton to fill in
# write handoffs/<ticket>/00-grounding.yaml, then:
python3 scripts/workflow_check.py stage <ticket> grounding completed   # refuses if the file fails its contract
```

A stage is `completed` only when its file passes its contract (`contracts/<stage>.contract.yaml`): every required field filled, no `TODO` or `<placeholder>`, allowed values respected. Write `none` where there is nothing to say. Keep entries short. Evidence is the literal query or run output with the environment and the date.

Prefer paths and one-line summaries in chat over pasting file content.

## 3. Going back

If validation shows an implementation defect, or the design assumption was wrong, send the work upstream with `workflow_check.py rework <ticket> <from> <to> "<reason>"`. It marks that stage and everything after it stale, and stale stages are redone before delivery. Each stage may go back **twice**; the third time the script refuses. Stop then and show the user the rework log (`workflow_check.py status <ticket>`): the profile or the scope is wrong, and another retry will not fix it.

## 4. Parallel work

Independent sub-tasks inside a stage may run in parallel when the provider has subagents: discovery reads, one scout per repository, preparing the validation plan while implementation runs. Never run two writers on the same file, notebook or table. Without subagents, run them one after the other. Correctness comes first.

## 5. Before delivery

```
python3 scripts/workflow_check.py delivery <ticket>
```

It exits non-zero unless every earlier stage is completed or waived with a reason, every artifact passes its contract, the design or proposal approval is `approved`, the validation recommendation is `ready_for_delivery`, and the environment is not PROD. If you keep a private knowledge repository with a `learnings/` folder (`KNOWLEDGE_DIR`), it also prints the learnings that mention the artifacts you changed. Then write `04-delivery.yaml`: what was verified as persisted, which environments still need the change, and what was written on the board.

Optional: a tool-call hook can run `workflow_check.py hook` so the check happens automatically. See `references/provider-adapters.md`. Without hooks, run the command yourself. The hook only warns.

## What this does not do

It checks that the files are complete and consistent. It does not check that the content is true: the evidence fields exist so a human can. It does not replace the hard rules in your standing instructions (customer repositories are never touched, PROD is read-only, approval gates).
