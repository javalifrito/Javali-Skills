#!/usr/bin/env python3
"""Set up, check or repair a multi-LLM Obsidian second brain.

Any LLM (or a person) runs this. It never overwrites and never deletes:
  init   write the config (names and choices) into <vault>/.second-brain/config.json
  check  show every step: ok | missing | differs | manual | off | blocked
  apply  create only what is missing (add --fix to also add missing lines or
         sections to existing files, after the user said yes)
  trash  list dated trash folders whose purge date has passed (never purges)

Examples:
  python3 brain_setup.py init --vault "~/Documents/Obsidian Vault" --set owner_name=Alex
  python3 brain_setup.py check
  python3 brain_setup.py apply folders rules --dry-run
  python3 brain_setup.py apply sync-job

Python 3.9+, standard library only. Steps and their manual guides:
references/steps.md next to this script.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

SKILL = Path(__file__).resolve().parent.parent
ASSETS = SKILL / "assets"
POINTER = Path("~/.second-brain/vault-path")
MARK_START = "<!-- second-brain:start -->"
MARK_END = "<!-- second-brain:end -->"
RULES_POINTER = re.compile(r"01 LLM Rules/(\d\d )?Shared rules\.md")  # numbered or pre-numbering name
PURGE_DAYS = 21

# ---------------------------------------------------------------- config

DEFAULTS: Dict = {
    "owner_name": "Owner",
    "vault_path": "~/Documents/Obsidian Vault",
    "brain_folder": "My Brain",
    "human_folder": "Human",
    "machine_folder": "Machine",
    "projects_folder": "Projects",
    "trash_folder": "98 Trash",
    "first_project": "01 Second Brain",
    "explain": True,
    "llms": ["claude-code", "codex", "antigravity"],
    "github": {"enabled": True, "user": "", "repo": "my-vault"},
    "backup": {"enabled": True, "provider": "google-drive",
               "folder": "Second-brain-backups/obsidian-vault", "drive_root": ""},
    "jobs": {"label_prefix": "com.secondbrain", "sync_minutes": 5, "backup_minutes": 60, "skills_sync_minutes": 60,
             "bin_dir": "~/bin", "log_dir": "", "app_wrapper": "auto"},
    "skills": {"enabled": True, "repo_url": "", "local_path": "~/Projects/skills"},
    "cli_hub": {"enabled": False, "repo_url": "", "local_path": "~/Projects/cli-hub"},  # optional Mac app
    "tracker": {"enabled": False, "repo_url": "", "local_path": "~/Projects/all-projects-tracker",
                "output": "~/.second-brain/tracker/tracker-data.json"},  # optional all-projects tracker
    "learning": {"enabled": False},  # optional tutor: skills/learning-on-the-go
    # How the vault is organized. choice: "" (not asked yet) | "default" (numbered layout) | "custom"
    # (the user's own scheme, written in 10 Organization rules.md). numbering=false = classic unnumbered names.
    "organization": {"choice": "", "numbering": True, "custom": ""},
    "admin_project": {"name": "Brain & System Admin", "main_llm": ""},
    # What agents may do on the owner's behalf (ids in DELEGATIONS). "asked" = date the owner answered ("" = not asked yet).
    "delegations": {"default": [], "other": "", "asked": ""},
}

DELEGATIONS = [  # (id, checklist label, one-line risk)
    ("create-repos", "Create repositories (private)", "low: private and deletable; a public repo is a separate ask"),
    ("rename-repos", "Rename repositories", "medium: links, clones and CI paths break until updated"),
    ("rename-files", "Rename or move files and folders vault-wide or across projects (rename_layout.py)", "medium: references can break; use the rename tool and git"),
    ("issues-releases", "Issues, labels, milestones, release tags", "low: visible to collaborators, easy to undo"),
    ("publish-releases", "Publish releases or zips", "high: public exposure, hard to take back"),
    ("install-skills", "Install/update skills after skill-reviewer audit", "medium: new code runs on your machine; the audit comes first"),
    ("schedule-jobs", "Schedule jobs", "medium: runs unattended and can cost money or spam"),
    ("spend-cap", "Spend up to a stated cap", "high: real money; set the amount, service and period"),
    ("send-outside", "Send outside the project", "high: messages and posts cannot be unsent; name to whom"),
]
DELEGATION_IDS = [d[0] for d in DELEGATIONS]
LEGACY_DELEGATION_IDS = ["merge-own-prs"]  # accepted in old configs, ignored (always on, section 1)
ALWAYS_ON = ["Merge my own PRs when checks pass", "Create, rename and move files inside the project"]  # granted by section 1


def ticked_ids(cfg: Dict) -> List[str]:
    """Selected ids in menu order; unknown and legacy ids are not part of the choice."""
    on = set(cfg["delegations"].get("default") or [])
    return [i for i in DELEGATION_IDS if i in on]

LLM_WIRING = {  # tool -> (always-on rules file, folder that proves the tool is installed)
    "claude-code": ("~/.claude/CLAUDE.md", "~/.claude"),
    "codex": ("~/.codex/AGENTS.md", "~/.codex"),
    "antigravity": ("~/.gemini/GEMINI.md", "~/.gemini"),
    "gemini-cli": ("~/.gemini/GEMINI.md", "~/.gemini"),
}
ADAPTERS = {  # llm -> adapter template (vault/__BRAIN__/01 LLM Rules/...)
    "claude-code": "07 Claude rules.md", "claude-ai": "07 Claude rules.md",
    "codex": "08 OpenAI rules.md", "chatgpt": "08 OpenAI rules.md",
    "antigravity": "09 Google rules.md", "gemini-cli": "09 Google rules.md",
    "gemini-app": "09 Google rules.md",
}


def merge(base: Dict, over: Dict) -> Dict:
    out = dict(base)
    for k, v in over.items():
        out[k] = merge(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out


def os_name() -> str:
    s = platform.system()
    return {"Darwin": "macos", "Windows": "windows"}.get(s, "linux")


class Ctx:
    def __init__(self, vault: Path, home: Path, cfg: Dict, osn: str):
        self.vault, self.home, self.cfg, self.os = vault, home, cfg, osn

    def p(self, s: str) -> Path:
        return self.home / s[2:] if s.startswith("~/") else Path(s)

    @property
    def brain(self) -> Path:
        return self.vault / self.cfg["brain_folder"]

    @property
    def log_dir(self) -> Path:
        d = self.cfg["jobs"].get("log_dir")
        if d:
            return self.p(d)
        return {"macos": self.p("~/Library/Logs"), "windows": self.p("~/AppData/Local/second-brain/logs")}.get(
            self.os, self.p("~/.local/state/second-brain"))

    @property
    def bin_dir(self) -> Path:
        return self.p(self.cfg["jobs"]["bin_dir"])

    def tokens(self) -> Dict[str, str]:
        c = self.cfg
        gh = c["github"]
        return {
            "owner": c["owner_name"], "brain": c["brain_folder"], "projects": c["projects_folder"],
            "human": c["human_folder"], "machine": c["machine_folder"],
            "trash": c["trash_folder"], "vault": str(self.vault), "log_dir": str(self.log_dir),
            "bin_dir": str(self.bin_dir), "inbox": c["brain_folder"] + "/05 Inbox",
            "bridge": c["brain_folder"] + "/06 Bridge",
            "github_repo": (gh.get("user") + "/" + gh.get("repo")) if gh.get("user") else "<your-user>/" + gh.get("repo", "my-vault"),
            "skills_repo": c["skills"].get("repo_url") or "<your skills repo>",
            "skills_path": c["skills"]["local_path"],
            "skills_dir": str(self.p(c["skills"]["local_path"])),
            "skills_sync_minutes": str(c["jobs"].get("skills_sync_minutes", 60)),
            "cli_hub_path": c["cli_hub"]["local_path"], "tracker_path": c["tracker"]["local_path"],
            "tracker_output": c["tracker"]["output"],
            "tracker_output_dir": str(self.p(c["tracker"]["output"]).parent),
            "backup_folder": c["backup"]["folder"], "label_prefix": c["jobs"]["label_prefix"],
            "first_project": c["first_project"], "today": dt.date.today().isoformat(),
            "purge_date": (dt.date.today() + dt.timedelta(days=PURGE_DAYS)).isoformat(),
            "python": sys.executable or "python3",
            "drive_root": c["backup"].get("drive_root", ""),
            "skill_dir": str(SKILL),
            "org_choice": {"default": "Default (numbered layout, accepted as is)",
                           "custom": "Custom (the owner's own scheme, below)"}.get(c["organization"]["choice"], "Not chosen yet"),
            "org_custom": c["organization"].get("custom") or "(none: the default rules below apply)",
            "admin_name": c["admin_project"]["name"],
            "delegations": self.delegations_block(), "delegation_menu": self.delegation_menu(),
            "skill": str(SKILL),
            "setup": '"%s" "%s" --vault "%s"' % (sys.executable or "python3", SKILL / "scripts" / "brain_setup.py", self.vault),
        }

    def delegations_block(self) -> str:
        d = self.cfg["delegations"]
        on = set(ticked_ids(self.cfg))
        asked = d.get("asked") or "not asked yet"
        llm = self.cfg["admin_project"].get("main_llm") or "the setup assistant"
        lines = ["## Delegations (what agents may do on my behalf)",
                 "Asked: %s by %s. Rule: 02 Autonomy and consent, section 1b." % (asked, llm)]
        lines += ["- [x] %s (always on, section 1)" % a for a in ALWAYS_ON]
        lines += ["- [%s] %s (%s)" % ("x" if i in on else " ", label, i) for i, label, _ in DELEGATIONS]
        lines.append("- Other: %s" % (d.get("other") or "none"))
        lines.append("Unticked items stay ask-first. Always-on items come from section 1.")
        return "\n".join(lines)

    def delegation_menu(self) -> str:
        on = set(ticked_ids(self.cfg))
        always = ["- [x] %s (always on, section 1: not part of the choice)" % a for a in ALWAYS_ON]
        return "\n".join(always + ["- [%s] `%s` %s (%s)" % ("x" if i in on else " ", i, label, risk) for i, label, risk in DELEGATIONS])

    @property
    def numbered(self) -> bool:
        return bool(self.cfg["organization"].get("numbering", True))

    def render(self, text: str) -> str:
        for k, v in self.tokens().items():
            text = text.replace("{{" + k + "}}", v)
        if not self.numbered:  # classic names: numbered note names in the text become the unnumbered ones
            for old, new in classic_names():
                text = text.replace(new, old)
        return text

    def render_path(self, rel: str) -> str:
        if not self.numbered:
            rel = old_name(rel)
        return (rel.replace("__BRAIN__", self.cfg["brain_folder"]).replace("__PROJECTS__", self.cfg["projects_folder"])
                .replace("__HUMAN__", self.cfg["human_folder"]).replace("__MACHINE__", self.cfg["machine_folder"])
                .replace("__TRASH__", self.cfg["trash_folder"]))


def find_vault(arg: Optional[str], home: Path) -> Path:
    if arg:
        return Path(os.path.expanduser(arg)).resolve()
    if os.environ.get("SECOND_BRAIN_VAULT"):
        return Path(os.path.expanduser(os.environ["SECOND_BRAIN_VAULT"])).resolve()
    ptr = home / ".second-brain" / "vault-path"
    if ptr.exists():
        return Path(ptr.read_text(encoding="utf-8").strip())
    return home / "Documents" / "Obsidian Vault"


def load_cfg(vault: Path) -> Tuple[Dict, bool]:
    f = vault / ".second-brain" / "config.json"
    if not f.exists():
        return merge(DEFAULTS, {}), False
    return merge(DEFAULTS, json.loads(f.read_text(encoding="utf-8"))), True


# ---------------------------------------------------------------- helpers

R = Tuple[str, List[str]]  # (status, details)


def run(cmd: List[str], cwd: Optional[Path] = None, timeout: int = 20, inp: Optional[str] = None) -> Tuple[int, str]:
    try:
        r = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True,
                           timeout=timeout, input=inp)
        return r.returncode, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, str(e)


def clone_repo(url: str, dest: Path, dry: bool, log: List[str]) -> bool:
    """git clone into dest. Dry run only logs the plan. Returns False (after a FAILED line) on error."""
    log.append("git clone %s %s" % (url, dest))
    if dry:
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    code, msg = run(["git", "clone", "-q", "--", url, str(dest)], timeout=120)
    if code != 0:
        reason = msg.splitlines()[-1] if msg else "no output"
        log.append("FAILED git clone %s: %s (exit %d)" % (url, reason, code))
        return False
    return True


def headings(text: str) -> List[str]:
    out, fenced = [], False
    for l in text.splitlines():
        if l.startswith("```"):
            fenced = not fenced
        elif l.startswith("## ") and not fenced:
            out.append(l.strip())
    return out


def norm(h: str) -> str:
    """'## Bridge (mother rule)' -> 'bridge': dates and notes in brackets never count as a difference."""
    return re.sub(r"\s+", " ", re.sub(r"\(.*?\)", "", h[3:])).strip().lower()


def templates(sub: str) -> List[Path]:
    root = ASSETS / sub
    return sorted(p for p in root.rglob("*") if p.is_file() and p.name != ".gitkeep")


def legacy_pairs(zones: bool = False) -> List[Tuple[str, str]]:
    """(old, new) template paths from assets/layout/*.json: names older versions of this skill used.
    zones=False: the numbering maps (rendering with numbering off); zones=True: the zones map only
    (old vaults kept Profile, Owner only and Machine inside the brain folder)."""
    out: List[Tuple[str, str]] = []
    for f in sorted((ASSETS / "layout").glob("*.json")):
        if f.name.startswith("zones-") != zones:
            continue
        out += [(o, n) for o, n in json.loads(f.read_text(encoding="utf-8")).get("renames", [])]
    return out


def classic_names() -> List[Tuple[str, str]]:
    """(unnumbered, numbered) names, longest first, for rendering text with numbering off. A base name that
    project templates also use (91 Findings.md) is matched with its parent folder only; %20 forms included."""
    from urllib.parse import quote
    shared = {p.name for p in templates("project")}
    seen: Dict[str, str] = {}
    for old, new in legacy_pairs():
        o, n = old.split("/"), new.split("/")
        k = 2 if n[-1] in shared else 1
        if o[-1] != n[-1]:
            seen["/".join(n[-k:])] = "/".join(o[-k:])
    pairs = [(o, n) for n, o in seen.items()]
    pairs += [(quote(o, safe="/'"), quote(n, safe="/'")) for o, n in pairs if quote(n, safe="/'") != n]
    return sorted(pairs, key=lambda p: -len(p[1]))


def old_name(rel: str, zones: bool = False) -> str:
    """Undo every rename in the layout maps (a folder and a file inside it may both have been renamed)."""
    pairs = legacy_pairs(zones)
    for _ in range(len(pairs) + 1):
        for old, new in pairs:
            if rel == new or rel.startswith(new + "/"):
                rel = old + rel[len(new):]
                break
        else:
            break
    return rel


def legacy_file(src: Path, ctx: Ctx) -> Optional[Path]:
    """The user's file under an old name for this template, if it exists (so it is renamed, never duplicated)."""
    try:
        rel = src.relative_to(ASSETS / "vault").as_posix()
    except ValueError:
        return None
    old = old_name(rel)
    if old == rel:
        return None
    cand = ctx.vault / ctx.render_path(old)
    return cand if cand.exists() else None


def zones_legacy_file(src: Path, ctx: Ctx) -> Optional[Path]:
    """The user's file in the pre-zones layout (Profile, Owner only, Machine inside the brain folder), if present."""
    try:
        rel = src.relative_to(ASSETS / "vault").as_posix()
    except ValueError:
        return None
    old = old_name(rel, zones=True)
    if old == rel:
        return None
    for variant in ((old_name(old) if ctx.numbered else old), old):
        cand = ctx.vault / ctx.render_path(variant)
        if cand.exists():
            return cand
    return None


def zones_hint(ctx: Ctx) -> str:
    return 'python3 "%s" --vault "%s" --brain "%s" --human "%s" --machine "%s" --map "%s"' % (
        SKILL / "scripts" / "rename_layout.py", ctx.vault, ctx.cfg["brain_folder"], ctx.cfg["human_folder"],
        ctx.cfg["machine_folder"], ASSETS / "layout" / "zones-v1.json")


def rename_hint(ctx: Ctx) -> str:
    return 'python3 "%s" --vault "%s" --brain "%s" --map "%s"' % (
        SKILL / "scripts" / "rename_layout.py", ctx.vault, ctx.cfg["brain_folder"], ASSETS / "layout" / "numbering-v1.json")


def file_status(src: Path, dst: Path, ctx: Ctx) -> R:
    """missing | ok | differs (template ## headings absent, or the file still has an old name)."""
    if not dst.exists():
        old = legacy_file(src, ctx) if ctx.numbered else None
        if old is not None:
            return "differs", ["%s has an old name (new: %s); rename every old name at once, dry run first: %s" % (
                old.relative_to(ctx.vault), dst.name, rename_hint(ctx))]
        zold = zones_legacy_file(src, ctx)
        if zold is not None:
            return "differs", ["%s is in the old layout (new: %s); move Profile, Owner only, Machine and Dashboards out of the "
                               "brain folder in one go, dry run first: %s" % (zold.relative_to(ctx.vault), dst.relative_to(ctx.vault), zones_hint(ctx))]
        return "missing", [str(dst.relative_to(ctx.vault)) if ctx.vault in dst.parents else str(dst)]
    if src.suffix != ".md":
        return "ok", []
    want = headings(ctx.render(src.read_text(encoding="utf-8")).replace("<project>", ""))
    have = [norm(h) for h in headings(dst.read_text(encoding="utf-8", errors="ignore"))]
    gone = [h for h in want if not any(x.startswith(norm(h)) for x in have)]
    if gone:
        return "differs", ["%s lacks: %s" % (dst.name, ", ".join(gone))]
    return "ok", []


def worst(results: List[R]) -> R:
    order = ["blocked", "differs", "missing", "warn", "manual", "ok"]
    det: List[str] = []
    st = "ok"
    for s, d in results:
        det += d
        if order.index(s) < order.index(st):
            st = s
    return st, det


def trash_old(ctx: Ctx, path: Path, dry: bool, log: List[str], copy: bool = False) -> None:
    day = dt.date.today().isoformat()
    dest = ctx.vault / ctx.cfg["trash_folder"] / day
    log.append("%s %s -> %s/" % ("trash copy of" if copy else "trash", path.name, dest.relative_to(ctx.vault)))
    if dry:
        return
    dest.mkdir(parents=True, exist_ok=True)
    readme = dest / "README.txt"
    if not readme.exists():
        readme.write_text("Moved here by ai-starting-setup on %s.\nPurge date: %s (only with the owner's OK).\n"
                          % (day, (dt.date.today() + dt.timedelta(days=PURGE_DAYS)).isoformat()), encoding="utf-8")
    target = dest / path.name
    n = 1
    while target.exists():
        target = dest / ("%s (%d)%s" % (path.stem, n, path.suffix))
        n += 1
    (shutil.copy2 if copy else shutil.move)(str(path), str(target))


def write_new(dst: Path, text: str, dry: bool, log: List[str], mode: Optional[int] = None) -> None:
    log.append("create %s" % dst)
    if dry:
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(text, encoding="utf-8")
    if mode:
        dst.chmod(mode)


def propose(ctx: Ctx, dst: Path, text: str, dry: bool, log: List[str]) -> None:
    """A differing file is never changed: the template goes to the Inbox for a manual merge."""
    rel = dst.relative_to(ctx.vault) if ctx.vault in dst.parents else Path(dst.name)
    out = ctx.brain / "05 Inbox" / "setup proposals" / rel
    log.append("proposal %s (merge by hand or re-run with --replace)" % out.relative_to(ctx.vault))
    if not dry:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")


def sync_files(ctx: Ctx, pairs: List[Tuple[Path, Path]], dry: bool, fix: bool, replace: bool, log: List[str],
               subst: Optional[Dict[str, str]] = None) -> None:
    for src, dst in pairs:
        text = ctx.render(src.read_text(encoding="utf-8"))
        for k, v in (subst or {}).items():
            text = text.replace(k, v)
        st, _ = file_status(src, dst, ctx)
        if not dst.exists() and ctx.numbered and legacy_file(src, ctx) is not None:
            log.append("keep %s: old name, rename it with rename_layout.py (never duplicated)" % legacy_file(src, ctx))
            continue
        if st == "missing":
            write_new(dst, text, dry, log)
        elif st == "differs" and replace:
            trash_old(ctx, dst, dry, log)
            write_new(dst, text, dry, log)
        elif st == "differs" and fix:
            propose(ctx, dst, text, dry, log)


# ---------------------------------------------------------------- steps

def vault_pairs(ctx: Ctx, only: Callable[[str], bool]) -> List[Tuple[Path, Path]]:
    out = []
    for src in templates("vault"):
        rel = src.relative_to(ASSETS / "vault").as_posix()
        if not only(rel):
            continue
        if "/01 LLM Rules/" in rel and rel.split("/01 LLM Rules/")[1] in set(ADAPTERS.values()):
            if rel.split("/01 LLM Rules/")[1] not in {ADAPTERS[l] for l in ctx.cfg["llms"] if l in ADAPTERS}:
                continue
        out.append((src, ctx.vault / ctx.render_path(rel)))
    return out


def is_org(rel: str) -> bool:
    return rel.endswith("/01 LLM Rules/10 Organization rules.md")


def is_admin(rel: str) -> bool:
    return rel == "__HUMAN__/99 Owner only/02 Admin project.md"


def is_rules(rel: str) -> bool:
    return "/01 LLM Rules/" in rel and not is_org(rel)


def is_handoffs(rel: str) -> bool:
    """The LLM-to-LLM handoff module (06 Bridge). Swappable: replace this folder's templates to change how LLMs talk."""
    return "/06 Bridge/" in rel


def is_knowledge(rel: str) -> bool:
    return "/04 Knowledge/" in rel


def is_skeleton(rel: str) -> bool:
    return not (is_rules(rel) or is_org(rel) or is_knowledge(rel) or is_handoffs(rel) or is_admin(rel))


def s_organization(ctx: Ctx) -> R:
    if ctx.cfg["organization"].get("choice") not in ("default", "custom"):
        return "manual", ["not chosen yet: explain the rules (guide organization), then init --set organization.choice=default|custom"]
    return s_files(is_org)(ctx)


def a_organization(ctx: Ctx, dry: bool, fix: bool, replace: bool, log: List[str]) -> None:
    if ctx.cfg["organization"].get("choice") not in ("default", "custom"):
        log.append("organization: not chosen yet, nothing written (guide organization)")
        return
    a_files(is_org)(ctx, dry, fix, replace, log)


def first_project_start(ctx: Ctx) -> Path:
    return ctx.vault / ctx.cfg["projects_folder"] / ctx.cfg["first_project"] / "00 Start here.md"


def delegations_section(text: str) -> Optional[Tuple[int, int]]:
    """Line range [start, end) of the '## Delegations' section (fences respected), or None."""
    lines, fenced, start = text.splitlines(), False, None
    for n, l in enumerate(lines):
        if l.startswith("```"):
            fenced = not fenced
        elif l.startswith("## ") and not fenced:
            if start is not None:
                return start, n
            if norm(l) == "delegations":
                start = n
    return (start, len(lines)) if start is not None else None


def block_ids(text: str) -> List[str]:
    rng = delegations_section(text)
    if not rng:
        return []
    out = []
    for l in text.splitlines()[rng[0]:rng[1]]:
        m = re.match(r"- \[[xX]\] .*\(([a-z-]+)\)\s*$", l)
        if m and m.group(1) in DELEGATION_IDS:
            out.append(m.group(1))
    return out


def s_delegations(ctx: Ctx) -> R:
    d = ctx.cfg["delegations"]
    bad = [i for i in (d.get("default") or []) if i not in DELEGATION_IDS + LEGACY_DELEGATION_IDS]
    if bad:
        return "manual", ["unknown delegation id(s): %s (allowed: %s)" % (", ".join(bad), ", ".join(DELEGATION_IDS))]
    if not d.get("asked"):
        return "manual", ["not asked yet: ask the user which actions you may do on their behalf (guide delegations), "
                          "then init --set delegations.default=<ids> (or =none)"]
    f = first_project_start(ctx)
    if not f.exists():
        return "missing", [str(f.relative_to(ctx.vault))]
    text = f.read_text(encoding="utf-8", errors="ignore")
    if delegations_section(text) is None:
        return "differs", ["%s has no '## Delegations' block (apply delegations --fix writes a proposal)" % f.relative_to(ctx.vault)]
    if sorted(block_ids(text)) != sorted(ticked_ids(ctx.cfg)):
        return "differs", ["%s: Delegations block ticks [%s], config says [%s] (apply delegations --fix proposes, --replace updates)"
                           % (f.relative_to(ctx.vault), ", ".join(block_ids(text)), ", ".join(ticked_ids(ctx.cfg)))]
    return "ok", []


def a_delegations(ctx: Ctx, dry: bool, fix: bool, replace: bool, log: List[str]) -> None:
    d = ctx.cfg["delegations"]
    if not d.get("asked"):
        log.append("NOTE delegations: not asked yet, nothing written (guide delegations)")
        return
    f = first_project_start(ctx)
    if not f.exists():
        write_new(f, ctx.render((SKILL / "assets" / "project" / "00 Start here.md").read_text(encoding="utf-8")), dry, log)
        return
    text = f.read_text(encoding="utf-8", errors="ignore")
    rng = delegations_section(text)
    if rng and sorted(block_ids(text)) == sorted(ticked_ids(ctx.cfg)):
        return
    block = ctx.delegations_block()
    if rng:
        lines = text.splitlines()
        tail = lines[rng[1]:]
        new = "\n".join(lines[:rng[0]] + block.splitlines() + ([""] if tail else []) + tail) + "\n"
    else:
        new = text.rstrip() + "\n\n" + block + "\n"
    if replace:
        trash_old(ctx, f, dry, log, copy=True)
        log.append("%s the Delegations block in %s" % ("replace" if rng else "add", f.name))
        if not dry:
            f.write_text(new, encoding="utf-8")
        return
    log.append("keep %s: Delegations block %s, never overwritten (--replace updates it)" % (f.name, "differs" if rng else "missing"))
    if fix:
        propose(ctx, f, new, dry, log)


def s_admin(ctx: Ctx) -> R:
    st, det = s_files(is_admin)(ctx)
    if st == "ok" and not ctx.cfg["admin_project"].get("main_llm"):
        return "manual", ["set admin_project.main_llm, then create the project in that LLM (guide admin-project)"]
    return st, det


SOFTWARE = [  # id, needed when (config predicate), commands to find, app paths per OS
    ("obsidian", lambda c: True, ["obsidian"], {"macos": ["/Applications/Obsidian.app", "~/Applications/Obsidian.app"],
                                               "windows": ["~/AppData/Local/Programs/Obsidian/Obsidian.exe", "~/AppData/Local/Obsidian/Obsidian.exe"],
                                               "linux": ["/opt/Obsidian", "/var/lib/flatpak/app/md.obsidian.Obsidian", "~/Applications/Obsidian.AppImage"]}),
    ("git", lambda c: True, ["git"], {}),
    ("python", lambda c: True, ["python3", "python", "py"], {}),
    ("gh", lambda c: c["github"]["enabled"], ["gh"], {}),
    ("google-drive", lambda c: c["backup"]["enabled"], [], {"macos": ["/Applications/Google Drive.app"],
                                                           "windows": ["C:/Program Files/Google/Drive File Stream"], "linux": []}),
    ("claude-code", lambda c: "claude-code" in c["llms"], ["claude"], {}),
    ("codex", lambda c: "codex" in c["llms"], ["codex"], {}),
    ("antigravity", lambda c: "antigravity" in c["llms"], ["antigravity"], {"macos": ["/Applications/Antigravity.app"],
                                                                              "windows": ["~/AppData/Local/Programs/Antigravity/Antigravity.exe"], "linux": []}),
    ("gemini-cli", lambda c: "gemini-cli" in c["llms"], ["gemini"], {}),
]
REQUIRED_SOFTWARE = {"obsidian", "git", "python"}


def found_software(ctx: Ctx, cmds: List[str], paths: Dict[str, List[str]]) -> bool:
    return any(shutil.which(c) for c in cmds) or any(ctx.p(x).exists() for x in paths.get(ctx.os, []))


def s_software(ctx: Ctx) -> R:
    res: List[R] = []
    if sys.version_info < (3, 9):
        res.append(("missing", ["python: 3.9 or newer needed (this is %d.%d)" % sys.version_info[:2]]))
    for sid, needed, cmds, paths in SOFTWARE:
        if not needed(ctx.cfg) or found_software(ctx, cmds, paths):
            continue
        how = "install guide: references/software.md#%s" % sid
        if sid in REQUIRED_SOFTWARE:
            res.append(("missing", ["%s not found (required) · %s" % (sid, how)]))
        else:
            res.append(("manual", ["%s not found (or installed somewhere unusual) · %s" % (sid, how)]))
    return worst(res or [("ok", [])])


def s_config(ctx: Ctx) -> R:
    f = ctx.vault / ".second-brain" / "config.json"
    if not f.exists():
        return "missing", ["run: brain_setup.py init --vault <path> --set owner_name=<name> ..."]
    det = []
    if ctx.cfg["owner_name"] == DEFAULTS["owner_name"]:
        det.append("owner_name is still the default")
    return ("differs" if det else "ok"), det


def s_files(pred: Callable[[str], bool]) -> Callable[[Ctx], R]:
    def check(ctx: Ctx) -> R:
        return worst([file_status(s, d, ctx) for s, d in vault_pairs(ctx, pred)] or [("ok", [])])
    return check


def a_files(pred: Callable[[str], bool]):
    def apply(ctx: Ctx, dry: bool, fix: bool, replace: bool, log: List[str]) -> None:
        if not dry:
            ctx.vault.mkdir(parents=True, exist_ok=True)
        sync_files(ctx, vault_pairs(ctx, pred), dry, fix, replace, log)
    return apply


def block_text(ctx: Ctx) -> str:
    return ctx.render((ASSETS / "wiring" / "pointer.md").read_text(encoding="utf-8")).strip()


def wiring_targets(ctx: Ctx) -> List[Tuple[str, Path, Path]]:
    seen, out = set(), []
    for llm in ctx.cfg["llms"]:
        if llm in LLM_WIRING:
            f, proof = LLM_WIRING[llm]
            if f not in seen:
                seen.add(f)
                out.append((llm, ctx.p(f), ctx.p(proof)))
    return out


def s_wiring(ctx: Ctx) -> R:
    res = []
    for llm, f, proof in wiring_targets(ctx):
        if not proof.exists():
            res.append(("manual", ["%s not installed here (%s missing); skip or install it first" % (llm, proof)]))
        elif not f.exists():
            res.append(("missing", [str(f)]))
        else:
            t = f.read_text(encoding="utf-8", errors="ignore")
            if MARK_START in t or RULES_POINTER.search(t):
                res.append(("ok", []))
            else:
                res.append(("differs", ["%s has no pointer to the vault rules" % f]))
    return worst(res or [("ok", [])])


def a_wiring(ctx: Ctx, dry: bool, fix: bool, replace: bool, log: List[str]) -> None:
    for llm, f, proof in wiring_targets(ctx):
        if not proof.exists():
            continue
        block = MARK_START + "\n" + block_text(ctx) + "\n" + MARK_END + "\n"
        if not f.exists():
            write_new(f, block, dry, log)
            continue
        t = f.read_text(encoding="utf-8", errors="ignore")
        if (MARK_START in t or RULES_POINTER.search(t)) or not fix:
            continue
        log.append("append pointer block to %s" % f)
        if not dry:
            with open(f, "a", encoding="utf-8") as h:
                h.write("\n" + block)


GIT_FILES = [("automations/gitignore", ".gitignore"), ("automations/gitattributes", ".gitattributes"),
             ("automations/pre-commit", ".githooks/pre-commit")]


def lines_missing(src_text: str, dst: Path) -> List[str]:
    have = set(l.strip() for l in dst.read_text(encoding="utf-8", errors="ignore").splitlines())
    return [l for l in src_text.splitlines() if l.strip() and not l.startswith("#") and l.strip() not in have]


def s_git_local(ctx: Ctx) -> R:
    if not (ctx.vault / ".git").exists():
        return "missing", ["vault is not a git repository"]
    res = []
    for src, rel in GIT_FILES:
        dst = ctx.vault / rel
        text = ctx.render((ASSETS / src).read_text(encoding="utf-8"))
        if not dst.exists():
            res.append(("missing", [rel]))
        elif rel != ".githooks/pre-commit" and lines_missing(text, dst):
            res.append(("differs", ["%s lacks %d line(s): %s" % (rel, len(lines_missing(text, dst)),
                                                                  "; ".join(lines_missing(text, dst)[:4]))]))
    code, out = run(["git", "config", "core.hooksPath"], ctx.vault)
    if out.strip() != ".githooks":
        res.append(("missing", ["git core.hooksPath is not .githooks (secret scan inactive)"]))
    return worst(res or [("ok", [])])


def a_git_local(ctx: Ctx, dry: bool, fix: bool, replace: bool, log: List[str]) -> None:
    if not (ctx.vault / ".git").exists():
        log.append("git init -b main in vault")
        if not dry:
            run(["git", "init", "-q", "-b", "main"], ctx.vault)
    for src, rel in GIT_FILES:
        dst = ctx.vault / rel
        text = ctx.render((ASSETS / src).read_text(encoding="utf-8"))
        if not dst.exists():
            write_new(dst, text, dry, log, 0o755 if rel.endswith("pre-commit") else None)
        elif fix and rel != ".githooks/pre-commit":
            miss = lines_missing(text, dst)
            if miss:
                log.append("append %d line(s) to %s" % (len(miss), rel))
                if not dry:
                    with open(dst, "a", encoding="utf-8") as h:
                        h.write("\n# added by ai-starting-setup %s\n" % dt.date.today() + "\n".join(miss) + "\n")
    if not dry and (ctx.vault / ".git").exists():
        code, out = run(["git", "config", "core.hooksPath"], ctx.vault)
        if out.strip() != ".githooks":
            log.append("git config core.hooksPath .githooks")
            run(["git", "config", "core.hooksPath", ".githooks"], ctx.vault)
    elif dry:
        log.append("git config core.hooksPath .githooks (if not set)")


def s_github(ctx: Ctx) -> R:
    if not (ctx.vault / ".git").exists():
        return "blocked", ["needs git-local"]
    res = []
    code, url = run(["git", "remote", "get-url", "origin"], ctx.vault)
    if code != 0:
        res.append(("missing", ["no 'origin' remote: create a PRIVATE repo, then apply github (guide: steps.md#github)"]))
    else:
        code, out = run(["git", "ls-remote", "--heads", "origin"], ctx.vault, timeout=25)
        if code != 0:
            res.append(("manual", ["origin %s not reachable from here (sign-in?)" % url]))
        if shutil.which("gh"):
            c2, vis = run(["gh", "repo", "view", url, "--json", "visibility", "-q", ".visibility"], ctx.vault)
            if c2 == 0 and vis.strip().upper() == "PUBLIC":
                res.append(("differs", ["vault repo is PUBLIC: make it private"]))
    for src, rel in [("automations/secret-scan.yml", ".github/workflows/secret-scan.yml"),
                     ("automations/gitleaks.toml", ".gitleaks.toml")]:
        if not (ctx.vault / rel).exists():
            res.append(("missing", [rel]))
    return worst(res or [("ok", [])])


def a_github(ctx: Ctx, dry: bool, fix: bool, replace: bool, log: List[str]) -> None:
    for src, rel in [("automations/secret-scan.yml", ".github/workflows/secret-scan.yml"),
                     ("automations/gitleaks.toml", ".gitleaks.toml")]:
        if not (ctx.vault / rel).exists():
            write_new(ctx.vault / rel, ctx.render((ASSETS / src).read_text(encoding="utf-8")), dry, log)
    gh = ctx.cfg["github"]
    code, _ = run(["git", "remote", "get-url", "origin"], ctx.vault)
    if code != 0 and gh.get("user"):
        url = "https://github.com/%s/%s.git" % (gh["user"], gh["repo"])
        log.append("git remote add origin %s (the repo must exist and be private: steps.md#github)" % url)
        if not dry:
            run(["git", "remote", "add", "origin", url], ctx.vault)


# --- scheduled jobs

def job_label(ctx: Ctx, job: str) -> str:
    return ctx.cfg["jobs"]["label_prefix"] + "." + job


def protected_mac_folder(ctx: Ctx) -> bool:
    v = str(ctx.vault)
    return any(v.startswith(str(ctx.p(d))) for d in ("~/Documents", "~/Desktop", "~/Downloads", "~/Library/Mobile Documents"))


def use_app(ctx: Ctx, job: str = "") -> bool:
    if job == "skills-sync":
        return False  # the skills repo is not in a macOS-protected folder
    w = ctx.cfg["jobs"].get("app_wrapper", "auto")
    return ctx.os == "macos" and (w is True or (w == "auto" and protected_mac_folder(ctx)))


def launcher_name(job: str) -> str:
    """Name macOS shows for a job: 'Second Brain Skills Sync', never 'bash'."""
    return "Second Brain " + " ".join(w.capitalize() for w in job.split("-"))


def app_name(job: str) -> str:
    return {"vault-sync": "VaultSync", "vault-backup": "VaultBackup", "skills-sync": "SkillsSync"}[job]


def sched_status(ctx: Ctx, job: str) -> R:
    label = job_label(ctx, job)
    if ctx.os == "macos":
        pl = ctx.p("~/Library/LaunchAgents/%s.plist" % label)
        if not pl.exists():
            return "missing", ["launchd job %s not installed" % label]
        if use_app(ctx, job) and not ctx.p("~/Applications/%s.app" % app_name(job)).exists():
            return "missing", ["~/Applications/%s.app (lets the job read a protected folder)" % app_name(job)]
        return "ok", []
    if ctx.os == "linux":
        code, out = run(["crontab", "-l"])
        return ("ok", []) if "# second-brain:" + job in out else ("missing", ["cron line for %s" % job])
    code, _ = run(["schtasks", "/Query", "/TN", "SecondBrain\\" + job])
    return ("ok", []) if code == 0 else ("manual", ["Task Scheduler task SecondBrain\\%s: run the command from 'apply'" % job])


def minutes(ctx: Ctx, job: str) -> int:
    key = {"vault-sync": "sync_minutes", "skills-sync": "skills_sync_minutes"}.get(job, "backup_minutes")
    return int(ctx.cfg["jobs"].get(key, DEFAULTS["jobs"][key]))


def sched_apply(ctx: Ctx, job: str, dry: bool, log: List[str]) -> None:
    script = ctx.bin_dir / (job + ".sh")
    label, mins = job_label(ctx, job), minutes(ctx, job)
    if ctx.os == "macos":
        prog = str(script)
        if use_app(ctx, job):
            app = ctx.p("~/Applications/%s.app" % app_name(job))
            prog = str(app / "Contents" / "MacOS" / "applet")
            if not app.exists():
                log.append("osacompile %s (then grant it Full Disk Access: steps.md#mac-permissions)" % app)
                if not dry:
                    app.parent.mkdir(parents=True, exist_ok=True)
                    run(["osacompile", "-o", str(app), "-e", 'do shell script "/bin/bash \\"%s\\""' % script])
        pl = ctx.p("~/Library/LaunchAgents/%s.plist" % label)
        if not pl.exists():
            t = (ASSETS / "automations" / "launchd.plist").read_text(encoding="utf-8")
            if use_app(ctx, job):
                args = "<string>%s</string>" % prog
            else:
                # Named launcher: macOS shows ProgramArguments[0] in Login Items and in the
                # "Background Items Added" alert, so never start the job as bare /bin/bash.
                launcher = ctx.bin_dir / launcher_name(job)
                log.append("create launcher %s" % launcher)
                if not dry:
                    launcher.parent.mkdir(parents=True, exist_ok=True)
                    launcher.write_text('#!/bin/sh\nexec /bin/bash "%s" "$@"\n' % script, encoding="utf-8")
                    launcher.chmod(0o755)
                args = "<string>%s</string>" % launcher
            t = ctx.render(t).replace("{{label}}", label).replace("{{args}}", args).replace(
                "{{seconds}}", str(mins * 60)).replace("{{log}}", str(ctx.log_dir / (job + ".log")))
            write_new(pl, t, dry, log)
            log.append("launchctl load %s" % pl)
            if not dry:
                run(["launchctl", "load", str(pl)])
    elif ctx.os == "linux":
        code, cur = run(["crontab", "-l"])
        if "# second-brain:" + job not in cur:
            every = "*/%d * * * *" % mins if mins < 60 else "%d * * * *" % {"vault-backup": 7, "skills-sync": 15}.get(job, 0)
            line = "%s /bin/bash '%s' >/dev/null 2>&1 # second-brain:%s" % (every, script, job)
            log.append("crontab add: " + line)
            if not dry:
                base = cur.rstrip("\n") + "\n" if code == 0 and cur.strip() else ""
                run(["crontab", "-"], inp=base + line + "\n")
    else:
        bash = shutil.which("bash") or r"C:\Program Files\Git\bin\bash.exe"
        sc = "MINUTE /MO %d" % mins if mins < 60 else "HOURLY"
        log.append('MANUAL (PowerShell): schtasks /Create /F /SC %s /TN "SecondBrain\\%s" /TR "\\"%s\\" -l \\"%s\\""'
                   % (sc, job, bash, script.as_posix()))


