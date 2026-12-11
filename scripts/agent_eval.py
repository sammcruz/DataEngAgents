#!/usr/bin/env python3
"""Measure whether changes to your agent setup help: tokens, cost and plan quality for a
fixed plan-only case (stdlib only, no network, never runs a model itself).

  usage SESSION                     token totals for one Claude Code session
  record --case ID --session SID --change "label" [--score 7/9] [--effort high]
         [--commit SHA] [--notes ..] append one run to evals/results.csv
  report [--case ID]                median per change and tokens saved vs the
                                    previous change and vs the first (baseline)

See evals/README.md for the procedure. Set AGENT_EVAL_DIR to use another folder.
"""
import argparse
import collections
import csv
import datetime
import glob
import hashlib
import json
import os
import pathlib
import re
import statistics
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
EVALS = pathlib.Path(os.environ.get("AGENT_EVAL_DIR", ROOT / "evals"))
PROJECTS = pathlib.Path.home() / ".claude" / "projects"
TOKENS = ["input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"]
SHORT = {"input_tokens": "input", "cache_creation_input_tokens": "cache_write",
         "cache_read_input_tokens": "cache_read", "output_tokens": "output"}
FIELDS = (["date", "case", "case_hash", "change", "commit", "models", "effort", "session",
           "requests", "tool_calls"] + list(SHORT.values()) +
          ["total", "cost_usd", "score", "warnings", "notes"])
# put on every answer key; split so that reading this script does not trigger it
MARKER = "EVAL-ANSWER" + "-KEY"
LIVE = re.compile(r"(?:^|[;&|]\s*)(?:fab|fntk|az)\s")


def session_files(sid):
    if not re.fullmatch(r"[A-Za-z0-9-]+", sid):
        sys.exit("session must be a session id")
    main = glob.glob(str(PROJECTS / "*" / f"{sid}.jsonl"))
    if not main:
        sys.exit(f"session not found under {PROJECTS}: {sid}")
    subs = glob.glob(str(pathlib.Path(main[0]).with_suffix("") / "subagents" / "*.jsonl"))
    return main[0], subs


def measure(sid):
    main, subs = session_files(sid)
    reqs, models, tools, prompts, live, leaked = {}, set(), set(), 0, 0, False
    for path in [main] + subs:
        with open(path, encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                m = o.get("message") or {}
                content = m.get("content")
                if o.get("type") == "user" and isinstance(content, list):
                    leaked = leaked or any(isinstance(b, dict) and b.get("type") == "tool_result"
                                           and MARKER in json.dumps(b) for b in content)
                if o.get("type") == "assistant":
                    u = m.get("usage")
                    if u and m.get("id"):
                        # one API request spans several lines: count it once
                        cur = reqs.setdefault(m["id"], dict.fromkeys(TOKENS, 0))
                        for k in TOKENS:
                            cur[k] = max(cur[k], u.get(k) or 0)
                        if m.get("model") and not m["model"].startswith("<"):
                            models.add(m["model"])
                    for b in content if isinstance(content, list) else []:
                        if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("id") not in tools:
                            tools.add(b.get("id"))
                            name = b.get("name", "")
                            cmd = (b.get("input") or {}).get("command", "")
                            if "execute_query" in name or (name == "Bash" and LIVE.search(cmd)):
                                live += 1
                elif o.get("type") == "user" and path == main and not o.get("isMeta"):
                    if isinstance(content, list):
                        content = "".join(b.get("text", "") for b in content
                                          if isinstance(b, dict) and b.get("type") == "text")
                    if content and not content.lstrip().startswith("<"):
                        prompts += 1
    tot = {SHORT[k]: sum(r[k] for r in reqs.values()) for k in TOKENS}
    warnings = []
    if prompts > 1:
        warnings.append(f"{prompts} user prompts (a clean run has 1)")
    if leaked:
        warnings.append("INVALID: the run saw an eval answer key")
    if live:
        warnings.append(f"{live} live fab/fntk/az/SQL calls (case should be offline)")
    if len(models) > 1:
        warnings.append("more than one model")
    return {**tot, "total": sum(tot.values()), "requests": len(reqs), "tool_calls": len(tools),
            "models": "+".join(sorted(models)), "warnings": "; ".join(warnings),
            "subagents": len(subs)}


def cost(m):
    """USD, only if evals/prices.json has a price for the (single) model."""
    p = EVALS / "prices.json"
    if not p.exists():
        return ""
    price = json.loads(p.read_text()).get(m["models"])
    if not price:
        return ""
    return round(sum(m[k] * price[k] for k in SHORT.values()) / 1e6, 4)


def cmd_usage(a):
    m = measure(a.session)
    for k, v in m.items():
        print(f"{k:12} {v}")
    c = cost(m)
    print(f"{'cost_usd':12} {c if c != '' else 'n/a (no price for this model in evals/prices.json)'}")


def cmd_record(a):
    case = EVALS / "cases" / f"{a.case}.md"
    if not case.exists():
        sys.exit(f"no such case file: {case}")
    if a.score and not re.fullmatch(r"\d+/\d+", a.score):
        sys.exit("--score must look like 7/9")
    out = EVALS / "results.csv"
    rows = list(csv.DictReader(out.open())) if out.exists() else []
    if any(r["session"] == a.session and r["case"] == a.case for r in rows):
        sys.exit("this session is already recorded for this case")
    m = measure(a.session)
    commit = a.commit or subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
                                        capture_output=True, text=True).stdout.strip()
    row = {**{k: m.get(k, "") for k in FIELDS},
           "date": datetime.date.today().isoformat(), "case": a.case,
           "case_hash": hashlib.sha1(case.read_bytes()).hexdigest()[:8],
           "change": a.change, "commit": commit, "effort": a.effort, "session": a.session,
           "cost_usd": cost(m), "score": a.score, "notes": a.notes}
    new = not out.exists()
    with out.open("a", newline="") as fh:
        w = csv.DictWriter(fh, FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)
    print(f"recorded {a.case} / {a.change}: total {m['total']:,} tokens")
    if m["warnings"]:
        print("WARNING (run may not be comparable): " + m["warnings"])


