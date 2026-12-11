#!/usr/bin/env python3
"""Handoff contracts and delivery checks for agent work (stdlib only, no network).

Works the same under any provider (Claude Code, Codex, GitHub Copilot, a local model): it is a
plain command that reads files. Hooks are only an optional way to call it automatically.

Handoff files live in handoffs/<ticket>/ (git-ignored, because they can hold customer names;
override with WORKFLOW_HANDOFFS).
Contracts live in contracts/*.contract.yaml, profiles in contracts/profiles.yaml.

Commands
  init TICKET --profile P [--environment DEV]   create the manifest for a piece of work
  template STAGE TICKET                         print a skeleton artifact for a stage
  status TICKET                                 stage table, rework log
  stage TICKET STAGE STATUS [--owner X] [--note T]
                                                set a stage status in the manifest
  rework TICKET FROM TO REASON                  send work upstream: marks TO..FROM and later
                                                stages stale; the 3rd move for a stage is refused
  validate TICKET STAGE | validate-file PATH    check an artifact against its contract
  delivery TICKET                               final gate before delivery (exit 2 if it fails)
  hook [--format stderr|claude-json]            read a tool-call JSON from stdin (edit hooks);
                                                always exits 0, never blocks

Artifacts are plain YAML with top-level keys. A field passes when it has a value that is not
empty, not a placeholder (<like-this>, TODO, TBD, FIXME). Write `none` when there is nothing.
"""
import argparse
import datetime
import json
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONTRACTS = ROOT / "contracts"
HANDOFFS = pathlib.Path(os.environ.get("WORKFLOW_HANDOFFS") or ROOT / "handoffs")
SLOT = {"grounding": "00-grounding", "design": "01-design", "proposal": "01-proposal",
        "findings": "01-findings", "implementation": "02-implementation",
        "validation": "03-validation", "delivery": "04-delivery"}
STAGE_STATUS = {"pending", "in-progress", "completed", "failed", "waived", "skipped", "stale"}
MAX_REWORK = 2
PLACEHOLDER = re.compile(r"<[a-z][a-z0-9_ -]{0,40}>|\{ticket_id\}|\bTODO\b|\bTBD\b|\bFIXME\b")
EMPTY = {"", "[]", "{}", "null", "~", '""', "''"}


# ---------- tiny parsers for the fixed shapes we write ----------

def top_level(text):
    """{key: value-text} for column-0 `key:` lines; value includes indented continuation lines."""
    out, key, buf = {}, None, []
    for line in text.splitlines():
        m = re.match(r"^([A-Za-z_][\w-]*):[ \t]*(.*)$", line)
        if m:
            if key is not None:
                out[key] = "\n".join(buf).strip()
            key, buf = m.group(1), [m.group(2)]
        elif key is not None and (line.startswith((" ", "\t", "-")) or not line.strip()):
            buf.append(line)
        elif key is not None and line.startswith("#"):
            continue
    if key is not None:
        out[key] = "\n".join(buf).strip()
    return out


def load_contract(stage):
    p = CONTRACTS / f"{stage}.contract.yaml"
    if not p.exists():
        sys.exit(f"no contract for stage '{stage}' ({p})")
    text = p.read_text(encoding="utf-8")
    c = {"stage": stage, "required": [], "allowed": {}}
    mode = None
    for line in text.splitlines():
        if re.match(r"^required_fields:", line):
            mode = "req"; continue
        if re.match(r"^allowed_values:", line):
            mode = "allowed"; continue
        if re.match(r"^[A-Za-z_]", line):
            mode = None
        if mode == "req" and re.match(r"^\s+-\s+(\S+)", line):
            c["required"].append(re.match(r"^\s+-\s+(\S+)", line).group(1))
        if mode == "allowed":
            m = re.match(r"^\s+([\w-]+):\s*(.+)$", line)
            if m:
                c["allowed"][m.group(1)] = [x.strip() for x in m.group(2).split("|")]
    return c


