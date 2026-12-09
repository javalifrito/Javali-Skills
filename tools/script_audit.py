#!/usr/bin/env python3
"""Script health audit: flag scripts, jobs and skills that need a human or LLM look (zero tokens).

Reads only metadata: the vault's Script register manifests (script.json and
"02 External scripts.json"), the first lines of each script (its docstring or
header comment), file names and hashes, git dates, launchd plists and the local
skill folders. It never runs a script and never judges: it writes a short report
whose "Review queue" is the only thing an LLM reads next (suggest keep, trash,
combine, register or document; the owner decides).

Flags (code · meaning · default suggestion):
  CONFLICT-COPY  name like "x 2.py" or "conflict" (a sync copy)      · trash
  DUPLICATE      same bytes in two or more places                    · combine (keep one)
  SAME-NAME      same file name, different content, different folders · check for overlap
  UNREGISTERED   not named in the Script register (or its skill's SKILL.md) · register or trash
  NO-DOC         no docstring or header comment in the first lines   · document
  STALE          no git change for --stale-days (default 120)        · check still used
  STUCK          register status building/built, last date > --stuck-days (default 14) · finish or retire
  MISSING-FILE   register row's script not found where it says       · fix the row or retire it
  BARE-LAUNCHER  launchd job starts bash/sh/python/osascript directly (shows as "bash" in Login Items) · named launcher
  NO-LOG         launchd job without StandardErrorPath               · add a log
  LOCAL-ONLY     skill folder on this computer, not in javali-skills or shared-skills.json · share or trash

Usage:
  python3 tools/script_audit.py --vault VAULT [--root NAME=DIR ...] [--launchd DIR ...] [--hub DIR ...]
                                [--ignore FILE] [--out REPORT.md] [--json] [--dry-run]
  Defaults: --root javali-skills=<this repo>; on a Mac also --launchd ~/Library/LaunchAgents and
  --hub ~/.claude/skills ~/.agents/skills (only folders that exist).
  --ignore FILE: accepted items, one per line: `<glob on the report path> [FLAG ...] # reason`. Without
  flags the whole item is accepted. Accepted items are counted, not reviewed again.
Exit codes: 0 nothing flagged, 1 items flagged, 2 bad input. Python 3.9+, stdlib only.
"""
import argparse
import datetime
import fnmatch
import hashlib
import json
import os
import plistlib
import re
import subprocess
import sys
from pathlib import Path

VERSION = "1.0.0"
EXTS = (".py", ".sh", ".gs", ".command")
SKIP_DIRS = {".git", "__pycache__", "node_modules", "fixtures", ".venv", "venv", "dist", ".obsidian"}
COMMON_NAMES = {"__init__.py", "install.sh", "generate.py", "setup.py", "conftest.py", "main.py", "route.py"}
BARE = {"bash", "sh", "zsh", "python", "python3", "osascript", "node", "env", "perl", "ruby"}
CONFLICT_RE = re.compile(r"( \d+|conflict[^/]*)\.[A-Za-z]+$", re.I)
DATE_RE = re.compile(r"\b(20\d\d-\d\d-\d\d)\b")
SUGGEST = {
    "CONFLICT-COPY": "trash (sync copy)", "DUPLICATE": "combine: keep one copy",
    "SAME-NAME": "check for overlap", "UNREGISTERED": "register or trash",
    "NO-DOC": "add a header", "STALE": "check it is still used", "STUCK": "finish or retire",
    "MISSING-FILE": "fix the register row or retire it", "BARE-LAUNCHER": "use a named launcher",
    "NO-LOG": "add StandardErrorPath", "LOCAL-ONLY": "share in javali-skills or trash",
}
# Flags that send an item to the LLM review queue; the rest are listed only.
REVIEW = {"CONFLICT-COPY", "DUPLICATE", "SAME-NAME", "UNREGISTERED", "STUCK", "MISSING-FILE",
          "BARE-LAUNCHER", "LOCAL-ONLY"}


# ---------- register ----------
def load_register(vault):
    """Script dicts from every script.json and '02 External scripts.json' in the vault (Trash skipped)."""
    out, problems = [], []
    if not vault:
        return out, problems
    files = sorted(vault.rglob("script.json")) + sorted(vault.rglob("02 External scripts.json"))
    for f in files:
        rel = f.relative_to(vault)
        if any(p.startswith("98 ") or p in SKIP_DIRS for p in rel.parts):
            continue
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            problems.append("%s: not valid JSON (%s)" % (rel.as_posix(), e))
            continue
        if isinstance(data, dict):
            data = data.get("scripts") if isinstance(data.get("scripts"), list) else [data]
        for s in data if isinstance(data, list) else []:
            if isinstance(s, dict) and s.get("id"):
                s = dict(s)
                s["_dir"] = None if f.name.startswith("02 External") else f.parent
                out.append(s)
    return out, problems