def cmd_report(a):
    out = EVALS / "results.csv"
    if not out.exists():
        print("no results yet")
        return
    groups = collections.OrderedDict()
    for r in csv.DictReader(out.open()):
        if a.case and r["case"] != a.case:
            continue
        # only like-for-like runs are compared
        key = (r["case"], r["case_hash"], r["models"], r["effort"])
        groups.setdefault(key, collections.OrderedDict()).setdefault(r["change"], []).append(r)
    for (case, h, models, effort), changes in groups.items():
        print(f"\n## {case} (case {h}, {models}, effort {effort or 'not recorded'})\n")
        print("| change | commit | runs | total tokens | saved vs previous | saved vs baseline "
              "| output | cost USD | score |\n|---|---|---|---|---|---|---|---|---|")
        base = prev = None
        for label, rs in changes.items():
            med = lambda k: statistics.median(float(r[k]) for r in rs)
            total = med("total")
            saved = lambda ref: "-" if ref is None else f"{ref - total:+,.0f} ({(ref - total) / ref:+.0%})"
            costs = [float(r["cost_usd"]) for r in rs if r["cost_usd"]]
            n = f"{len(rs)}" + (" (low confidence)" if len(rs) < 3 else "")
            print(f"| {label} | {rs[-1]['commit']} | {n} | {total:,.0f} | {saved(prev)} | {saved(base)} "
                  f"| {med('output'):,.0f} | {statistics.median(costs) if costs else 'n/a'} "
                  f"| {', '.join(r['score'] or '?' for r in rs)} |")
            if any(r["warnings"] for r in rs):
                print(f"| ^ warnings: {' / '.join(r['warnings'] for r in rs if r['warnings'])} |")
            base = total if base is None else base
            prev = total
    print("\nPositive = fewer tokens. A saving only counts if the score did not drop. "
          "Total mixes token types with very different prices; use cost for money.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    u = sp.add_parser("usage"); u.add_argument("session"); u.set_defaults(f=cmd_usage)
    r = sp.add_parser("record")
    r.add_argument("--case", required=True); r.add_argument("--session", required=True)
    r.add_argument("--change", required=True); r.add_argument("--score", default="")
    r.add_argument("--effort", default=""); r.add_argument("--commit", default="")
    r.add_argument("--notes", default=""); r.set_defaults(f=cmd_record)
    p = sp.add_parser("report"); p.add_argument("--case", default=""); p.set_defaults(f=cmd_report)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