def profiles():
    out = {}
    for line in (CONTRACTS / "profiles.yaml").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s{2}([\w-]+):\s*(.+)$", line)
        if m:
            out[m.group(1)] = [s.strip() for s in m.group(2).split(",")]
    return out


def check_text(text, contract):
    """Return a list of problems for an artifact text against a contract dict."""
    keys = top_level(text)
    probs = []
    for f in contract["required"]:
        v = keys.get(f)
        if v is None:
            probs.append(f"missing field: {f}")
            continue
        flat = re.sub(r"^\s*-\s*", "", v.strip())
        if v.strip() in EMPTY or flat in EMPTY:
            probs.append(f"empty field: {f} (write `none` if there is nothing)")
        elif PLACEHOLDER.search(v):
            probs.append(f"unfinished placeholder in: {f}")
    for f, allowed in contract["allowed"].items():
        v = keys.get(f)
        if v and v.strip() and v.strip().split()[0].strip("\"'") not in allowed:
            probs.append(f"{f} must be one of: {' | '.join(allowed)}")
    return probs


# ---------- manifest ----------

def tdir(ticket):
    if not re.match(r"^[\w.-]+$", ticket):
        sys.exit("ticket must be a work item number or a short slug (letters, digits, - _ .)")
    return HANDOFFS / ticket


def artifact_path(ticket, stage):
    return tdir(ticket) / (SLOT[stage] + ".yaml")


def now():
    return datetime.datetime.now().replace(microsecond=0).isoformat()


def read_manifest(ticket):
    p = tdir(ticket) / "handoff-manifest.yaml"
    if not p.exists():
        sys.exit(f"no manifest: run `workflow_check.py init {ticket} --profile <profile>` first")
    text = p.read_text(encoding="utf-8")
    top = top_level(text)
    m = {"ticket_id": top.get("ticket_id", ticket), "workflow_profile": top.get("workflow_profile", ""),
         "environment": top.get("environment", ""), "status": top.get("status", ""),
         "stages": [], "rework_log": []}
    for blk in re.split(r"(?m)^\s*-\s+(?=stage:)", top.get("stages", ""))[1:]:
        d = {}
        for line in blk.splitlines():
            mm = re.match(r"^\s*([\w_]+):[ \t]*(.*)$", line)
            if mm:
                d[mm.group(1)] = mm.group(2).strip()
        m["stages"].append(d)
    for blk in re.split(r"(?m)^\s*-\s+(?=from:)", top.get("rework_log", ""))[1:]:
        d = {}
        for line in blk.splitlines():
            mm = re.match(r"^\s*([\w_]+):[ \t]*(.*)$", line)
            if mm:
                d[mm.group(1)] = mm.group(2).strip()
        m["rework_log"].append(d)
    return m


def write_manifest(m):
    L = [f"ticket_id: {m['ticket_id']}", f"workflow_profile: {m['workflow_profile']}",
         f"environment: {m['environment']}", f"status: {m['status']}", f"updated_at: {now()}", "stages:"]
    for s in m["stages"]:
        L += [f"  - stage: {s['stage']}", f"    status: {s.get('status', 'pending')}",
              f"    owner: {s.get('owner', '')}", f"    artifact: {s.get('artifact', '')}",
              f"    updated_at: {s.get('updated_at', '')}", f"    notes: {s.get('notes', '')}"]
    if m["rework_log"]:
        L.append("rework_log:")
        for r in m["rework_log"]:
            L += [f"  - from: {r['from']}", f"    to: {r['to']}",
                  f"    reason: {r.get('reason', '')}", f"    at: {r.get('at', '')}"]
    (tdir(m["ticket_id"]) / "handoff-manifest.yaml").write_text("\n".join(L) + "\n", encoding="utf-8")


def stage_of(m, name):
    for s in m["stages"]:
        if s["stage"] == name:
            return s
    sys.exit(f"stage '{name}' is not in profile '{m['workflow_profile']}'")