def register_text(scripts):
    """Lower-case text of every field that names a script file."""
    parts = []
    for s in scripts:
        for k in ("name", "command", "where", "example", "via_brain"):
            parts.append(str(s.get(k) or ""))
    return "\n".join(parts).lower()


# ---------- scripts ----------
def is_test(p):
    n = p.name
    return n.startswith("test_") or n.endswith("_test.py") or n == "conftest.py"


def find_scripts(root):
    out = []
    for dirpath, dirnames, filenames in os.walk(str(root)):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("98 "))
        for n in sorted(filenames):
            p = Path(dirpath) / n
            if p.suffix in EXTS and not is_test(p) and not p.is_symlink():
                out.append(p)
    return out


def header_doc(path):
    """True when the first 20 lines hold a docstring or a header comment of at least 20 characters."""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()[:20]
    except OSError:
        return False
    text, in_doc = [], False
    for line in lines:
        s = line.strip()
        if s.startswith("#!") or s.startswith("# -*-") or s in ("set -e", "set -euo pipefail"):
            continue
        if s.startswith('"""') or s.startswith("'''"):
            text.append(s.strip("\"'"))
            in_doc = not (len(s) > 3 and s.endswith(s[:3]))
            continue
        if in_doc:
            text.append(s)
            if s.endswith('"""') or s.endswith("'''"):
                in_doc = False
            continue
        if s.startswith(("#", "//", "/*", "*")):
            text.append(s.lstrip("#/* "))
            continue
        if s:
            break
    return len(" ".join(t for t in text if t).strip()) >= 20


def header_ids(path):
    """Register IDs (S16, ...) named in the first 20 lines: a script that says which row it is counts as registered."""
    try:
        head = "\n".join(path.read_text(encoding="utf-8", errors="replace").splitlines()[:20])
    except OSError:
        return set()
    return set(re.findall(r"\bS\d{2,3}\b", head))


def skill_doc(path, root):
    """SKILL.md text of the skill folder holding this script, or None when it is not inside a skill."""
    for parent in path.parents:
        if parent == root.parent:
            break
        f = parent / "SKILL.md"
        if f.is_file():
            docs = sorted(parent.glob("*.md")) + sorted(parent.glob("references/*.md"))
            try:
                return "\n".join(t.read_text(encoding="utf-8", errors="replace") for t in docs).lower()
            except OSError:
                return ""
    return None