def install_bin(ctx: Ctx, names: List[str], dry: bool, log: List[str]) -> None:
    for n in names:
        src = ASSETS / "automations" / n
        dst = ctx.bin_dir / n
        text = ctx.render(src.read_text(encoding="utf-8"))
        if not dst.exists():
            write_new(dst, text, dry, log, 0o755)
        elif dst.read_text(encoding="utf-8", errors="ignore") != text:
            log.append("keep %s (differs from the skill's version; compare before replacing)" % dst)


def bin_status(ctx: Ctx, names: List[str]) -> R:
    res = []
    for n in names:
        dst = ctx.bin_dir / n
        if not dst.exists():
            res.append(("missing", [str(dst)]))
        elif dst.read_text(encoding="utf-8", errors="ignore") != ctx.render((ASSETS / "automations" / n).read_text(encoding="utf-8")):
            res.append(("differs", ["%s differs from the skill's version (yours may be newer: compare)" % dst]))
    return worst(res or [("ok", [])])


def age_min(p: Path) -> Optional[float]:
    try:
        t = dt.datetime.strptime(p.read_text().strip(), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    except (OSError, ValueError):
        return None
    return (dt.datetime.now(dt.timezone.utc) - t).total_seconds() / 60


def s_sync(ctx: Ctx) -> R:
    if not ctx.cfg["github"]["enabled"]:
        return "off", []
    if not (ctx.vault / ".git").exists():
        return "blocked", ["needs git-local and github"]
    res = [bin_status(ctx, ["vault-sync.sh"]), sched_status(ctx, "vault-sync")]
    a = age_min(ctx.log_dir / "vault-sync-last.txt")
    if a is None:
        res.append(("manual", ["no successful push recorded yet (%s)" % (ctx.log_dir / "vault-sync-last.txt")]))
    elif a > 30:
        res.append(("differs", ["last push %d min ago: read %s" % (a, ctx.log_dir / "vault-sync.log")]))
    return worst(res)


def a_sync(ctx: Ctx, dry: bool, fix: bool, replace: bool, log: List[str]) -> None:
    if not dry:
        ctx.log_dir.mkdir(parents=True, exist_ok=True)
    install_bin(ctx, ["vault-sync.sh"], dry, log)
    sched_apply(ctx, "vault-sync", dry, log)


def drive_root(ctx: Ctx) -> Optional[Path]:
    if ctx.cfg["backup"].get("drive_root"):
        return ctx.p(ctx.cfg["backup"]["drive_root"])
    if ctx.os == "macos":
        hits = sorted((ctx.home / "Library" / "CloudStorage").glob("GoogleDrive-*/My Drive"))
        return hits[0] if hits else None
    for c in (Path("G:/My Drive"), ctx.home / "Google Drive" / "My Drive", ctx.home / "My Drive"):
        if c.exists():
            return c
    return None


def s_backup(ctx: Ctx) -> R:
    if not ctx.cfg["backup"]["enabled"]:
        return "off", []
    res = []
    if drive_root(ctx) is None:
        res.append(("manual", ["Google Drive for desktop folder not found (install it, or set backup.drive_root)"]))
    res += [bin_status(ctx, ["vault_backup.py", "vault-backup.sh"]), sched_status(ctx, "vault-backup")]
    log = ctx.vault / ctx.cfg["brain_folder"] / "06 Bridge" / "05 Backup log.md"
    if not log.exists():
        res.append(("manual", ["no backup has run yet (05 Backup log.md missing)"]))
    else:
        runs = [l for l in log.read_text(encoding="utf-8", errors="ignore").splitlines() if l.startswith("### ")]
        if runs and "FAILED" in runs[0]:
            res.append(("differs", ["last backup FAILED: read 05 Backup log.md"]))
    return worst(res)


def a_backup(ctx: Ctx, dry: bool, fix: bool, replace: bool, log: List[str]) -> None:
    if not dry:
        ctx.log_dir.mkdir(parents=True, exist_ok=True)
    install_bin(ctx, ["vault_backup.py", "health_check.py", "vault-backup.sh"], dry, log)
    sched_apply(ctx, "vault-backup", dry, log)


def s_health(ctx: Ctx) -> R:
    if not ctx.cfg["backup"]["enabled"]:
        return "off", []  # it runs from the hourly backup launcher
    st = bin_status(ctx, ["health_check.py"])
    if st[0] != "ok":
        return st
    hl = ctx.log_dir / "vault-health.log"
    if not hl.exists():
        return "manual", ["health check has not run yet (%s)" % hl]
    last = hl.read_text(encoding="utf-8", errors="ignore").strip().splitlines()[-1:]
    if last and " PROBLEM " in last[0]:
        return "differs", ["last health check: " + last[0][:200]]
    return "ok", []


def a_health(ctx: Ctx, dry: bool, fix: bool, replace: bool, log: List[str]) -> None:
    install_bin(ctx, ["health_check.py"], dry, log)


def s_skills(ctx: Ctx) -> R:
    s = ctx.cfg["skills"]
    if not s["enabled"]:
        return "off", []
    lp = ctx.p(s["local_path"])
    res = []
    if not (lp / "tools" / "sync_skills.py").exists():
        res.append(("missing" if s.get("repo_url") else "manual",
                    ["skills repo not at %s%s" % (lp, "" if s.get("repo_url") else " (set skills.repo_url: steps.md#shared-skills)")]))
    if not ctx.p("~/.agents/skills").exists():
        res.append(("missing", ["skills hub ~/.agents/skills (run tools/sync_skills.py)"]))
    if (lp / "tools" / "sync_skills.py").exists():
        res += [bin_status(ctx, ["skills-sync.sh"]), sched_status(ctx, "skills-sync")]
        a = age_min(ctx.log_dir / "skills-sync-last.txt")
        limit = 3 * minutes(ctx, "skills-sync")
        if a is None:
            res.append(("manual", ["no successful skills sync recorded yet (%s)" % (ctx.log_dir / "skills-sync-last.txt")]))
        elif a > limit:
            res.append(("differs", ["last skills sync %d min ago: read %s" % (a, ctx.log_dir / "skills-sync.log")]))
    return worst(res or [("ok", [])])


def a_skills(ctx: Ctx, dry: bool, fix: bool, replace: bool, log: List[str]) -> None:
    s = ctx.cfg["skills"]
    lp = ctx.p(s["local_path"])
    if not lp.exists() and s.get("repo_url"):
        if not clone_repo(s["repo_url"], lp, dry, log):
            return
    tool = lp / "tools" / "sync_skills.py"
    if tool.exists():
        log.append("python3 %s%s" % (tool, " --dry-run" if dry else ""))
        code, out = run([sys.executable, str(tool)] + (["--dry-run"] if dry else []), lp, timeout=300)
        log.extend("  " + l for l in out.splitlines()[-15:])
    if tool.exists() or s.get("repo_url"):
        if not dry:
            ctx.log_dir.mkdir(parents=True, exist_ok=True)
        install_bin(ctx, ["skills-sync.sh"], dry, log)
        sched_apply(ctx, "skills-sync", dry, log)


def s_cli_hub(ctx: Ctx) -> R:
    c = ctx.cfg["cli_hub"]
    if not c["enabled"]:
        return "off", []
    if ctx.os != "macos":
        return "off", ["macOS only"]
    for app in ("/Applications/CLI Hub.app", "~/Applications/CLI Hub.app"):
        if ctx.p(app).exists():
            return "ok", []
    lp = ctx.p(c["local_path"])
    if (lp / "Package.swift").exists():
        return "missing", ["CLI Hub.app not built yet: build it from %s (steps.md#cli-hub)" % lp]
    return ("missing" if c.get("repo_url") else "manual"), [
        "CLI Hub repo not at %s%s (not cloned or not built yet)" % (
            lp, "" if c.get("repo_url") else "; set cli_hub.repo_url")]


def a_cli_hub(ctx: Ctx, dry: bool, fix: bool, replace: bool, log: List[str]) -> None:
    """Clones the repo only. The Swift build takes minutes, so the commands are printed and the
    assistant asks the user before running them. Never sudo."""
    c = ctx.cfg["cli_hub"]
    lp = ctx.p(c["local_path"])
    if not lp.exists() and c.get("repo_url"):
        if not clone_repo(c["repo_url"], lp, dry, log):
            return
        if dry:
            log.append("NOTE: after the clone, the build commands are printed (not checked in a dry run)")
            return
    log.append("NOTE: this builds code from the cloned repo. Audit it first (skill-reviewer audit, steps.md#cli-hub).")
    if not (lp / "Package.swift").exists():
        log.append("NOTE: no Package.swift at %s: nothing to build" % lp)
        return
    if not shutil.which("swift"):
        log.append("swift not found: install the Command Line Tools first (xcode-select --install), then run apply cli-hub again")
        return
    log.append("NOT RUN (takes minutes; ask the user first). Build commands:")
    log.append('  cd "%s" && swift build' % lp)
    log.append('  cd "%s" && scripts/build-app.sh' % lp)
    log.append('  mkdir -p ~/Applications && cp -R "%s/build/CLI Hub.app" ~/Applications/' % lp)


def tracker_projects(ctx: Ctx) -> List[Path]:
    root = ctx.vault / "Projects"
    if not root.is_dir():
        return []
    return sorted(d for d in root.iterdir() if d.is_dir() and not d.name.startswith((".", "98", "95")))


CHECKLIST = "Tracker checklist.json"


def s_tracker(ctx: Ctx) -> R:
    c = ctx.cfg["tracker"]
    if not c["enabled"]:
        return "off", []
    lp = ctx.p(c["local_path"])
    if not (lp / "sync" / "build_index.py").exists():
        return ("missing" if c.get("repo_url") else "manual",
                ["tracker code not at %s%s" % (lp, "" if c.get("repo_url") else " (set tracker.repo_url: steps.md#tracker)")])
    if ctx.cfg["projects_folder"] != "Projects":
        return "manual", ["the tracker scans a folder named Projects; yours is %s (rename it or ask the tracker's maker)" % ctx.cfg["projects_folder"]]
    dirs = tracker_projects(ctx)
    if not dirs:
        return "manual", ["no project folders in %s/Projects yet" % ctx.vault]
    lacking = [d.name for d in dirs if not (d / CHECKLIST).exists()]
    if lacking:
        return "differs", ["no %s in: %s" % (CHECKLIST, ", ".join(lacking))]
    # Check never runs code from the cloned repo: only that each file parses as JSON.
    broken = []
    for d in dirs:
        try:
            with open(str(d / CHECKLIST), encoding="utf-8") as fh:
                json.load(fh)
        except (OSError, ValueError) as e:
            broken.append("%s/%s: not valid JSON (%s)" % (d.name, CHECKLIST, str(e).splitlines()[0][:80]))
    if broken:
        return "differs", broken[:8]
    return "ok", []


def a_tracker(ctx: Ctx, dry: bool, fix: bool, replace: bool, log: List[str]) -> None:
    c = ctx.cfg["tracker"]
    lp = ctx.p(c["local_path"])
    if ctx.cfg["projects_folder"] != "Projects":
        log.append("MANUAL: the tracker scans a folder named Projects; yours is %s. Nothing written "
                   "(rename it or ask the tracker's maker)." % ctx.cfg["projects_folder"])
        return
    cloned_now = False
    if not lp.exists() and c.get("repo_url"):
        if not clone_repo(c["repo_url"], lp, dry, log):
            return
        cloned_now = True
    template = json.loads((ASSETS / "tracker" / CHECKLIST).read_text(encoding="utf-8"))
    for d in tracker_projects(ctx):
        dst = d / CHECKLIST
        if dst.exists():
            continue  # never overwrite
        doc = dict(template, name=re.sub(r"^\d+\s+", "", d.name), folder="Projects/" + d.name,
                   started=dt.date.today().isoformat())
        write_new(dst, json.dumps(doc, indent=2, ensure_ascii=False) + "\n", dry, log)
    build = lp / "sync" / "build_index.py"
    validate = lp / "sync" / "validate.py"
    out = ctx.p(c["output"])
    if build.exists():
        log.append("NOTE: runs code from the cloned tracker repo (python3 -I). Audit it first (skill-reviewer audit, steps.md#tracker).")
        files = [str(d / CHECKLIST) for d in tracker_projects(ctx) if (d / CHECKLIST).exists()]
        if validate.exists() and files:
            log.append("python3 -I %s <%d checklist file(s)>" % (validate, len(files)))
            if not dry:
                code, msg = run([sys.executable, "-I", str(validate)] + files, timeout=30)
                if code != 0:
                    bad = [l.strip() for l in msg.splitlines() if l.startswith(("FAIL", "  -"))][:6] or [msg[-200:]]
                    log.append("FAILED validate.py (exit %d): %s" % (code, "; ".join(bad)))
                    return
        log.append("python3 -I %s %s %s" % (build, ctx.vault, out))
        if not dry:
            out.parent.mkdir(parents=True, exist_ok=True)
            code, msg = run([sys.executable, "-I", str(build), str(ctx.vault), str(out)], timeout=60)
            log.append("  " + (msg.splitlines()[-1] if msg else "no output"))
            if code != 0:
                log.append("FAILED build_index.py (exit %d)" % code)
                return
    elif cloned_now and dry:
        log.append("NOTE: after the clone, the checklists are validated and the data file built (not checked in a dry run)")
    else:
        log.append("NOTE: tracker code not found at %s: nothing built" % lp)
    viewer = lp / "viewer" / "index.html"
    log.append("NOTE: open the viewer. macOS/Linux: cp %s %s/ && cd %s && python3 -m http.server --bind 127.0.0.1 8000"
               % (viewer, out.parent, out.parent))
    log.append('NOTE: Windows (PowerShell/cmd): copy "%s" "%s" && cd /d "%s" && py -m http.server --bind 127.0.0.1 8000'
               % (viewer, out.parent, out.parent))
    log.append("NOTE: then open http://127.0.0.1:8000")


def learning_dir(ctx: Ctx) -> Path:
    return ctx.brain / ("07 Learning" if ctx.numbered else "Learning")


def s_learning(ctx: Ctx) -> R:
    if not ctx.cfg["learning"]["enabled"]:
        return "off", []
    d = learning_dir(ctx)
    miss = [n for n in ("00 Start here.md", "profile.json") if not (d / n).exists()]
    return ("missing", miss) if miss else ("ok", [])


START_LEARNING = """# Learning on the Go

This folder is the memory of your optional AI tutor. While an agent works for you, it explains only the
things you do not know yet, in short cards, and remembers what you already know so it never repeats itself.

## The files
- `profile.json`: what you know, level by level (0 new, 1 heard of it, 2 can explain it, 3 can do it alone).
  It is private to you and is written only by the script, never by hand and never by an agent.
- `00 Start here.md`: this note.
- The question bank and the concept list live in the skill (`learning-on-the-go/assets/concepts.md`), not here.

## Switch it on or off
Modes: `off` (no cards), `explain` (cards for new things), `teach` (cards plus quick checks).
```
python3 ~/.agents/skills/learning-on-the-go/scripts/learn.py mode explain
```
See where you stand: `python3 ~/.agents/skills/learning-on-the-go/scripts/learn.py status`
"""


def a_learning(ctx: Ctx, dry: bool, fix: bool, replace: bool, log: List[str]) -> None:
    d = learning_dir(ctx)
    start, prof = d / "00 Start here.md", d / "profile.json"
    if not d.exists():
        log.append("create %s/" % d)
        if not dry:
            d.mkdir(parents=True)
    if not start.exists():
        log.append("create %s" % start)
        if not dry:
            start.write_text(ctx.render(START_LEARNING), encoding="utf-8")
    if not prof.exists():  # the owner opted in by enabling this step, so the mode starts as "explain"
        log.append("create %s" % prof)
        if not dry:
            prof.write_text(json.dumps({"version": 1, "mode": "explain", "max_cards_per_task": 5, "concepts": {}},
                                       indent=2) + "\n", encoding="utf-8")


def project_dirs(ctx: Ctx) -> List[Path]:
    root = ctx.vault / ctx.cfg["projects_folder"]
    if not root.exists():
        return []
    return sorted(d for d in root.iterdir() if d.is_dir() and re.match(r"^\d\d ", d.name))


def s_projects(ctx: Ctx) -> R:
    dirs = project_dirs(ctx)
    if not dirs:
        return "missing", ["no numbered project folder yet"]
    res = []
    for d in dirs:
        for src in templates("project"):
            st, det = file_status(src, d / src.relative_to(ASSETS / "project"), ctx)
            if st != "ok":
                res.append((st, ["%s/%s" % (d.name, x) if "/" not in x else x for x in det]))
    return worst(res or [("ok", [])])


def a_projects(ctx: Ctx, dry: bool, fix: bool, replace: bool, log: List[str]) -> None:
    dirs = project_dirs(ctx) or [ctx.vault / ctx.cfg["projects_folder"] / ctx.cfg["first_project"]]
    for d in dirs:
        sync_files(ctx, [(s, d / s.relative_to(ASSETS / "project")) for s in templates("project")], dry, fix, replace, log,
                   subst={"<project>": d.name})


def trash_due(ctx: Ctx) -> List[Tuple[str, str]]:
    root = ctx.vault / ctx.cfg["trash_folder"]
    out = []
    if not root.exists():
        return out
    today = dt.date.today()
    for d in sorted(root.iterdir()):
        if not d.is_dir():
            continue
        purge = None
        rd = d / "README.txt"
        if rd.exists():
            m = re.search(r"(\d{4}-\d{2}-\d{2})", rd.read_text(encoding="utf-8", errors="ignore").split("urge", 1)[-1])
            purge = m.group(1) if m else None
        if purge is None:
            try:
                purge = (dt.date.fromisoformat(d.name[:10]) + dt.timedelta(days=PURGE_DAYS)).isoformat()
            except ValueError:
                continue
        if dt.date.fromisoformat(purge) <= today:
            out.append((d.name, purge))
    return out


def root_allowlist(ctx: Ctx) -> set:
    c = ctx.cfg
    return {"00 Start here.md", c["trash_folder"], c["brain_folder"], c["human_folder"], c["machine_folder"], c["projects_folder"],
            "AGENTS.md", "CLAUDE.md", "GEMINI.md", "README.md"}  # repo rule files at the root are allowed


def s_root_guard(ctx: Ctx) -> R:
    """Zero-token: the vault root holds only the zones, the trash and 00 Start here.md (hidden entries ignored)."""
    if not ctx.vault.is_dir():
        return "ok", []
    allowed = root_allowlist(ctx)
    extra = sorted(p.name for p in ctx.vault.iterdir() if not p.name.startswith(".") and p.name not in allowed)
    if extra:
        return "warn", ["not allowed at the vault root: %s. Move each into a zone (%s, %s, %s, %s) or %s." % (
            ", ".join(extra), ctx.cfg["brain_folder"], ctx.cfg["human_folder"], ctx.cfg["machine_folder"],
            ctx.cfg["projects_folder"], ctx.cfg["trash_folder"])]
    return "ok", []


def s_trash(ctx: Ctx) -> R:
    if not (ctx.vault / ctx.cfg["trash_folder"]).exists():
        return "missing", [ctx.cfg["trash_folder"]]
    due = trash_due(ctx)
    return ("ok", ["%d trash folder(s) past purge date: ask the owner (brain_setup.py trash)" % len(due)] if due else [])


def a_trash(ctx: Ctx, dry: bool, fix: bool, replace: bool, log: List[str]) -> None:
    d = ctx.vault / ctx.cfg["trash_folder"]
    if not d.exists():
        log.append("create %s/" % d)
        if not dry:
            d.mkdir(parents=True)


class Step:
    def __init__(self, sid: str, title: str, check, apply=None, needs: Tuple[str, ...] = ()):
        self.id, self.title, self.check, self.apply, self.needs = sid, title, check, apply, needs


STEPS = [
    Step("software", "Obsidian, git, Python, GitHub CLI, Drive, your LLM tools", s_software),
    Step("config", "Your names and choices (.second-brain/config.json)", s_config),
    Step("organization", "How the vault is organized: accept the default rules or write your own", s_organization, a_organization, ("config",)),
    Step("delegations", "What agents may do on your behalf (merge, create repos, rename...): asked once, saved per project", s_delegations, a_delegations, ("config",)),
    Step("folders", "Vault folders, one '00 Start here.md' per level", s_files(is_skeleton), a_files(is_skeleton), ("config",)),
    Step("rules", "Shared rules, consent, operating model, model map, LLM adapters", s_files(is_rules), a_files(is_rules), ("config",)),
    Step("knowledge", "Templates, logs, lessons, playbooks", s_files(is_knowledge), a_files(is_knowledge), ("config",)),
    Step("handoffs", "How LLMs hand work to each other: handoff page, Requests, Change log, Findings (swappable)", s_files(is_handoffs), a_files(is_handoffs), ("config",)),
    Step("trash", "Dated trash folder and purge check", s_trash, a_trash, ("config",)),
    Step("root-guard", "Vault root holds only the zones, 00 Start here.md and the trash (warns, never moves)", s_root_guard, None, ("config",)),
    Step("llm-wiring", "Each LLM tool loads the vault rules", s_wiring, a_wiring, ("config",)),
    Step("git-local", "Vault is a git repo with secret scan", s_git_local, a_git_local, ("config",)),
    Step("github", "Private GitHub copy + gitleaks", s_github, a_github, ("git-local",)),
    Step("sync-job", "Vault <-> GitHub sync job", s_sync, a_sync, ("git-local",)),
    Step("backup-job", "Hourly Google Drive backup + restore playbook", s_backup, a_backup, ("config",)),
    Step("health-check", "Health check writes Inbox alerts", s_health, a_health, ("config",)),
    Step("shared-skills", "One copy of every skill for every LLM", s_skills, a_skills),
    Step("cli-hub", "Optional, macOS: CLI Hub app, one window to launch and update your AI CLIs", s_cli_hub, a_cli_hub),
    Step("tracker", "Optional: all-projects tracker (one page with the progress of every project)", s_tracker, a_tracker, ("config",)),
    Step("learning", "Optional: Learning on the Go tutor (explains what agents do, remembers what you know)", s_learning, a_learning, ("config",)),
    Step("projects", "Projects with State block, 91 Findings, 92 Status log and 94 Scope", s_projects, a_projects, ("config",)),
    Step("admin-project", "One admin project in your main LLM: second brain upkeep + skills (+ weekly audit)", s_admin, a_files(is_admin), ("config",)),
]
BY_ID = {s.id: s for s in STEPS}
# 'apply' with no step names only touches the vault and the tools' rules files. Steps that create
# repos, schedule jobs or clone code must be named one by one, after the user said yes.
SAFE_DEFAULT = ["organization", "delegations", "folders", "rules", "knowledge", "handoffs", "trash", "projects", "admin-project", "git-local", "llm-wiring"]


def check_all(ctx: Ctx) -> List[Dict]:
    out, status = [], {}
    for s in STEPS:
        blocked = [n for n in s.needs if status.get(n) in ("missing", "blocked")]
        if blocked:
            st, det = "blocked", ["needs " + ", ".join(blocked)]
        else:
            try:
                st, det = s.check(ctx)
            except Exception as e:  # a check must never crash the report
                st, det = "manual", ["check failed: %s" % e]
        status[s.id] = st
        out.append({"id": s.id, "title": s.title, "status": st, "details": det, "can_apply": bool(s.apply)})
    return out


ICON = {"ok": "OK     ", "missing": "MISSING", "differs": "DIFFERS", "manual": "MANUAL ", "off": "OFF    ", "blocked": "BLOCKED"}

# ---------------------------------------------------------------- CLI


def guide_text(sid: str, explain: bool, ctx: Ctx) -> str:
    """The step's section of references/steps.md; with explanations off, the '### Why' parts are dropped."""
    text = (SKILL / "references" / "steps.md").read_text(encoding="utf-8")
    m = re.search(r"^## %s\b.*?(?=^## |\Z)" % re.escape(sid), text, re.S | re.M)
    if not m:
        return ""
    sec = m.group(0)
    if not explain:
        sec = re.sub(r"^### Why.*?(?=^### |\Z)", "", sec, flags=re.S | re.M)
    return ctx.render(sec).rstrip() + "\n"



def parse_set(items: List[str], cfg: Dict) -> Dict:
    for it in items:
        k, _, v = it.partition("=")
        val: object = v
        if v.lower() in ("true", "false"):
            val = v.lower() == "true"
        elif v.isdigit():
            val = int(v)
        elif k in ("llms", "delegations.default"):
            val = [x.strip() for x in v.split(",") if x.strip() and x.strip().lower() != "none"]
        node = cfg
        parts = k.split(".")
        for p in parts[:-1]:
            node = node.setdefault(p, {})
        node[parts[-1]] = val
    return cfg


def main(argv: Optional[List[str]] = None, home: Optional[Path] = None, osn: Optional[str] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["init", "check", "apply", "guide", "explain", "trash"])
    ap.add_argument("steps", nargs="*", help="apply/guide: step ids; explain: on | off")
    ap.add_argument("--vault")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="init: e.g. github.user=alex")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--fix", action="store_true", help="apply: also add missing lines/sections (proposal files for notes)")
    ap.add_argument("--replace", action="store_true", help="apply: replace differing notes (old copy to trash)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_intermixed_args(argv)  # 3.9-3.12: positional steps may follow --vault
    home = home or Path.home()
    vault = find_vault(a.vault, home)
    cfg, has_cfg = load_cfg(vault)
    ctx = Ctx(vault, home, cfg, osn or os_name())

    if a.command == "init":
        f = vault / ".second-brain" / "config.json"
        cur = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        new = parse_set(a.set, cur)
        if any(x.startswith("delegations.default=") for x in a.set) and not any(
                x.startswith("delegations.asked=") for x in a.set):
            new.setdefault("delegations", {})["asked"] = dt.date.today().isoformat()
        new.setdefault("vault_path", str(vault))
        print(("would write " if a.dry_run else "wrote ") + str(f))
        print(json.dumps(merge(DEFAULTS, new), indent=2))
        if not a.dry_run:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(new, indent=2) + "\n", encoding="utf-8")
            ptr = home / ".second-brain" / "vault-path"
            ptr.parent.mkdir(parents=True, exist_ok=True)
            ptr.write_text(str(vault) + "\n", encoding="utf-8")
        return 0

    if a.command == "explain":
        if not a.steps or a.steps[0] not in ("on", "off"):
            print("Explanations are %s. Change with: explain on | explain off" % ("on" if cfg.get("explain", True) else "off"))
            return 0
        f = vault / ".second-brain" / "config.json"
        cur = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        cur["explain"] = a.steps[0] == "on"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(cur, indent=2) + "\n", encoding="utf-8")
        print("Explanations %s." % a.steps[0])
        return 0

    if a.command == "guide":
        ids = a.steps or [r["id"] for r in check_all(ctx) if r["status"] in ("missing", "differs", "warn", "manual", "blocked")][:1]
        for i in ids:
            print(guide_text(i, bool(cfg.get("explain", True)), ctx) or "No guide for '%s'." % i)
        return 0

    if a.command == "trash":
        due = trash_due(ctx)
        for name, purge in due:
            print("due   %s/%s  (purge date %s)" % (cfg["trash_folder"], name, purge))
        print("%d folder(s) due. Nothing was purged: ask the owner, then move them out by hand." % len(due))
        return 0

    if a.command == "apply":
        if not has_cfg and not a.dry_run:
            print("No config yet: run 'init' first (see SKILL.md step 2).")
            return 3
        ids = a.steps or [s for s in SAFE_DEFAULT]
        bad = [i for i in ids if i not in BY_ID or not BY_ID[i].apply]
        if bad:
            print("cannot apply: " + ", ".join(bad))
            return 2
        states = {r["id"]: r["status"] for r in check_all(ctx)}
        failed = False
        for i in ids:
            if states.get(i) == "off":
                print("[%s] off in your config: nothing done (turn it on with init --set ...)" % i)
                continue
            log: List[str] = []
            BY_ID[i].apply(ctx, a.dry_run, a.fix, a.replace, log)
            print("[%s] %s" % (i, "nothing to do" if not log else ""))
            for l in log:
                plain = l.startswith(("NOTE", "FAILED", "MANUAL", "NOT RUN"))
                print("  " + ("would " if a.dry_run and not plain else "") + l)
                failed = failed or l.startswith("FAILED")
        return 1 if failed else 0

    res = check_all(ctx)
    if a.json:
        print(json.dumps({"vault": str(vault), "config": has_cfg, "steps": res}, indent=2))
        return 0
    print("Second brain check · vault: %s · os: %s · explanations: %s%s" % (
        vault, ctx.os, "on" if cfg.get("explain", True) else "off", "" if has_cfg else " · NO CONFIG YET"))
    for r in res:
        print("%s %-14s %s" % (ICON[r["status"]], r["id"], r["title"]))
        for d in r["details"][:8]:
            print("        - " + d)
    todo = [r["id"] for r in res if r["status"] in ("missing", "differs", "blocked")]
    print("\nAll done." if not todo else "\nTo do: " + ", ".join(todo) + "\nNext: brain_setup.py guide " + todo[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())