def manifest_problems(m):
    probs = []
    prof = profiles()
    if m["workflow_profile"] not in prof:
        return [f"workflow_profile must be one of: {', '.join(prof)}"]
    names = [s["stage"] for s in m["stages"]]
    for st in prof[m["workflow_profile"]]:
        if names.count(st) != 1:
            probs.append(f"stage '{st}' must appear exactly once in the manifest")
    for s in m["stages"]:
        if s.get("status") not in STAGE_STATUS:
            probs.append(f"stage {s['stage']}: status must be one of {sorted(STAGE_STATUS)}")
        if s.get("status") in ("waived", "skipped") and not s.get("notes"):
            probs.append(f"stage {s['stage']}: {s['status']} needs a reason in notes")
    return probs


# ---------- commands ----------

def cmd_init(a):
    prof = profiles()
    if a.profile not in prof:
        sys.exit(f"profile must be one of: {', '.join(prof)}")
    d = tdir(a.ticket)
    if (d / "handoff-manifest.yaml").exists():
        sys.exit("manifest already exists")
    d.mkdir(parents=True, exist_ok=True)
    m = {"ticket_id": a.ticket, "workflow_profile": a.profile, "environment": a.environment,
         "status": "in-progress", "rework_log": [],
         "stages": [{"stage": s, "status": "pending", "owner": "", "updated_at": "",
                     "artifact": str(artifact_path(a.ticket, s).relative_to(ROOT))
                     if artifact_path(a.ticket, s).is_relative_to(ROOT) else str(artifact_path(a.ticket, s)),
                     "notes": ""} for s in prof[a.profile]]}
    write_manifest(m)
    print(f"created {d / 'handoff-manifest.yaml'}  stages: {', '.join(prof[a.profile])}")


def cmd_template(a):
    c = load_contract(a.stage)
    print(f"ticket_id: {a.ticket}")
    for f in c["required"]:
        if f == "ticket_id":
            continue
        hint = f"  # one of: {' | '.join(c['allowed'][f])}" if f in c["allowed"] else ""
        print(f"{f}: TODO{hint}")
    print(f"# save as {artifact_path(a.ticket, a.stage)}")


def cmd_status(a):
    m = read_manifest(a.ticket)
    print(f"{m['ticket_id']}  profile={m['workflow_profile']}  env={m['environment']}  status={m['status']}")
    for s in m["stages"]:
        ex = "yes" if pathlib.Path(s.get("artifact", "")).exists() or (ROOT / s.get("artifact", "")).exists() else "no"
        print(f"  {s['stage']:<15} {s.get('status', ''):<12} artifact:{ex:<4} {s.get('notes', '')}")
    for r in m["rework_log"]:
        print(f"  rework {r['from']} -> {r['to']}: {r.get('reason', '')} ({r.get('at', '')})")


def cmd_stage(a):
    if a.status not in STAGE_STATUS:
        sys.exit(f"status must be one of {sorted(STAGE_STATUS)}")
    m = read_manifest(a.ticket)
    s = stage_of(m, a.stage)
    s["status"], s["updated_at"] = a.status, now()
    if a.owner:
        s["owner"] = a.owner
    if a.note is not None:
        s["notes"] = a.note
    if a.status == "completed":
        f = artifact_path(a.ticket, a.stage)
        if not f.exists():
            sys.exit(f"cannot complete: {f} does not exist")
        probs = check_text(f.read_text(encoding="utf-8"), load_contract(a.stage))
        if probs:
            sys.exit("cannot complete, artifact fails its contract:\n  " + "\n  ".join(probs))
    write_manifest(m)
    print(f"{a.stage}: {a.status}")