def git_date(path):
    """Date of the last commit that touched the file, or None (not a git repo, not committed)."""
    try:
        r = subprocess.run(["git", "-C", str(path.parent), "log", "-1", "--format=%cs", "--", path.name],
                           capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    m = DATE_RE.search(r.stdout or "")
    return datetime.date.fromisoformat(m.group(1)) if m else None


def sha(path):
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


# ---------- launchd ----------
def plist_items(paths, roots_mode, show=str):
    items = []
    for p in paths:
        try:
            with open(str(p), "rb") as h:
                d = plistlib.load(h)
        except Exception:  # noqa: BLE001 - any unreadable plist is just skipped
            continue
        if not isinstance(d, dict) or "Label" not in d:
            continue
        label = str(d.get("Label"))
        args = d.get("ProgramArguments") or ([d["Program"]] if d.get("Program") else [])
        blob = (label + " " + " ".join(str(a) for a in args)).lower()
        ours = label.startswith("com.javali") or any(k in blob for k in ("javali", "obsidian", ".agents", "second brain"))
        if not ours:
            continue
        flags = []
        first = Path(str(args[0])).name.lower() if args else ""
        if first in BARE or re.match(r"python3?(\.\d+)?$", first):
            flags.append("BARE-LAUNCHER")
        if not d.get("StandardErrorPath"):
            flags.append("NO-LOG")
        if not roots_mode and args and str(args[0]).startswith("/") and not Path(str(args[0])).exists():
            flags.append("MISSING-FILE")
        items.append({"kind": "launchd", "path": show(p), "label": label,
                      "program": str(args[0]) if args else "", "flags": flags})
    return items


def group_copies(items):
    """One 'copies' item per set of folders that share DUPLICATE or SAME-NAME files, so a mirrored folder
    is one review line, not one per file. The per-file items keep their other flags."""
    groups = {}
    for it in items:
        cf = [f for f in it["flags"] if f in ("DUPLICATE", "SAME-NAME")]
        if not cf:
            continue
        dirs = tuple(sorted({it["path"].rsplit("/", 1)[0]} | {x.rsplit("/", 1)[0] for x in it.get("same_as", [])}))
        g = groups.setdefault(dirs, {"kind": "copies", "path": " + ".join(dirs), "flags": [], "files": set()})
        g["files"].add(it["path"].rsplit("/", 1)[1])
        for f in cf:
            if f not in g["flags"]:
                g["flags"].append(f)
        it["flags"] = [f for f in it["flags"] if f not in cf]
        it.pop("same_as", None)
    for g in groups.values():
        g["files"] = sorted(g["files"])
        g["flags"].sort()
    return items + [groups[k] for k in sorted(groups)]


# ---------- audit ----------
def audit(vault, roots, launchd_dirs, hubs, today, stale_days, stuck_days):
    scripts, problems = load_register(vault)
    reg = register_text(scripts)
    ids = {str(s.get("id")) for s in scripts}
    items, by_hash, by_name = [], {}, {}
    scan_roots = list(roots) + ([("vault", vault)] if vault else [])
    seen = set()
    for name, root in scan_roots:
        for p in find_scripts(root):
            rp = p.resolve()
            if rp in seen:
                continue
            seen.add(rp)
            rel = "%s/%s" % (name, p.relative_to(root).as_posix())
            flags = []
            if CONFLICT_RE.search(p.name):
                flags.append("CONFLICT-COPY")
            sk = skill_doc(p, root)
            named = p.name.lower() in reg or (p.parent / "script.json").is_file() or bool(ids & header_ids(p))
            if sk is not None:
                named = named or p.name.lower() in sk or p.stem.lower() in sk
            if not named:
                flags.append("UNREGISTERED")
            if not header_doc(p):
                flags.append("NO-DOC")
            d = git_date(p)
            if d and (today - d).days > stale_days:
                flags.append("STALE")
            it = {"kind": "script", "path": rel, "abs": str(p), "flags": flags,
                  "last_change": d.isoformat() if d else None}
            items.append(it)
            h = sha(p)
            if h:
                by_hash.setdefault(h, []).append(it)
            by_name.setdefault(p.name, []).append(it)
    for group in by_hash.values():
        if len(group) > 1:
            for it in group:
                it["flags"].append("DUPLICATE")
                it["same_as"] = [g["path"] for g in group if g is not it]
    for n, group in by_name.items():
        if len(group) > 1 and n not in COMMON_NAMES:
            for it in group:
                if "DUPLICATE" not in it["flags"] or len({sha(Path(g["abs"])) for g in group}) > 1:
                    if "SAME-NAME" not in it["flags"]:
                        it["flags"].append("SAME-NAME")
                        it.setdefault("same_as", [g["path"] for g in group if g is not it])
    items = group_copies(items)
    # register rows
    names = {Path(i["abs"]).name.lower() for i in items if "abs" in i}
    for s in scripts:
        status = str(s.get("status") or "").lower()
        flags = []
        if status in ("building", "built"):
            dates = DATE_RE.findall(" ".join(str(s.get(k) or "") for k in ("status_note", "notes", "summary")))
            if dates:
                last = max(datetime.date.fromisoformat(x) for x in dates)
                if (today - last).days > stuck_days:
                    flags.append("STUCK")
        cmd = Path(str(s.get("command") or "").split(" ")[0]).name.lower()
        if status not in ("retired",) and cmd.endswith(EXTS):
            if s.get("_dir") is not None and not (s["_dir"] / cmd).exists() and cmd not in names:
                flags.append("MISSING-FILE")
            elif s.get("_dir") is None and "javali-skills" in str(s.get("where") or "") and cmd not in names \
                    and any(n == "javali-skills" for n, _ in roots):
                flags.append("MISSING-FILE")
        if flags:
            items.append({"kind": "register", "path": "%s %s" % (s.get("id"), s.get("name")),
                          "status": status, "flags": flags})
    # launchd: plists in the scanned roots, then the live LaunchAgents folders
    for name, r in scan_roots:
        plists = [p for p in sorted(Path(r).rglob("*.plist"))
                  if not any(x.startswith("98 ") or x in SKIP_DIRS for x in p.relative_to(r).parts)]
        items += plist_items(plists, True, lambda p, n=name, r=r: "%s/%s" % (n, p.relative_to(r).as_posix()))
    for d in launchd_dirs:
        items += plist_items(sorted(Path(d).glob("*.plist")), roots_mode=False)
    # local-only skills
    shared = set()
    for name, root in roots:
        sd = Path(root) / "skills"
        if sd.is_dir():
            shared |= {c.name for c in sd.iterdir() if c.is_dir()}
        sj = Path(root) / "shared-skills.json"
        if sj.is_file():
            try:
                cfg = json.loads(sj.read_text(encoding="utf-8"))
                for t in cfg.get("targets", []):
                    shared |= set(t.get("preserve_local") or [])
                for src in cfg.get("sources", []):
                    shared |= set(src.get("skills") or [])
            except (OSError, ValueError):
                pass
    for h in hubs:
        for c in sorted(Path(h).iterdir()) if Path(h).is_dir() else []:
            if c.is_dir() and not c.is_symlink() and not c.name.startswith(".") and c.name not in shared \
                    and (c / "SKILL.md").is_file():
                items.append({"kind": "skill", "path": str(c), "flags": ["LOCAL-ONLY"]})
    flagged = [i for i in items if i["flags"]]
    return {"version": VERSION, "date": today.isoformat(), "scanned": len([i for i in items if i["kind"] == "script"]),
            "register_rows": len(scripts), "problems": problems, "roots": [n for n, _ in scan_roots],
            "launchd_dirs": [str(d) for d in launchd_dirs], "hubs": [str(h) for h in hubs],
            "flagged": flagged, "review": [i for i in flagged if REVIEW & set(i["flags"])]}


def load_ignore(path):
    rules = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        body, _, why = line.partition("#")
        parts = body.split()
        if not parts:
            continue
        glob, flags = [], []
        for x in parts:
            (flags if x in SUGGEST else glob).append(x)
        rules.append((" ".join(glob), set(flags), why.strip()))
    return rules


def apply_ignore(res, rules):
    kept, accepted = [], 0
    for i in res["flagged"]:
        for glob, flags, _ in rules:
            if fnmatch.fnmatchcase(i["path"], glob):
                drop = flags or set(i["flags"])
                accepted += len([f for f in i["flags"] if f in drop])
                i["flags"] = [f for f in i["flags"] if f not in drop]
        if i["flags"]:
            kept.append(i)
    res["flagged"] = kept
    res["review"] = [i for i in kept if REVIEW & set(i["flags"])]
    res["accepted"] = accepted
    return res


def report_md(res):
    counts = {}
    for i in res["flagged"]:
        for f in i["flags"]:
            counts[f] = counts.get(f, 0) + 1
    L = ["---", "type: generated", "zone: M", 'author: "script:script_audit.py %s"' % res["version"],
         "summary: Script health audit %s: %d flagged, %d to review." % (res["date"], len(res["flagged"]), len(res["review"])),
         "---", "# Script health audit · %s" % res["date"], "",
         "Generated by `javali-skills/tools/script_audit.py` (zero tokens). Only the **Review queue** goes to an LLM, "
         "which suggests keep, trash, combine, register or document; the owner decides.", "",
         "Scanned %d scripts in %s; %d register rows; launchd: %s; local skills: %s." % (
             res["scanned"], ", ".join(res["roots"]) or "nothing", res["register_rows"],
             ", ".join(res["launchd_dirs"]) or "repo plists only (not on the Mac)",
             ", ".join(res["hubs"]) or "not checked (not on the Mac)"), "",
         "Flags: " + (" · ".join("%s %d" % (k, v) for k, v in sorted(counts.items())) or "none") +
         (" · accepted in the ignore list: %d" % res["accepted"] if res.get("accepted") else ""), ""]
    if res["problems"]:
        L += ["## Register problems", ""] + ["- %s" % p for p in res["problems"]] + [""]

    def row(i):
        extra = ""
        if i.get("files"):
            extra = " · files: " + ", ".join("`%s`" % f for f in i["files"][:8]) + (" …" if len(i["files"]) > 8 else "")
        if i.get("same_as"):
            extra = " · same as " + ", ".join("`%s`" % s for s in i["same_as"][:3])
        if i.get("label"):
            extra += " · label `%s`, starts `%s`" % (i["label"], i.get("program", ""))
        if i.get("last_change"):
            extra += " · last change %s" % i["last_change"]
        sug = "; ".join(SUGGEST[f] for f in i["flags"] if f in SUGGEST)
        return "| `%s` | %s | %s | %s%s |" % (i["path"].replace("|", "/"), i["kind"], " ".join(i["flags"]), sug, extra)

    L += ["## Review queue (%d)" % len(res["review"]), "",
          "| Item | Kind | Flags | Default suggestion |", "|---|---|---|---|"]
    L += [row(i) for i in res["review"]] or ["| none | | | |"]
    rest = [i for i in res["flagged"] if i not in res["review"]]
    L += ["", "## Listed only (%d)" % len(rest), "",
          "Small fixes, no review needed.", "", "| Item | Kind | Flags | Default suggestion |", "|---|---|---|---|"]
    L += [row(i) for i in rest] or ["| none | | | |"]
    L += ["", "## LLM review (filled in after the scan)", "",
          "_For each review-queue item: verdict (keep, trash, combine with X, register, document) and one reason._", ""]
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="script_audit.py", description=__doc__.split("\n")[0])
    ap.add_argument("--vault", help="vault root (reads the Script register and scans vault scripts)")
    ap.add_argument("--root", action="append", default=[], metavar="NAME=DIR", help="code repo to scan (repeatable)")
    ap.add_argument("--launchd", action="append", default=None, metavar="DIR", help="LaunchAgents folder (repeatable)")
    ap.add_argument("--hub", action="append", default=None, metavar="DIR", help="local skills folder (repeatable)")
    ap.add_argument("--stale-days", type=int, default=120)
    ap.add_argument("--stuck-days", type=int, default=14)
    ap.add_argument("--ignore", help="accepted items (see the header); a missing file is ignored")
    ap.add_argument("--out", help="write the Markdown report here (trash-safe: overwrites only this file)")
    ap.add_argument("--json", dest="as_json", action="store_true", help="print JSON instead of one summary line")
    ap.add_argument("--dry-run", action="store_true", help="print the report, write nothing")
    ap.add_argument("--today", help=argparse.SUPPRESS)
    ap.add_argument("--version", action="version", version=VERSION)
    a = ap.parse_args(argv)
    here = Path(__file__).resolve().parent.parent
    roots = []
    for r in a.root or ["javali-skills=%s" % here]:
        name, _, path = r.partition("=")
        if not path:
            name, path = Path(r).name, r
        p = Path(path).expanduser()
        if not p.is_dir():
            print("script_audit: root not found: %s" % p, file=sys.stderr)
            return 2
        roots.append((name, p))
    vault = Path(a.vault).expanduser() if a.vault else None
    if vault and not vault.is_dir():
        print("script_audit: vault not found: %s" % vault, file=sys.stderr)
        return 2
    home = Path.home()
    mac = sys.platform == "darwin"
    launchd = a.launchd if a.launchd is not None else ([str(home / "Library/LaunchAgents")] if mac else [])
    hubs = a.hub if a.hub is not None else ([str(home / ".claude/skills"), str(home / ".agents/skills")] if mac else [])
    launchd = [Path(d).expanduser() for d in launchd if Path(d).expanduser().is_dir()]
    hubs = [Path(d).expanduser() for d in hubs if Path(d).expanduser().is_dir()]
    today = datetime.date.fromisoformat(a.today) if a.today else datetime.date.today()
    res = audit(vault, roots, launchd, hubs, today, a.stale_days, a.stuck_days)
    if a.ignore and Path(a.ignore).expanduser().is_file():
        res = apply_ignore(res, load_ignore(Path(a.ignore).expanduser()))
    md = report_md(res)
    if a.dry_run:
        print(md)
    elif a.out:
        out = Path(a.out).expanduser()
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_name(out.name + ".tmp")
        tmp.write_text(md, encoding="utf-8")
        tmp.replace(out)
    if a.as_json:
        for i in res["flagged"]:
            i.pop("abs", None)
        print(json.dumps(res, ensure_ascii=False, indent=1))
    elif not a.dry_run:
        print("script_audit: %d scripts, %d flagged, %d to review%s" % (
            res["scanned"], len(res["flagged"]), len(res["review"]), (" -> %s" % a.out) if a.out else ""))
    return 1 if res["flagged"] else 0


if __name__ == "__main__":
    sys.exit(main())
