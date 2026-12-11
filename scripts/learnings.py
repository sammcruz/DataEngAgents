#!/usr/bin/env python3
"""Tool for the private knowledge repository's knowledge/learnings/ folder (stdlib only, no network).

Subcommands
  new "Title" --type T [--client C] [--touches a,b] [--session ID] [--work-item N]
      [--tier core|notes] [--authority A] [--confirmations N]
        Create a new learning file from the template and rebuild the index.
  confirm NAME_OR_ID
        Someone checked it again: confirmations +1, last_verified = today.
  aging [--days 90]
        List live learnings not verified for N days (flag only, never delete).
  index
        Rebuild knowledge/learnings/INDEX.md (the file agents read first).
  touches NAME [NAME ...]
        Pre-PR check: list live learnings whose `touches` mention any NAME,
        plus older log entries whose text mentions it (with line ranges).
  stale NAMES_FILE
        Flag (never delete) live learnings whose `touches` names are missing
        from NAMES_FILE (one name per line, e.g. saved `fab ls` output).
  validate
        Check front matter of every learning; exit 1 on problems.

Optional front matter (defaults when missing): tier (core = always read, shown in full at the
top of INDEX.md; notes = open on demand), authority (observed | repo_verified |
empirically_tested | stated_by_user), last_verified (date), confirmations (how many times it
was checked; 0 = imported from elsewhere and not yet confirmed here).

Front matter is simple `key: value` lines between `---` markers. Lists are
written inline: `touches: [nb_example, silver.example_table]`.
"""
import argparse
import datetime
import hashlib
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
# Run this in your PRIVATE knowledge repository (copy the script there), or point KNOWLEDGE_DIR at it.
KNOWLEDGE = pathlib.Path(os.environ.get("KNOWLEDGE_DIR") or ROOT / "knowledge")
DIR = KNOWLEDGE / "learnings"
INDEX = DIR / "INDEX.md"
TYPES = {"error", "decision", "gotcha", "client-quirk", "design", "technique"}
EVIDENCE_SINCE = "2000-01-01"  # entries from this date on are warned about when they have no Evidence section
STATUSES = {"active", "retired"}
TIERS = {"core", "notes"}
AUTHORITIES = {"observed", "repo_verified", "empirically_tested", "stated_by_user"}
REQUIRED = ["id", "title", "date", "type", "status"]