def cmd_rework(a):
    m = read_manifest(a.ticket)
    order = [s["stage"] for s in m["stages"]]
    for n in (a.src, a.dst):
        if n not in order:
            sys.exit(f"stage '{n}' is not in profile '{m['workflow_profile']}'")
    if order.index(a.dst) >= order.index(a.src):
        sys.exit("rework goes upstream: TO must come before FROM in the profile")
    used = sum(1 for r in m["rework_log"] if r["from"] == a.src)
    if used >= MAX_REWORK:
        sys.exit(f"STOP: stage '{a.src}' already went back {used} times. Show the user the rework "
                 "log and ask: the profile or the scope is probably wrong, not the next retry.")
    for s in m["stages"][order.index(a.dst):]:
        s["status"] = "in-progress" if s["stage"] == a.dst else "stale"
        s["updated_at"] = now()
    m["rework_log"].append({"from": a.src, "to": a.dst, "reason": a.reason, "at": now()})
    write_manifest(m)
    print(f"{a.src} -> {a.dst}; later stages marked stale ({used + 1}/{MAX_REWORK} for {a.src})")


def validate_file(path, stage=None):
    path = pathlib.Path(path)
    if stage is None:
        base = path.stem
        stage = next((k for k, v in SLOT.items() if v == base), None)
        if path.name == "handoff-manifest.yaml":
            return manifest_problems(read_manifest(path.parent.name))
        if stage is None:
            sys.exit(f"cannot tell the stage from file name {path.name}")
    return check_text(path.read_text(encoding="utf-8"), load_contract(stage))


def cmd_validate(a):
    f = artifact_path(a.ticket, a.stage)
    if not f.exists():
        sys.exit(f"missing: {f}")
    probs = validate_file(f, a.stage)
    print("ok" if not probs else "\n".join(probs))
    sys.exit(2 if probs else 0)


def cmd_validate_file(a):
    probs = validate_file(a.path)
    print("ok" if not probs else "\n".join(probs))
    sys.exit(2 if probs else 0)


def delivery_problems(ticket):
    m = read_manifest(ticket)
    probs = manifest_problems(m)
    if probs:
        return probs, []
    touched = []
    for s in m["stages"]:
        st = s["stage"]
        if st in ("delivery", "findings"):
            continue
        status = s.get("status")
        if status in ("waived", "skipped"):
            continue
        if status != "completed":
            probs.append(f"{st}: status is '{status}', must be completed (or waived with a reason)")
            continue
        f = artifact_path(ticket, st)
        if not f.exists():
            probs.append(f"{st}: missing artifact {f}")
            continue
        text = f.read_text(encoding="utf-8")
        probs += [f"{st}: {p}" for p in check_text(text, load_contract(st))]
        keys = top_level(text)
        if st in ("design", "proposal") and keys.get("approval", "").split()[:1] != ["approved"]:
            probs.append(f"{st}: approval is not 'approved' (the user must approve before implementation)")
        if st == "validation" and keys.get("recommendation", "").split()[:1] != ["ready_for_delivery"]:
            probs.append("validation: recommendation is not ready_for_delivery")
        if st == "implementation":
            touched = [re.sub(r"^\s*-\s*", "", x).split(" ")[0].strip(",")
                       for x in keys.get("artifacts_changed", "").splitlines() if x.strip()]
            if keys.get("environment", "").split()[:1] == ["PROD"]:
                probs.append("implementation: environment is PROD; PROD is written by CI/CD only")
    return probs, [t for t in touched if t and t.lower() != "none"]


def cmd_delivery(a):
    probs, touched = delivery_problems(a.ticket)
    if touched:
        script = pathlib.Path(__file__).resolve().parent / "learnings.py"
        knowledge = pathlib.Path(os.environ.get("KNOWLEDGE_DIR") or ROOT / "knowledge")
        if script.exists() and (knowledge / "learnings").exists():
            r = subprocess.run([sys.executable, str(script), "touches", *touched],
                               capture_output=True, text=True)
            print("Learnings that mention what you changed (read the hits before opening a PR):")
            print(r.stdout.strip() or "  (none)")
    if probs:
        print("\nNOT READY FOR DELIVERY:")
        print("\n".join("  - " + p for p in probs))
        sys.exit(2)
    print("\nready for delivery: all stages complete, approved and validated")


