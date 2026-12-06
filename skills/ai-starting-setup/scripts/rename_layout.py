#!/usr/bin/env python3
"""Rename vault notes/folders from a map and rewrite every reference to them.

Obsidian only updates links when you rename inside Obsidian, and never updates
plain-text paths ("01 LLM Rules/Shared rules.md") or code. This script does both.

  python3 rename_layout.py --vault <vault> --map <map.json> [--also <dir> ...] [--apply]

map.json: {"renames": [["old/rel/path", "new/rel/path"], ...]}  (files or folders,
paths relative to the vault). Default is a dry run: prints every move and every
rewritten reference. --apply moves with `git mv` when the vault is a git repo
(plain move otherwise), rewrites references in the vault (trash excluded) and in
any --also folders, then fails if an old reference is still left.
Never deletes. Python 3.9+, stdlib only.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Tuple
from urllib.parse import quote

TEXT_EXT = {".md", ".txt", ".py", ".sh", ".json", ".toml", ".yml", ".yaml", ".plist", ".mjs", ".js", ".canvas", ".base", ""}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".obsidian", ".second-brain"}
SKIP_NAMES = {".gitattributes"}  # changed by hand in a separate commit (union-merge transition)


def tails(old: str, new: str, trash: str = "98 Trash") -> List[Tuple[str, str]]:
    """Every textual form a reference to `old` can take, paired with its replacement.

    Suffixes of the old path that still contain the changed part map to the same
    suffix of the new path; shorter suffixes (just the base name) map to the new
    base name."""
    o, n = old.strip("/").split("/"), new.strip("/").split("/")
    if n[0] == trash:  # moved to trash: only the full path is rewritten
        return [(old.strip("/"), new.strip("/"))]
    common = 0
    while common < min(len(o), len(n)) - 1 and o[common] == n[common]:
        common += 1
    pairs = []
    for k in range(len(o), 0, -1):
        start = len(o) - k
        if start <= common:
            pairs.append(("/".join(o[start:]), "/".join(o[start:common] + n[common:])))
        elif k == 1 and "." not in o[-1]:
            continue  # bare folder names are too generic to rewrite safely
        else:
            pairs.append(("/".join(o[start:]), n[-1] if k == 1 else "/".join(n[common:])))
    out = []
    for a, b in pairs:
        if a != b:
            out.append((a, b))
            qa, qb = quote(a, safe="/'"), quote(b, safe="/'")
            if qa != a:
                out.append((qa, qb))
    return out


def build_pattern(pairs: List[Tuple[str, str]]):
    pairs = sorted(set(pairs), key=lambda p: -len(p[0]))
    alts = "|".join(re.escape(a) for a, _ in pairs)
    # Not part of a longer name, and not already numbered ("01 X" / "01%20X").
    # Wikilinks name notes without ".md": [[path/Name]], [[Name|alias]], [[Name#heading]].
    wiki = sorted({(a[:-3], b[:-3]) for a, b in pairs if a.endswith(".md") and b.endswith(".md")}, key=lambda p: -len(p[0]))
    walts = "|".join(re.escape(a) for a, _ in wiki) or "(?!)"
    pat = re.compile(r"(?<![\w\-])(?<!\d\d )(?<!\d\d%20)(?:(?:" + alts + r")(?![\w\-]|\.\w)|(?:" + walts + r")(?=\||#|\]\]))")
    table = dict(pairs)
    table.update(dict(wiki))
    return pat, table


def text_files(root: Path, exclude: List[Path]):
    for p in root.rglob("*"):
        if any(part in SKIP_DIRS for part in p.relative_to(root).parts):
            continue
        if any(ex == p or ex in p.parents for ex in exclude):
            continue
        if p.is_file() and p.suffix.lower() in TEXT_EXT and p.name not in SKIP_NAMES:
            yield p


def _swap(m, table) -> str:
    """Replacement for one match, or the match itself when rewriting would be wrong."""
    old, text, i = m.group(0), m.string, m.start()
    new = table[old]
    # Already rewritten: "95 Archive/X" must not become "95 Archive/95 Archive/X".
    if new.endswith(old) and text[:i].endswith(new[: -len(old)]):
        return old
    # A bare name after "/" belongs to another folder's path ("Other/Name.md"),
    # unless it is a relative "./" or "../" link.
    if "/" not in old and "%2F" not in old and text[:i].endswith("/") and not text[:i].endswith(("./", "../")):
        return old
    return new


def rewrite(files, pat, table, apply: bool) -> Dict[Path, int]:
    changed = {}
    for f in files:
        try:
            s = f.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        new, n = s, 0
        for _ in range(4):  # a folder and a file inside it can both be renamed: repeat until stable
            hits = []

            def repl(m):
                r = _swap(m, table)
                if r != m.group(0):
                    hits.append(1)
                return r
            new = pat.sub(repl, new)
            n += len(hits)
            if not hits:
                break
        if n:
            changed[f] = n
            if apply:
                f.write_text(new, encoding="utf-8")
    return changed


LINK = re.compile(r"\]\(([^)\s]+?\.md)(?:#[^)]*)?\)")


def broken_links(f: Path) -> List[str]:
    """Relative Markdown links in f that point at no file (a file moved to another depth keeps old ../ paths)."""
    from urllib.parse import unquote
    try:
        s = f.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return []
    return [t for t in LINK.findall(s) if "://" not in t and not (f.parent / unquote(t)).exists()]


def is_git(vault: Path) -> bool:
    return (vault / ".git").exists()


def move(vault: Path, old: str, new: str, apply: bool) -> str:
    src, dst = vault / old, vault / new
    if not src.exists():
        return "SKIP (missing) " + old
    if dst.exists() and not (src.is_dir() and dst.is_dir()):
        return "BLOCKED (target exists) " + new
    if apply:
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir() and dst.is_dir():  # merge folders (e.g. trash into trash)
            for child in sorted(src.iterdir()):
                r = move(vault, old + "/" + child.name, new + "/" + child.name, apply)
                if not r.startswith("MOVED"):
                    return r
            src.rmdir()
        elif is_git(vault) and subprocess.run(["git", "ls-files", "--error-unmatch", old], cwd=vault,
                                              capture_output=True).returncode == 0:
            subprocess.run(["git", "mv", old, new], cwd=vault, check=True)
        else:
            shutil.move(str(src), str(dst))
    return "MOVED " + old + " -> " + new


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--vault", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--also", action="append", default=[], help="other folders whose references to rewrite")
    ap.add_argument("--trash", default="98 Trash", help="trash folder (never rewritten)")
    ap.add_argument("--brain", default="", help="replaces __BRAIN__ in the map (your brain folder name)")
    ap.add_argument("--human", default="", help="replaces __HUMAN__ in the map (your human folder name)")
    ap.add_argument("--machine", default="", help="replaces __MACHINE__ in the map (your machine folder name)")
    ap.add_argument("--exclude", action="append", default=[], help="files or folders never rewritten")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    vault = Path(a.vault).expanduser().resolve()
    renames = json.loads(Path(a.map).read_text(encoding="utf-8"))["renames"]
    for tok, val in (("__BRAIN__", a.brain), ("__HUMAN__", a.human), ("__MACHINE__", a.machine)):
        if val:
            renames = [[o.replace(tok, val), n.replace(tok, val)] for o, n in renames]
    pairs = []
    for old, new in renames:
        pairs += tails(old, new, a.trash)
    # A bare base name is only safe when it is unique among all renames' old names.
    bases = [o.strip("/").split("/")[-1] for o, _ in renames]
    dup = {b for b in bases if bases.count(b) > 1}
    pairs = [(x, y) for x, y in pairs if "/" in x or x.replace("%20", " ") not in dup]
    pat, table = build_pattern(pairs)

    verb = "" if a.apply else "(dry run) "
    for old, new in renames:
        r = move(vault, old, new, a.apply)
        print(verb + r)
        if r.startswith("BLOCKED"):
            return 2
        if a.apply and r.startswith("MOVED"):  # drop folders the move left empty (never non-empty ones)
            d = (vault / old).parent
            while d != vault and d.is_dir() and not any(d.iterdir()):
                d.rmdir()
                d = d.parent
    roots = [vault] + [Path(x).expanduser().resolve() for x in a.also]
    excl = [Path(x).expanduser().resolve() for x in a.exclude] + [Path(a.map).resolve(), Path(__file__).resolve()]
    total = 0
    for root in roots:
        ch = rewrite(text_files(root, excl + [vault / a.trash]), pat, table, a.apply)
        for f, n in sorted(ch.items()):
            print("%sREWRITE %d ref(s) in %s" % (verb, n, f.relative_to(root)))
            total += n
    print("%s%d move(s), %d reference(s) rewritten" % (verb, len(renames), total))
    if a.apply:
        for old, new in renames:
            moved = vault / new
            for f in ([moved] if moved.is_file() else sorted(moved.rglob("*.md")) if moved.is_dir() else []):
                if f.suffix == ".md" and a.trash not in f.relative_to(vault).parts:
                    for t in broken_links(f):
                        print("WARN broken link in %s: %s (fix its ../ depth by hand)" % (f.relative_to(vault), t))
        left = []
        for root in roots:
            left += [(f, n) for f, n in rewrite(text_files(root, excl + [vault / a.trash]),
                                                 pat, table, False).items()]
        if left:
            for f, n in left:
                print("LEFT %d old ref(s) in %s" % (n, f))
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
