#!/usr/bin/env python3
"""Read-only collector for the daily morning check (morning-check-agent).

Gathers, for every environment, the Fabric data pipeline runs (status, scheduled
vs manual, total duration, comparison with the previous scheduled runs, failed and
skipped activities, slowest activities, consecutive failing nights) and the Azure
DevOps CI/CD runs (branch, commit, stage results and durations). Prints a short
markdown summary and writes the full JSON next to it.

Read-only by construction: it only calls `fab job run-list`, `fab get`, `fab api`
GET requests, the activity-runs *query* (a POST that reads), and ADO GET requests.
It never starts, cancels or edits anything, and it never prints the ADO PAT.

Configuration: a JSON file (default `morning-check.config.json`, git-ignored, or the path in
MORNING_CHECK_CONFIG). Copy `scripts/morning_collect.config.example.json` and fill in your own
workspace and pipeline names. The Azure DevOps PAT is read from the ADO_PAT environment variable,
never from a file, and is never printed.

Usage:
  python3 scripts/morning_collect.py
  python3 scripts/morning_collect.py --window-hours 48 --envs PROD,TEST
  python3 scripts/morning_collect.py --pipelines pl_main,pl_ingestion --no-ado
  python3 scripts/morning_collect.py --config path/to/other.config.json
"""
import argparse
import base64
import json
import os
import statistics
import subprocess
import sys
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

DEFAULT_CONFIG = os.environ.get("MORNING_CHECK_CONFIG", "morning-check.config.json")


def load_config(path):
    try:
        with open(path) as fh:
            cfg = json.load(fh)
    except (OSError, ValueError) as e:
        sys.exit(f"cannot read config {path} ({type(e).__name__}). Copy "
                 "scripts/morning_collect.config.example.json to morning-check.config.json and edit it.")
    for k in ("workspaces", "pipelines"):
        if not cfg.get(k):
            sys.exit(f"config {path}: '{k}' is required")
    cfg.setdefault("main_pipeline", cfg["pipelines"][0])
    if cfg.get("ado"):
        cfg["ado"]["pipelines"] = {int(k): v for k, v in cfg["ado"].get("pipelines", {}).items()}
    return cfg


BAD = {"Failed", "Cancelled", "Canceled", "Deduped"}
STREAK_MAX = 10  # nights to look back per failing activity (shown as "10+" when still failing at the limit)
ACT_BAD = {"Failed", "TimedOut", "Cancelled", "Canceled"}  # TimedOut counts: a step that hits a pipeline time limit is a failure


