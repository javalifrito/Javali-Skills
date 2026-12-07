#!/usr/bin/env python3
"""Share one copy of every skill with every LLM tool on this computer.

How it works (details in SHARING.md):
  1. Third-party skill repos listed in shared-skills.json are cloned once into
     the vendor dir (~/.agents/vendor) and pinned to the audited commit.
  2. The hub (~/.agents/skills) gets one symlink per skill: this repo's own
     skills/<name>/ and every skill inside each pinned source.
  3. Each tool's skills dir (Claude Code, Antigravity, Gemini CLI) gets one
     symlink per skill pointing at the hub. Codex reads the hub directly.

Safe by default: it never deletes a real folder. A real folder with the same
name as a shared skill is reported; with --adopt it is moved to a dated trash
folder (~/.agents/trash/<date>/) and replaced by the link.

Usage:
  python3 tools/sync_skills.py --dry-run     # show what would change
  python3 tools/sync_skills.py               # apply
  python3 tools/sync_skills.py --adopt       # also replace duplicate real folders
  python3 tools/sync_skills.py --no-fetch    # skip git (offline)

Lines starting with "local" list skills installed in a tool that are not
shared yet: the start rule (SHARING.md) reviews them.

Python 3.9 compatible, standard library only.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
CONFIG = REPO / "shared-skills.json"


def expand(p: str, home: Path) -> Path:
    if p.startswith("~/"):
        return home / p[2:]
    return Path(p)


def repo_slug(url: str) -> str:
    parts = url.rstrip("/").split("/")
    owner, name = parts[-2], parts[-1]
    if name.endswith(".git"):
        name = name[:-4]
    return "{}__{}".format(owner, name)


def git(args: List[str], cwd: Optional[Path] = None) -> str:
    out = subprocess.run(["git"] + args, cwd=str(cwd) if cwd else None,
                         check=True, capture_output=True, text=True)
    return out.stdout.strip()


def fetch_source(src: dict, vendor: Path, dry: bool, log: List[str]) -> Path:
    """Clone or update one source and check out its pinned commit."""
    dest = vendor / repo_slug(src["repo"])
    ref = src["ref"]
    if dest.exists():
        try:
            head = git(["rev-parse", "HEAD"], dest)
        except subprocess.CalledProcessError:
            head = ""
        if head == ref:
            return dest
        log.append("update  {} -> {}".format(dest.name, ref[:7]))
        if not dry:
            git(["fetch", "--quiet", "--depth", "1", "origin", ref], dest)
            git(["checkout", "--quiet", "--detach", ref], dest)
        return dest
    log.append("clone   {} @ {}".format(src["repo"], ref[:7]))
    if not dry:
        dest.mkdir(parents=True)
        git(["init", "--quiet"], dest)
        git(["remote", "add", "origin", src["repo"]], dest)
        git(["fetch", "--quiet", "--depth", "1", "origin", ref], dest)
        git(["checkout", "--quiet", "--detach", ref], dest)
    return dest


def skills_in(folder: Path) -> Dict[str, Path]:
    """A folder with SKILL.md is one skill; otherwise each child with SKILL.md is."""
    found = {}  # type: Dict[str, Path]
    if (folder / "SKILL.md").is_file():
        found[folder.name] = folder
        return found
    if folder.is_dir():
        for child in sorted(folder.iterdir()):
            if child.is_dir() and (child / "SKILL.md").is_file():
                found[child.name] = child
    return found


def collect(cfg: dict, vendor: Path, fetch: bool, dry: bool, log: List[str],
            origin: Optional[Dict[str, str]] = None) -> Dict[str, Path]:
    """Map skill name -> real folder. Fails on duplicate names.

    If origin is given it is filled with skill name -> source label.
    """
    skills = {}  # type: Dict[str, Path]
    if origin is None:
        origin = {}

    def add(found: Dict[str, Path], label: str) -> None:
        for name, path in found.items():
            if name in skills:
                raise SystemExit("ERROR: skill name '{}' comes from both {} and {}".format(
                    name, origin[name], label))
            skills[name] = path
            origin[name] = label

    add(skills_in(REPO / "skills"), "javali-skills")
    for src in cfg.get("sources", []):
        dest = vendor / repo_slug(src["repo"])
        if fetch:
            dest = fetch_source(src, vendor, dry, log)
        found = skills_in(dest / src.get("path", "."))
        if not found:
            log.append("WARN    no skills found yet for {} (run without --no-fetch)".format(src["name"]))
        if "skill_name" in src:
            if len(found) != 1 or not (dest / src["path"] / "SKILL.md").is_file():
                if dry and not found:
                    continue
                raise SystemExit("skill_name requires a single skill directory")
            found = {src["skill_name"]: next(iter(found.values()))}
        add(found, src["name"])
    return skills


def link(path: Path, target: Path, adopt: bool, trash: Path, dry: bool, log: List[str]) -> None:
    """Make path a symlink to target. Never deletes real data."""
    if path.is_symlink():
        if os.readlink(str(path)) == str(target):
            return
        log.append("relink  {}".format(path))
        if not dry:
            path.unlink()
            path.symlink_to(target)
        return
    if path.exists():
        if not adopt:
            log.append("SKIP    {} is a real folder (use --adopt to trash it and link)".format(path))
            return
        dest = trash / path.parent.name.lstrip(".") / path.name
        log.append("trash   {} -> {}".format(path, dest))
        if not dry:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(path), str(dest))
            path.symlink_to(target)
        return
    log.append("link    {} -> {}".format(path, target))
    if not dry:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.symlink_to(target)


def prune(folder: Path, keep: Dict[str, Path], managed_roots: List[Path], dry: bool,
          log: List[str]) -> None:
    """Remove our own links whose skill is gone. Only touches links into managed roots."""
    if not folder.is_dir():
        return
    for child in sorted(folder.iterdir()):
        if not child.is_symlink() or child.name in keep:
            continue
        dest = os.readlink(str(child))
        if any(dest.startswith(str(r)) for r in managed_roots):
            log.append("unlink  {} (skill no longer shared)".format(child))
            if not dry:
                child.unlink()


def local_only(folder: Path, keep: Dict[str, Path]) -> List[str]:
    """Skills installed in a tool folder that are not shared yet (start-rule review list)."""
    out = []  # type: List[str]
    if not folder.is_dir():
        return out
    for child in sorted(folder.iterdir()):
        if child.name in keep or child.name.startswith("."):
            continue
        if (child / "SKILL.md").is_file():
            out.append("local   {} (not shared yet: review, then share or trash)".format(child))
    return out


def write_trash_readme(trash: Path) -> None:
    if trash.exists() and not (trash / "README.txt").exists():
        purge = datetime.date.today() + datetime.timedelta(days=21)
        (trash / "README.txt").write_text(
            "Duplicate skill folders replaced by shared links (tools/sync_skills.py --adopt).\n"
            "Purge after {} with the owner's OK.\n".format(purge.isoformat()))


def index_step(hub: Path, home: Path) -> List[str]:
    """Refresh the hub's skills index and report new skills. Never fails the sync."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import skill_library
        return skill_library.hub_step(hub, home / ".agents" / ".skills-seen.json",
                                      REPO / "SKILLS-INDEX.md")
    except Exception as e:  # noqa: BLE001 - the index must never break the sync
        return ["index-skip {}".format(e)]


