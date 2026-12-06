#!/usr/bin/env python3
"""Automatic AI-activity log: one line per AI change, written by a hook, not by hand.

Wire it as a hook in each AI tool (Claude Code ``PostToolUse`` on
Write|Edit|MultiEdit|NotebookEdit and ``Stop``; Gemini CLI / Codex hooks that
pass JSON on stdin work the same). The hook sends one JSON event on stdin; this
script appends a line to ``<vault>/Machine/04 logs/ai-activity/YYYY-MM-DD.md``:

    HH:MM · <tool> · <session8> · <action> · <path relative to vault or repo:name>

Rules: never blocks the AI (always exits 0 unless --strict), never logs file
contents, prompts or secrets (only tool name, file path and session id), skips
events with nothing to log. Python 3.9+, stdlib only.
"""
import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path

LOG_DIR = Path("Machine") / "04 logs" / "ai-activity"
EDIT_TOOLS = {"Write": "write", "Edit": "edit", "MultiEdit": "edit", "NotebookEdit": "edit",
              "write_file": "write", "replace": "edit", "apply_patch": "edit"}


def describe(event, vault):
    """Return (action, target) or None when the event changes nothing."""
    name = event.get("hook_event_name") or event.get("event") or ""
    tool = event.get("tool_name") or ""
    if name in ("Stop", "SessionEnd"):
        return ("turn-end" if name == "Stop" else "session-end", Path(event.get("cwd") or ".").name)
    action = EDIT_TOOLS.get(tool)
    if not action:
        return None
    ti = event.get("tool_input") or {}
    path = ti.get("file_path") or ti.get("path") or ti.get("notebook_path") or ""
    if not path:
        return (action, "?")
    p = Path(path)
    try:
        return (action, str(p.resolve().relative_to(vault.resolve())))
    except ValueError:
        cwd = Path(event.get("cwd") or ".")
        try:
            return (action, "{}:{}".format(cwd.name, p.resolve().relative_to(cwd.resolve())))
        except ValueError:
            return (action, "outside:" + p.name)


def main(argv=None, stdin=None, now=None):
    ap = argparse.ArgumentParser(description="Append one AI-activity line from a hook event on stdin.")
    ap.add_argument("--vault", default=os.environ.get("BRAIN_VAULT", ""), help="vault root (or env BRAIN_VAULT)")
    ap.add_argument("--agent", default="claude-code", help="name of the AI tool writing the event")
    ap.add_argument("--strict", action="store_true", help="exit 1 on problems (tests); hooks leave it off")
    args = ap.parse_args(argv)
    try:
        vault = Path(args.vault).expanduser()
        if not args.vault or not vault.is_dir():
            raise ValueError("vault not found")
        event = json.loads((stdin or sys.stdin).read() or "{}")
        d = describe(event, vault)
        if d is None:
            return 0
        now = now or dt.datetime.now()
        session = str(event.get("session_id") or "-")[:8]
        line = "{} · {} · {} · {} · {}\n".format(now.strftime("%H:%M"), args.agent, session, d[0], d[1])
        f = vault / LOG_DIR / "{}.md".format(now.date().isoformat())
        f.parent.mkdir(parents=True, exist_ok=True)
        if not f.exists():
            f.write_text("# AI activity {}\n\nOne line per AI change (hook, ai_log.py). Time · tool · session · action · path.\n\n"
                         .format(now.date().isoformat()), encoding="utf-8")
        with f.open("a", encoding="utf-8") as fh:
            fh.write(line)
        return 0
    except Exception as e:  # noqa: BLE001 - a log must never break the AI's work
        if args.strict:
            print(json.dumps({"ok": False, "error": type(e).__name__}))
            return 1
        return 0


if __name__ == "__main__":
    sys.exit(main())