def run(cmd, stdin_json=None):
    """Run a command, return parsed JSON (or None)."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        return None
    try:
        return json.loads(r.stdout)
    except Exception:
        return None


def parse_dt(s):
    if not s:
        return None
    s = s.rstrip("Z")
    if "." in s:
        head, frac = s.split(".")
        s = head + "." + frac[:6].ljust(6, "0")  # python 3.9 needs exactly 3 or 6 digits
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


def minutes(a, b):
    return round((b - a).total_seconds() / 60, 1) if a and b else None


def fmt_dur(m):
    if m is None:
        return "-"
    h, mm = divmod(int(round(m)), 60)
    return f"{h}h {mm:02d}m" if h else f"{mm}m"


# ---------------------------------------------------------------- Fabric
def workspace_id(name):
    try:
        r = subprocess.run(["fab", "get", name, "-q", "id"], capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        return None
    v = r.stdout.strip().strip('"')
    return v if len(v) == 36 and v.count("-") == 4 else None


def list_runs(ws_name, pipeline):
    d = run(["fab", "job", "run-list", f"{ws_name}/{pipeline}.DataPipeline", "--output_format", "json"])
    if not d:
        return None
    v = d.get("result", {}).get("data", d) if isinstance(d, dict) else d
    if isinstance(v, list) and v and isinstance(v[0], list):
        v = v[0]
    out = []
    for r in v if isinstance(v, list) else []:
        s, e = parse_dt(r.get("startTimeUtc")), parse_dt(r.get("endTimeUtc"))
        out.append({
            "id": r["id"], "invoke": r.get("invokeType"), "status": r.get("status"),
            "start": r.get("startTimeUtc"), "end": r.get("endTimeUtc"),
            "minutes": minutes(s, e), "_start": s,
            "failure": ((r.get("failureReason") or {}).get("message") or "")[:700] or None,
        })
    return out


def activity_runs(ws_id, run_id, cache):
    """All activity runs of a pipeline run, children of Execute Pipeline activities included."""
    if run_id in cache:
        return cache[run_id]
    acts, token = [], None
    for _ in range(50):  # follow continuationToken until the service has no more pages
        body = {"filters": [], "orderBy": [{"orderBy": "ActivityRunStart", "order": "ASC"}],
                "lastUpdatedAfter": "2020-01-01T00:00:00Z", "lastUpdatedBefore": "2100-01-01T00:00:00Z"}
        if token:
            body["continuationToken"] = token
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(body, f)
            path = f.name
        try:
            d = run(["fab", "api", "-X", "post", f"workspaces/{ws_id}/datapipelines/pipelineruns/{run_id}/queryactivityruns",
                     "-i", path])
        finally:
            os.unlink(path)
        if not d or d.get("status_code") != 200:
            break
        t = d["text"]
        acts.extend(t.get("value", []) if isinstance(t, dict) else t)
        token = t.get("continuationToken") if isinstance(t, dict) else None
        if not token:
            break
    cache[run_id] = acts
    return acts


def flatten(ws_id, run_id, cache, depth=0, parent=""):
    out = []
    for a in activity_runs(ws_id, run_id, cache):
        child = None
        if a.get("activityType") in ("InvokePipeline", "ExecutePipeline"):  # Fabric: output.id is the child run id
            o = a.get("output") or {}
            child = o.get("id") or o.get("pipelineRunId")
        name = f"{parent}{a.get('activityName')}"
        err = (a.get("error") or {}).get("message") or ""
        out.append({
            "name": name, "type": a.get("activityType"), "status": a.get("status"),
            "start": a.get("activityRunStart"), "end": a.get("activityRunEnd"),
            "minutes": round((a.get("durationInMs") or 0) / 60000, 1),
            "error": err[:600] or None, "child_run": child,
        })
        if child and depth < 3:
            out.extend(flatten(ws_id, child, cache, depth + 1, parent=name + " > "))
    return out


def summarize_activities(acts):
    failed, seen = [], {}
    for a in acts:  # retries repeat the same activity: keep one row with a count
        if a["status"] in ACT_BAD:
            k = (a["name"], a["status"])
            if k in seen:
                seen[k]["attempts"] += 1
            else:
                a["attempts"] = 1
                seen[k] = a
                failed.append(a)
    skipped = [a for a in acts if a["status"] in ("Skipped",)]
    leaf = [a for a in acts if not a["child_run"] and a["type"] not in ("InvokePipeline", "ExecutePipeline")]
    slow = sorted(leaf, key=lambda a: a["minutes"], reverse=True)[:5]
    return {"count": len(acts), "failed": failed, "skipped_count": len(skipped),
            "skipped": [a["name"] for a in skipped][:40],
            "slowest": [{"name": a["name"], "minutes": a["minutes"]} for a in slow]}


def check_pipeline(env, ws_name, ws_id, pipeline, now, window_h, history, with_acts, cache):
    runs = list_runs(ws_name, pipeline)
    if runs is None:
        return {"env": env, "pipeline": pipeline, "error": "could not list runs (item missing or no access)"}
    runs.sort(key=lambda r: r["_start"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    sched = [r for r in runs if r["invoke"] == "Scheduled"]
    window_start = now - timedelta(hours=window_h)
    in_window = [r for r in runs if r["_start"] and r["_start"] >= window_start]
    latest_sched = sched[0] if sched else None

    # Comparison with the previous scheduled, finished runs.
    ref = None
    if latest_sched:
        prev = [r["minutes"] for r in sched[1:history + 1] if r["status"] == "Completed" and r["minutes"]]
        if prev:
            med = statistics.median(prev)
            m = latest_sched["minutes"]
            ref = {"median_minutes": round(med, 1), "n": len(prev),
                   "slow": bool(m and (m > 1.5 * med or m - med > 30))}

    streak = 0
    for r in sched:
        if r["status"] in BAD:
            streak += 1
        else:
            break

    detail = {}
    if with_acts:
        targets = {}
        for r in ([latest_sched] if latest_sched else []) + in_window[:3]:
            targets[r["id"]] = r
        for rid, r in targets.items():
            acts = flatten(ws_id, rid, cache)
            detail[rid] = summarize_activities(acts)
        if latest_sched and latest_sched["id"] in detail:
            d0 = detail[latest_sched["id"]]
            d0["run_in_progress"] = latest_sched["status"] in ("InProgress", "NotStarted", "Queued")
            # Streak per activity name (not "any of them"): count back through earlier scheduled runs.
            tracked = {a["name"]: 1 for a in d0["failed"]}
            alive = set(tracked)
            checked = 0
            for r in sched[1:STREAK_MAX + 1]:
                if not alive:
                    break
                failed_then = {a["name"] for a in flatten(ws_id, r["id"], cache) if a["status"] in ACT_BAD}
                checked += 1
                for n in list(alive):
                    if n in failed_then:
                        tracked[n] += 1
                    else:
                        alive.discard(n)
            d0["consecutive_nights_failing_by_activity"] = {
                n: (f"{c}+" if n in alive and checked >= STREAK_MAX else c) for n, c in tracked.items()}
            # Fabric does not list activities that never started: compare with the last Completed scheduled run.
            ref_run = next((r for r in sched[1:] if r["status"] == "Completed"), None)
            if ref_run and not d0["run_in_progress"]:  # a run still going has not started everything yet
                names_ref = {a["name"] for a in flatten(ws_id, ref_run["id"], cache)}
                names_now = {a["name"] for a in flatten(ws_id, latest_sched["id"], cache)}
                d0["did_not_start_vs_last_completed"] = sorted(names_ref - names_now)[:60]
                d0["compared_with_run"] = ref_run["id"]

    for r in runs:
        r.pop("_start", None)
    for r in runs:
        if r["id"] in detail:
            r["activities"] = detail[r["id"]]
    keep = {r["id"] for r in in_window} | ({latest_sched["id"]} if latest_sched else set())
    recent = [r for r in runs if r["id"] in keep]
    return {"env": env, "pipeline": pipeline, "latest_scheduled_id": latest_sched["id"] if latest_sched else None,
            "consecutive_failed_scheduled_runs": streak, "vs_typical": ref,
            "runs": recent, "no_scheduled_run_in_window": not any(
                r["invoke"] == "Scheduled" and r["id"] in {x["id"] for x in in_window} for r in runs)}


# ---------------------------------------------------------------- ADO
def ado_collect(cfg, now, window_h):
    a = cfg["ado"]
    pat = os.environ.get("ADO_PAT")
    if not pat:
        return {"error": "ADO_PAT is not set in the environment; Azure DevOps runs were not collected"}
    auth = "Basic " + base64.b64encode((":" + pat).encode()).decode()

    def get(url):
        req = urllib.request.Request(url, headers={"Authorization": auth})
        return json.loads(urllib.request.urlopen(req, timeout=60).read())

    base = f"https://dev.azure.com/{a['org']}/{a['project']}/_apis"
    out = []
    since = now - timedelta(hours=window_h)
    for pid, label in a["pipelines"].items():
        try:
            runs = get(f"{base}/pipelines/{pid}/runs?api-version=7.1")["value"]
        except Exception as e:
            out.append({"pipeline": pid, "label": label, "error": type(e).__name__})
            continue
        for r in runs[:6]:
            created = parse_dt(r["createdDate"])
            if created < since and r is not runs[0]:
                continue
            fin = parse_dt(r.get("finishedDate"))
            try:  # the pipelines API omits branch and commit; the build record has them
                b = get(f"{base}/build/builds/{r['id']}?api-version=7.1")
            except Exception:
                b = {}
            item = {"pipeline": pid, "label": label, "run": r["id"], "state": r["state"], "result": r.get("result"),
                    "created": r["createdDate"], "finished": r.get("finishedDate"),
                    "minutes": minutes(created, fin), "branch": (b.get("sourceBranch") or "").replace("refs/heads/", ""),
                    "commit": (b.get("sourceVersion") or "")[:8],
                    "triggered_by": (b.get("requestedFor") or {}).get("displayName"), "stages": []}
            try:
                tl = get(f"{base}/build/builds/{r['id']}/timeline?api-version=7.1")["records"]
                for rec in tl:
                    if rec["type"] == "Stage":
                        item["stages"].append({"name": rec["name"], "result": rec.get("result"), "state": rec.get("state"),
                                               "minutes": minutes(parse_dt(rec.get("startTime")), parse_dt(rec.get("finishTime")))})
            except Exception:
                pass
            out.append(item)
    return {"runs": out}


# ---------------------------------------------------------------- main
def md_summary(res):
    L = [f"# Morning check data - generated {res['generated_utc']} (window {res['window_hours']} h)", ""]
    L.append("| Env | Pipeline | Last scheduled run | Status | Start (UTC) | Duration | vs typical | Failed activities | Failing nights |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for p in res["fabric"]:
        if p.get("error"):
            L.append(f"| {p['env']} | {p['pipeline']} | - | {p['error']} | | | | | |")
            continue
        r = next((x for x in p["runs"] if x["id"] == p["latest_scheduled_id"]), None)
        if not r:
            # Child pipelines (started by the main pipeline) have no schedule of their own; only list them when they ran.
            if p["pipeline"] == res["main_pipeline"]:
                L.append(f"| {p['env']} | {p['pipeline']} | NO SCHEDULED RUN FOUND | | | | | | |")
            continue
        acts = r.get("activities", {})
        nf = len(acts.get("failed", []))
        vt = p["vs_typical"]
        vts = "-" if not vt else (f"{vt['median_minutes']:.0f}m median" + (" SLOW" if vt["slow"] else ""))
        by = acts.get("consecutive_nights_failing_by_activity", {})
        nights = max((int(str(v).rstrip("+")) for v in by.values()), default="")
        if acts.get("run_in_progress"):
            vts += " (RUN STILL IN PROGRESS, partial)"
        L.append(f"| {p['env']} | {p['pipeline']} | {r['id'][:8]} | {r['status']} | {r['start'][:16]} | {fmt_dur(r['minutes'])} | {vts} | {nf} | {nights} |")
    L.append("")
    L.append("## Manual runs and other runs in the window")
    for p in res["fabric"]:
        for r in p.get("runs", []):
            if r["id"] != p.get("latest_scheduled_id"):
                L.append(f"- {p['env']} {p['pipeline']} {r['id'][:8]} {r['invoke']} {r['status']} {r['start'][:16]} {fmt_dur(r['minutes'])}")
    L.append("")
    L.append(f"Note: child pipelines started by {res['main_pipeline']} report invokeType Manual; judge them through {res['main_pipeline']}'s activities below.")
    L.append("")
    L.append("## Failed, timed-out or cancelled activities (latest scheduled runs, children included)")
    for p in res["fabric"]:
        r = next((x for x in p.get("runs", []) if x["id"] == p.get("latest_scheduled_id")), None)
        if not r:
            continue
        for a in r.get("activities", {}).get("failed", []):
            n = r["activities"]["consecutive_nights_failing_by_activity"].get(a["name"], "?")
            L.append(f"- {p['env']} {a['name']} [{a['status']}{' x' + str(a['attempts']) if a['attempts'] > 1 else ''}] failing {n} night(s) ({a['type']}, {a['minutes']}m): {(a['error'] or '')[:300]}")
        if r["status"] in BAD and r.get("failure") and not r.get("activities", {}).get("failed"):
            L.append(f"- {p['env']} {p['pipeline']}: {r['failure'][:300]}")
    L.append("")
    L.append("## Activities that did not start (present in the last Completed scheduled run, missing now)")
    for p in res["fabric"]:
        r = next((x for x in p.get("runs", []) if x["id"] == p.get("latest_scheduled_id")), None)
        miss = (r or {}).get("activities", {}).get("did_not_start_vs_last_completed")
        if miss:
            L.append(f"- {p['env']} {p['pipeline']}: {', '.join(miss[:15])}{' ...' if len(miss) > 15 else ''}")
    L.append("")
    L.append("## CI/CD (Azure DevOps)")
    ado = res.get("ado") or {}
    if ado.get("error"):
        L.append(f"- not collected: {ado['error']}")
    for r in ado.get("runs", []):
        if r.get("error"):
            L.append(f"- pipeline {r['pipeline']}: {r['error']}")
            continue
        st = ", ".join(f"{s['name']}={s['result'] or s['state']} ({fmt_dur(s['minutes'])})" for s in r["stages"])
        L.append(f"- pipeline {r['pipeline']} run {r['run']} {r['state']}/{r['result']} {r['branch']}@{r['commit']} "
                 f"{r['created'][:16]} {fmt_dur(r['minutes'])} by {r.get('triggered_by')} [{st}]")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=DEFAULT_CONFIG, help="JSON config (default: %(default)s)")
    ap.add_argument("--window-hours", type=int, default=24)
    ap.add_argument("--history", type=int, default=7, help="previous scheduled runs used for the typical duration")
    ap.add_argument("--envs", default="DEV,TEST,PROD")
    ap.add_argument("--pipelines", help="comma list, default: the config's list")
    ap.add_argument("--no-activities", action="store_true")
    ap.add_argument("--no-ado", action="store_true")
    ap.add_argument("--out", help="JSON output path (default: a temp file, path is printed)")
    args = ap.parse_args()

    cfg = load_config(args.config)
    envs = [e for e in args.envs.split(",") if e in cfg["workspaces"]]
    pipes = args.pipelines.split(",") if args.pipelines else cfg["pipelines"]
    now = datetime.now(timezone.utc)

    ids = {}
    with ThreadPoolExecutor(max_workers=3) as ex:
        for env, wid in zip(envs, ex.map(lambda e: workspace_id(cfg["workspaces"][e]), envs)):
            ids[env] = wid
    cache = {}
    jobs = [(env, p) for env in envs for p in pipes if ids.get(env)]
    def one(ep):
        try:
            return check_pipeline(ep[0], cfg["workspaces"][ep[0]], ids[ep[0]], ep[1], now,
                                  args.window_hours, args.history, not args.no_activities, cache)
        except Exception as e:  # one broken pipeline must not hide the others
            return {"env": ep[0], "pipeline": ep[1], "error": f"{type(e).__name__}: {e}"}

    with ThreadPoolExecutor(max_workers=4) as ex:
        fabric = list(ex.map(one, jobs))
    for env in envs:
        if not ids.get(env):
            fabric.append({"env": env, "pipeline": "(all)", "error": "workspace id not found; check `fab auth login`"})
    res = {"main_pipeline": cfg["main_pipeline"], "generated_utc": now.strftime("%Y-%m-%d %H:%M"), "window_hours": args.window_hours,
           "fabric": fabric, "ado": None if args.no_ado else ado_collect(cfg, now, args.window_hours)}

    out = args.out or os.path.join(tempfile.gettempdir(), f"morning_{now:%Y%m%d_%H%M}.json")
    json.dump(res, open(out, "w"), indent=1)
    print(md_summary(res))
    print(f"\nFull JSON: {out}")


if __name__ == "__main__":
    sys.exit(main())
