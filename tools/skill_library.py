#!/usr/bin/env python3
"""Keep one index of every skill: shelves first, then each skill's "for" and "not for".

Skills stay flat in skills/<name>/; shelves are virtual. Hand-edited data lives
in skill-library.json; this tool generates SKILLS-INDEX.md from it (details in
SHARING.md).

Usage:
  python3 tools/skill_library.py build [--dry-run] [--no-fetch] [--vendor DIR]
  python3 tools/skill_library.py check [--no-fetch] [--vendor DIR]
  python3 tools/skill_library.py hub --hub DIR [--state FILE]

  build  writes SKILLS-INDEX.md; adds unknown skills to skill-library.json
         (print "new"), marks vanished ones (print "gone")
  check  exit 1 if the index is stale, a skill is unsorted, a not_for is TODO
         or a shelf is unknown (used by CI)
  hub    copies the index into the hub as 00-SKILLS-INDEX.md and prints "new" /
         "removed" for skills that appeared or vanished since the last run
  --roots DIR...  use these skill folders instead of the repo + shared-skills.json
                  (NAME=DIR sets the source name; used by tests)

Python 3.9 compatible, standard library only.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sync_skills as ss  # noqa: E402

REPO = ss.REPO
DATA = REPO / "skill-library.json"
INDEX = REPO / "SKILLS-INDEX.md"
DEFAULT_STATE = "~/.agents/.skills-seen.json"
HUB_INDEX_NAME = "00-SKILLS-INDEX.md"


def discover(args: argparse.Namespace, log: List[str]) -> Tuple[Dict[str, Path], Dict[str, str]]:
    """Return skill name -> folder and skill name -> source label ('own' or source name)."""
    skills = {}  # type: Dict[str, Path]
    origin = {}  # type: Dict[str, str]
    if args.roots:
        for r in args.roots:
            label, _, d = r.partition("=") if "=" in r else ("own", "", r)
            for name, path in ss.skills_in(Path(d)).items():
                skills[name] = path
                origin[name] = label
        return skills, origin
    cfg = json.loads(ss.CONFIG.read_text())
    vendor = Path(args.vendor).expanduser() if args.vendor else ss.expand(cfg["vendor_dir"], Path.home())
    raw = {}  # type: Dict[str, str]
    skills = ss.collect(cfg, vendor, not args.no_fetch, False, log, raw)
    origin = {n: ("own" if raw[n] == "javali-skills" else raw[n]) for n in skills}
    return skills, origin


def description(skill_md: Path) -> str:
    text = skill_md.read_text(errors="replace")
    m = re.search(r"^description:\s*(.*?)(?=^[A-Za-z][\w-]*:|^---)", text, re.S | re.M)
    d = " ".join(m.group(1).split()).strip("\"'") if m else ""
    return d


def short_for(desc: str, limit: int = 15) -> str:
    first = re.split(r"(?<=[.!?])\s", desc, maxsplit=1)[0].rstrip(".")
    words = first.split()
    if len(words) > limit:
        first = " ".join(words[:limit]) + "..."
    return first or "TODO"


def load(path: Path) -> dict:
    return json.loads(path.read_text())


def save(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def esc(s: str) -> str:
    return s.replace("|", "\\|")


def render(data: dict, present: Dict[str, str], today: Optional[datetime.date]) -> str:
    """Build the index text. today=None leaves out the New section (used by check)."""
    shelves = data["shelves"]
    entries = {n: e for n, e in data["skills"].items() if n in present}
    out = ["# Skills index", "",
           "Read this first. Pick a shelf, then a skill. Full audit/source details: CATALOG.md.", ""]
    if today is not None:
        days = int(data.get("new_days", 14))
        new = sorted(n for n, e in entries.items()
                     if 0 <= (today - datetime.date.fromisoformat(e["added"])).days <= days)
        out.append("## New (last {} days)".format(days))
        out.append("")
        out.append(", ".join("`{}`".format(n) for n in new) if new else "none")
        out.append("")
    out += ["## Shelves", "", "| Shelf | About | Skills |", "|---|---|---|"]
    for s in shelves:
        n = sum(1 for e in entries.values() if e["shelf"] == s["id"])
        out.append("| {} | {} | {} |".format(esc(s["title"]), esc(s["about"]), n))
    known = {s["id"] for s in shelves}
    extra = sorted({e["shelf"] for e in entries.values()} - known)
    for sid in extra:
        out.append("| {} | not a known shelf | {} |".format(
            sid, sum(1 for e in entries.values() if e["shelf"] == sid)))
    out.append("")
    for s in shelves + [{"id": x, "title": x} for x in extra]:
        mine = sorted(n for n, e in entries.items() if e["shelf"] == s["id"])
        if not mine:
            continue
        out += ["## {}".format(s["title"]), "", "| Skill | For | Not for | Source |", "|---|---|---|---|"]
        for n in mine:
            e = entries[n]
            out.append("| `{}` | {} | {} | {} |".format(n, esc(e["for"]), esc(e["not_for"]), esc(present[n])))
        out.append("")
    return "\n".join(out)


def strip_new(text: str) -> str:
    return re.sub(r"## New \(last.*?(?=^## )", "", text, flags=re.S | re.M)


def sync_data(data: dict, skills: Dict[str, Path], origin: Dict[str, str],
              today: datetime.date) -> List[str]:
    """Add entries for unknown skills, flag vanished ones. Returns event lines."""
    log = []  # type: List[str]
    entries = data["skills"]
    defaults = data.get("source_defaults", {})
    for name in sorted(skills):
        if name in entries:
            entries[name].pop("gone", None)
            continue
        shelf = defaults.get(origin[name], "unsorted") if origin[name] != "own" else "unsorted"
        shelf = defaults.get(name, shelf)
        entries[name] = {"shelf": shelf, "for": short_for(description(skills[name] / "SKILL.md")),
                         "not_for": "TODO", "added": today.isoformat()}
        log.append("new {} shelf={}".format(name, shelf))
    for name in sorted(entries):
        if name not in skills and not entries[name].get("gone"):
            entries[name]["gone"] = True
            log.append("gone {}".format(name))
    return log


def cmd_build(args: argparse.Namespace) -> int:
    log = []  # type: List[str]
    skills, origin = discover(args, log)
    data = load(args.data)
    today = datetime.date.today()
    log += sync_data(data, skills, origin, today)
    text = render(data, origin, today)
    for line in log:
        print(line)
    if args.dry_run:
        print("dry run: would write {} ({} skills)".format(args.index.name, len(skills)))
        return 0
    save(args.data, data)
    args.index.write_text(text)
    print("wrote {} ({} skills)".format(args.index.name, len(skills)))
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    log = []  # type: List[str]
    skills, origin = discover(args, log)
    data = load(args.data)
    known = {s["id"] for s in data["shelves"]}
    problems = []  # type: List[str]
    for name in sorted(skills):
        e = data["skills"].get(name)
        if e is None:
            problems.append("missing entry for {} (run build)".format(name))
            continue
        if e["shelf"] == "unsorted":
            problems.append("{} is unsorted".format(name))
        elif e["shelf"] not in known:
            problems.append("{} has unknown shelf {}".format(name, e["shelf"]))
        if e["not_for"].strip() == "TODO" or e["for"].strip() == "TODO":
            problems.append("{} still has TODO".format(name))
    try:
        current = args.index.read_text()
    except OSError:
        current = ""
    if strip_new(current) != strip_new(render(data, origin, datetime.date(2000, 1, 1))):
        problems.append("{} is stale (run build)".format(args.index.name))
    if problems:
        for p in problems:
            print("problem {}".format(p))
        return 1
    print("ok {} skills, {} shelves".format(len(skills), len(data["shelves"])))
    return 0


def hub_step(hub: Path, state: Path, index: Path = INDEX) -> List[str]:
    """Copy the index into the hub and report skills added or removed since last run."""
    log = []  # type: List[str]
    if index.is_file() and hub.is_dir():
        shutil.copyfile(str(index), str(hub / HUB_INDEX_NAME))
    now = sorted(c.name for c in hub.iterdir()
                 if not c.name.startswith(".") and (c / "SKILL.md").is_file()) if hub.is_dir() else []
    if state.is_file():
        seen = set(json.loads(state.read_text()).get("skills", []))
        log += ["new {}".format(n) for n in now if n not in seen]
        log += ["removed {}".format(n) for n in sorted(seen - set(now))]
    else:
        log.append("first run {} skills".format(len(now)))
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps({"skills": now}, indent=2) + "\n")
    return log


def cmd_hub(args: argparse.Namespace) -> int:
    state = Path(args.state).expanduser()
    for line in hub_step(Path(args.hub).expanduser(), state, args.index):
        print(line)
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("build", "check"):
        p = sub.add_parser(name)
        p.add_argument("--no-fetch", action="store_true")
        p.add_argument("--vendor")
        p.add_argument("--roots", nargs="+")
        if name == "build":
            p.add_argument("--dry-run", action="store_true")
    h = sub.add_parser("hub")
    h.add_argument("--hub", required=True)
    h.add_argument("--state", default=DEFAULT_STATE)
    for p in sub.choices.values():
        p.add_argument("--data", type=Path, default=DATA, help=argparse.SUPPRESS)
        p.add_argument("--index", type=Path, default=INDEX, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    return {"build": cmd_build, "check": cmd_check, "hub": cmd_hub}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