# ---------- hook mode ----------

DELIVERY_CMD = re.compile(r"commitToGit|git/commit|pr(?:\s+|-)create|create_pr|git\s+push|pullrequests", re.I)
HANDOFF_FILE = re.compile(r"handoffs[\\/]([\w.-]+)[\\/]((?:0\d-[a-z]+|handoff-manifest))\.yaml$")


def cmd_hook(a):
    try:
        data = json.load(sys.stdin)
    except Exception:
        return
    tool = str(data.get("tool_name") or data.get("toolName") or "")
    ti = data.get("tool_input") or data.get("toolArgs") or {}
    if isinstance(ti, str):
        try:
            ti = json.loads(ti)
        except Exception:
            ti = {"command": ti}
    path = str(ti.get("file_path") or ti.get("path") or "").replace("\\", "/")
    cmd = str(ti.get("command") or "")
    msgs = []
    m = HANDOFF_FILE.search(path) if path else None
    if m and tool.lower() in ("write", "edit", "create", "replace", "multiedit", "str_replace_editor"):
        try:
            if m.group(2) == "handoff-manifest":
                probs = manifest_problems(read_manifest(m.group(1)))
            else:
                probs = validate_file(HANDOFFS / m.group(1) / (m.group(2) + ".yaml"))
            if probs:
                msgs.append(f"[workflow-check] {m.group(2)}.yaml does not satisfy its contract yet:\n  "
                            + "\n  ".join(probs))
        except SystemExit:
            pass
    elif cmd and DELIVERY_CMD.search(cmd) and HANDOFFS.exists():
        mans = sorted(HANDOFFS.glob("*/handoff-manifest.yaml"), key=lambda p: p.stat().st_mtime)
        if mans:
            ticket = mans[-1].parent.name
            try:
                probs, _ = delivery_problems(ticket)
            except SystemExit:
                probs = []
            if probs:
                msgs.append(f"[workflow-check] delivery step for '{ticket}', but the handoff is not ready:\n  "
                            + "\n  ".join(probs)
                            + f"\n  Run: python3 {ROOT}/scripts/workflow_check.py delivery {ticket}")
    if not msgs:
        return
    text = "\n".join(msgs)
    if a.format == "claude-json":
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}))
    else:
        print(text, file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("init"); p.add_argument("ticket"); p.add_argument("--profile", required=True)
    p.add_argument("--environment", default="DEV"); p.set_defaults(f=cmd_init)
    p = sp.add_parser("template"); p.add_argument("stage"); p.add_argument("ticket"); p.set_defaults(f=cmd_template)
    p = sp.add_parser("status"); p.add_argument("ticket"); p.set_defaults(f=cmd_status)
    p = sp.add_parser("stage"); p.add_argument("ticket"); p.add_argument("stage"); p.add_argument("status")
    p.add_argument("--owner"); p.add_argument("--note"); p.set_defaults(f=cmd_stage)
    p = sp.add_parser("rework"); p.add_argument("ticket"); p.add_argument("src"); p.add_argument("dst")
    p.add_argument("reason"); p.set_defaults(f=cmd_rework)
    p = sp.add_parser("validate"); p.add_argument("ticket"); p.add_argument("stage"); p.set_defaults(f=cmd_validate)
    p = sp.add_parser("validate-file"); p.add_argument("path"); p.set_defaults(f=cmd_validate_file)
    p = sp.add_parser("delivery"); p.add_argument("ticket"); p.set_defaults(f=cmd_delivery)
    p = sp.add_parser("hook"); p.add_argument("--format", choices=["stderr", "claude-json"], default="stderr")
    p.set_defaults(f=cmd_hook)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