def run(argv: Optional[List[str]] = None, home: Optional[Path] = None,
        config: Optional[Path] = None) -> Tuple[int, List[str]]:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--adopt", action="store_true")
    ap.add_argument("--no-fetch", action="store_true")
    args = ap.parse_args(argv)
    home = home or Path.home()
    cfg = json.loads((config or CONFIG).read_text())
    hub = expand(cfg["hub"], home)
    vendor = expand(cfg["vendor_dir"], home)
    trash = home / ".agents" / "trash" / datetime.date.today().isoformat()
    log = []  # type: List[str]

    skills = collect(cfg, vendor, not args.no_fetch, args.dry_run, log)

    for name, real in sorted(skills.items()):
        link(hub / name, real, args.adopt, trash, args.dry_run, log)
    prune(hub, skills, [REPO, vendor], args.dry_run, log)
    log.extend(local_only(hub, skills))

    for t in cfg.get("targets", []):
        tdir = expand(t["dir"], home)
        if not expand(t.get("when", t["dir"]), home).exists():
            log.append("absent  {} ({} not found)".format(t["tool"], t.get("when")))
            continue
        for name in sorted(skills):
            if name in t.get("preserve_local", []) and (tdir / name).is_dir() and not (tdir / name).is_symlink():
                log.append("SKIP    {} (retained local variant)".format(tdir / name))
                continue
            link(tdir / name, hub / name, args.adopt, trash, args.dry_run, log)
        prune(tdir, skills, [hub], args.dry_run, log)
        log.extend(local_only(tdir, skills))

    if not args.dry_run:
        write_trash_readme(trash)
        log.extend(index_step(hub, home))
    return len(skills), log


def main() -> int:
    n, log = run()
    for line in log:
        print(line)
    print("{} shared skills. {} changes{}.".format(
        n, sum(1 for l in log if not l.startswith(("absent", "WARN", "SKIP", "local"))),
        " (dry run)" if "--dry-run" in sys.argv else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