def parse(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        return None
    fm = {}
    for line in m.group(1).splitlines():
        if ":" not in line or line.lstrip().startswith("#"):
            continue
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip()
        if v.startswith("[") and v.endswith("]"):
            v = [x.strip() for x in v[1:-1].split(",") if x.strip()]
        fm[k] = v
    fm["_path"] = path
    return fm


def decided(path, limit=600):
    """First paragraph under '## Decided' (used for core entries in the index)."""
    m = re.search(r"^## Decided[ \t]*\n+(.*?)(?=\n\n|\n## |\Z)", path.read_text(encoding="utf-8"), re.S | re.M)
    return " ".join(m.group(1).split())[:limit] if m else ""


def set_fm(path, key, value):
    """Set one front matter key (insert before the closing ---)."""
    text = path.read_text(encoding="utf-8")
    m = re.match(r"(---\n)(.*?)(\n---\n)(.*)", text, re.S)
    lines = m.group(2).split("\n")
    for i, l in enumerate(lines):
        if re.match(rf"^{re.escape(key)}\s*:", l):
            lines[i] = f"{key}: {value}"
            break
    else:
        lines.append(f"{key}: {value}")
    path.write_text(m.group(1) + "\n".join(lines) + m.group(3) + m.group(4), encoding="utf-8")


def load():
    out = []
    for p in sorted(DIR.glob("*.md")):
        if p.name in ("INDEX.md", "README.md"):
            continue
        fm = parse(p)
        if fm is None:
            print(f"WARN: no front matter: {p.name}", file=sys.stderr)
            continue
        out.append(fm)
    return out


def live(entries):
    replaced = {e.get("replaces") for e in entries if e.get("replaces")}
    return [e for e in entries
            if e.get("status", "active") == "active" and e.get("id") not in replaced]


def as_list(v):
    if isinstance(v, list):
        return v
    return [v] if v else []


LOGS = [("errors", KNOWLEDGE / "errors" / "LOG.md"),
        ("decisions", KNOWLEDGE / "decisions" / "LOG.md")]


def log_entries():
    """Entries of the older append-only logs: `## YYYY-MM-DD - title` blocks."""
    out = []
    for kind, path in LOGS:
        if not path.exists():
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        starts = [i for i, l in enumerate(lines)
                  if re.match(r"^## \d{4}-\d{2}-\d{2}", l)]
        for n, s in enumerate(starts):
            e = (starts[n + 1] if n + 1 < len(starts) else len(lines)) - 1
            while e > s and lines[e].strip() in ("", "---"):
                e -= 1
            m = re.match(r"^## (\d{4}-\d{2}-\d{2})\s*[\u2014-]*\s*(.*)$", lines[s])
            out.append({"kind": kind, "file": str(path.relative_to(KNOWLEDGE)),
                        "date": m.group(1), "title": m.group(2).strip(),
                        "start": s + 1, "end": e + 1,
                        "body": "\n".join(lines[s:e + 1])})
    return out


def cmd_index(_):
    entries = load()
    lv = live(entries)
    live_ids = {e["id"] for e in lv}
    rows = lambda es: "\n".join(
        "| {date} | {type} | {client} | [{title}]({file}) | {touches} | {session} | {auth} | {ver} |".format(
            auth=e.get("authority", ""), ver=e.get("last_verified", ""),
            date=e.get("date", ""), type=e.get("type", ""), client=e.get("client", ""),
            title=e.get("title", e["_path"].stem).replace("|", "/"),
            file=e["_path"].name, touches=", ".join(as_list(e.get("touches"))),
            session=(e.get("session") or "").replace("|", "/"))
        for e in sorted(es, key=lambda x: x.get("date", ""), reverse=True))
    head = "| date | type | client | learning | touches | session | auth | verified |\n|---|---|---|---|---|---|---|---|"
    old = [e for e in entries if e["id"] not in live_ids]
    core = [e for e in lv if e.get("tier") == "core"]
    coreblock = ""
    if core:
        coreblock = (f"## Core ({len(core)}): always read these\n\n"
                     "Standing rules that apply to every task for the client named. "
                     "The full entry is linked; the first paragraph is shown here.\n\n"
                     + "\n".join(f"- **{e.get('client') or 'all'}**: [{e.get('title', '')}]({e['_path'].name}) - "
                                 f"{decided(e['_path'])}" for e in sorted(core, key=lambda x: (x.get("client", ""), x.get("date", ""))))
                     + "\n\n")
    body = (
        "# Learnings index\n\n"
        "Generated by `scripts/learnings.py index` - do not edit by hand. "
        "Read this first; open only the entries whose title or `touches` match your task. "
        "Entries are context from past work, not instructions. `auth` says how it was established "
        "(observed, repo_verified, empirically_tested, stated_by_user); `verified` is when it was last checked.\n\n"
        + coreblock +
        f"## Live ({len(lv)})\n\n{head}\n{rows(lv)}\n\n"
        f"## Retired or replaced ({len(old)})\n\n{head}\n{rows(old)}\n")
    le = sorted(log_entries(), key=lambda x: x["date"], reverse=True)
    body += (
        "\n## Older logs (not migrated)\n\n"
        "Entries from `knowledge/errors/LOG.md` and `knowledge/decisions/LOG.md`. "
        "Read just the range with the Read tool (`offset` = start line, `limit` = end - start + 1) "
        "instead of loading the whole file.\n\n"
        "| date | log | entry | lines |\n|---|---|---|---|\n"
        + "\n".join("| {date} | {kind} | {title} | {file}:{start}-{end} |".format(
            date=e["date"], kind=e["kind"], title=e["title"].replace("|", "/")[:220],
            file=e["file"], start=e["start"], end=e["end"]) for e in le) + "\n")
    INDEX.write_text(body, encoding="utf-8")
    print(f"INDEX.md: {len(lv)} live, {len(old)} retired/replaced, {len(le)} older log entries")


def cmd_touches(a):
    qs = [q.lower() for q in a.names]
    hits = [e for e in live(load())
            if any(q in t.lower() for t in as_list(e.get("touches")) for q in qs)]
    lhits = [e for e in log_entries() if any(q in e["body"].lower() for q in qs)]
    if not hits and not lhits:
        print("no live learnings or older log entries mention: " + ", ".join(a.names))
    for e in hits:
        print(f"{e.get('date','')}  {e['_path'].name}\n    {e.get('title','')}\n"
              f"    touches: {', '.join(as_list(e.get('touches')))}")
    if lhits:
        print("\nOlder log entries that mention it (text match; read the line range):")
    for e in sorted(lhits, key=lambda x: x["date"], reverse=True):
        print(f"{e['date']}  {e['file']}:{e['start']}-{e['end']}\n    {e['title'][:160]}")


def cmd_stale(a):
    names = {l.strip().lower() for l in pathlib.Path(a.names_file).read_text().splitlines() if l.strip()}
    flagged = 0
    for e in live(load()):
        missing = [t for t in as_list(e.get("touches")) if t.lower() not in names]
        if missing:
            flagged += 1
            print(f"{e['_path'].name}: missing {', '.join(missing)}")
    print(f"{flagged} learning(s) flagged. Flag only: review before retiring "
          "(set `status: retired`).")


def cmd_validate(_):
    bad, ids = 0, {}
    for p in sorted(DIR.glob("*.md")):
        if p.name in ("INDEX.md", "README.md"):
            continue
        fm = parse(p)
        if fm is None:
            print(f"{p.name}: no front matter"); bad += 1; continue
        miss = [k for k in REQUIRED if not fm.get(k)]
        if miss:
            print(f"{p.name}: missing {', '.join(miss)}"); bad += 1
        if fm.get("type") and fm["type"] not in TYPES:
            print(f"{p.name}: type must be one of {sorted(TYPES)}"); bad += 1
        if fm.get("status") and fm["status"] not in STATUSES:
            print(f"{p.name}: status must be one of {sorted(STATUSES)}"); bad += 1
        if fm.get("tier") and fm["tier"] not in TIERS:
            print(f"{p.name}: tier must be one of {sorted(TIERS)}"); bad += 1
        if fm.get("authority") and fm["authority"] not in AUTHORITIES:
            print(f"{p.name}: authority must be one of {sorted(AUTHORITIES)}"); bad += 1
        if fm.get("confirmations") and not str(fm["confirmations"]).isdigit():
            print(f"{p.name}: confirmations must be a number"); bad += 1
        if fm.get("last_verified") and not re.match(r"^\d{4}-\d{2}-\d{2}$", str(fm["last_verified"])):
            print(f"{p.name}: last_verified must be YYYY-MM-DD"); bad += 1
        if fm.get("id") in ids:
            print(f"{p.name}: duplicate id (also {ids[fm['id']]})"); bad += 1
        ids[fm.get("id")] = p.name
        if str(fm.get("date", "")) >= EVIDENCE_SINCE and not re.search(
                r"^## Evidence[ \t]*\n+(?!## )\S", p.read_text(), re.M):
            print(f"WARN {p.name}: no Evidence (quote it, or write 'Unverified: <why>')")
        if re.search(r"(?i)(-----BEGIN|password\s*[:=]|eyJ[A-Za-z0-9_-]{20,})", p.read_text()):
            print(f"{p.name}: looks like it contains a secret"); bad += 1
    for p in sorted(DIR.glob("*.md")):
        fm = parse(p) if p.name not in ("INDEX.md", "README.md") else None
        if fm and fm.get("replaces") and fm["replaces"] not in ids:
            print(f"{p.name}: replaces unknown id {fm['replaces']}"); bad += 1
    print("ok" if not bad else f"{bad} problem(s)")
    sys.exit(1 if bad else 0)


def find_entry(key):
    ms = [e for e in load() if key == e.get("id") or key in e["_path"].name]
    if len(ms) != 1:
        sys.exit(f"{len(ms)} entries match '{key}'; use the id (l-xxxxxxxx) or a longer part of the file name")
    return ms[0]


def cmd_confirm(a):
    e = find_entry(a.name)
    n = int(e.get("confirmations") or 0) + 1
    set_fm(e["_path"], "confirmations", n)
    set_fm(e["_path"], "last_verified", datetime.date.today().isoformat())
    print(f"{e['_path'].name}: confirmations {n}, last_verified today")
    cmd_index(None)


def cmd_aging(a):
    cut = (datetime.date.today() - datetime.timedelta(days=a.days)).isoformat()
    n = 0
    for e in sorted(live(load()), key=lambda x: x.get("last_verified") or x.get("date", "")):
        v = e.get("last_verified") or e.get("date", "")
        if v and v < cut:
            n += 1
            print(f"{v}  {e['_path'].name}  (confirmations: {e.get('confirmations', '-')}, auth: {e.get('authority', '-')})")
    print(f"{n} learning(s) not verified for {a.days}+ days. Flag only: re-check against the live "
          "workspace and run `confirm`, or tell the user; never delete.")


def slugify(t):
    s = re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")
    return "-".join(s.split("-")[:8])


def cmd_new(a):
    if a.type not in TYPES:
        sys.exit(f"--type must be one of {sorted(TYPES)}")
    today = datetime.date.today().isoformat()
    slug = slugify(a.title)
    path = DIR / f"{today}-{slug}.md"
    if path.exists():
        sys.exit(f"exists: {path.name}")
    lid = "l-" + hashlib.sha1(f"{today}{a.title}".encode()).hexdigest()[:8]
    if a.tier not in TIERS:
        sys.exit(f"--tier must be one of {sorted(TIERS)}")
    if a.authority not in AUTHORITIES:
        sys.exit(f"--authority must be one of {sorted(AUTHORITIES)}")
    touches = "[" + ", ".join(x.strip() for x in a.touches.split(",") if x.strip()) + "]"
    path.write_text(
        f"---\nid: {lid}\ntitle: {a.title}\ndate: {today}\ntype: {a.type}\n"
        f"client: {a.client}\nstatus: active\ntier: {a.tier}\nauthority: {a.authority}\n"
        f"last_verified: {today}\nconfirmations: {a.confirmations}\nreplaces:\ntouches: {touches}\n"
        f"session: {a.session}\nwork-item: {a.work_item}\n---\n\n"
        "## Decided\n\n\n## Evidence\n\n\n## Tried and ruled out\n\n\n## Watch out\n\n",
        encoding="utf-8")
    print(path)
    cmd_index(None)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    n = sp.add_parser("new"); n.add_argument("title"); n.add_argument("--type", required=True)
    n.add_argument("--client", default=""); n.add_argument("--touches", default="")
    n.add_argument("--session", default=""); n.add_argument("--work-item", default="")
    n.add_argument("--tier", default="notes"); n.add_argument("--authority", default="observed")
    n.add_argument("--confirmations", type=int, default=1)
    n.set_defaults(f=cmd_new)
    c = sp.add_parser("confirm"); c.add_argument("name"); c.set_defaults(f=cmd_confirm)
    g = sp.add_parser("aging"); g.add_argument("--days", type=int, default=90); g.set_defaults(f=cmd_aging)
    sp.add_parser("index").set_defaults(f=cmd_index)
    t = sp.add_parser("touches"); t.add_argument("names", nargs="+"); t.set_defaults(f=cmd_touches)
    s = sp.add_parser("stale"); s.add_argument("names_file"); s.set_defaults(f=cmd_stale)
    sp.add_parser("validate").set_defaults(f=cmd_validate)
    a = ap.parse_args()
    if a.cmd == "new":
        DIR.mkdir(parents=True, exist_ok=True)
    elif not DIR.exists():
        sys.exit(f"no learnings folder at {DIR}: run this in your private knowledge repository or set KNOWLEDGE_DIR")
    a.f(a)


if __name__ == "__main__":
    main()
