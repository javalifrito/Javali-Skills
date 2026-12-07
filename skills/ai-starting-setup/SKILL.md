---
name: ai-starting-setup
description: Set up, check or repair a multi-LLM second brain in Obsidian (vault folders, shared rules for every LLM, GitHub sync, Google Drive backup, health alerts, shared skills). Use when someone wants to start a second brain from zero, rebuild one, or check that theirs is complete.
---

# Ai-Starting-Setup

*(Folder and skill id: `ai-starting-setup`. Formerly `second-brain-setup`.)*

Guides a person, step by step, to a second brain that every LLM tool shares: one Obsidian vault with shared rules, three copies (computer, private GitHub repo, Google Drive backup), zero-token sync and backup jobs with alerts, and one shared copy of every skill. It works from any LLM tool that can run a terminal command (Claude Code, Codex, Antigravity, Gemini CLI, and others). Tools without a terminal follow `references/steps.md` by hand.

The script `scripts/brain_setup.py` (Python 3.9+, no installs) is the single source of truth: it checks every step the same way for every LLM, and it **never overwrites and never deletes**.

## Rules for you, the assistant
1. **Explain, unless told not to.** Run `guide <step>` and follow its text. When explanations are on, tell the user *why* the step exists and *what* it will change before doing it. When the user says "skip explanations", "no explanations" or "just the steps", run `explain off` and from then on give only the steps. "Explanations on" turns them back. Mention this switch once, at the start.
2. **Every copyable thing goes in its own code block**: each command, path, prompt, line to paste, URL to open and value to type. One item per block, so the user can tap Copy once. Never put two commands in one block unless they must run together.
3. **Check before you change.** Run `check` first. Skip steps that are `OK`. For `DIFFERS`, show the user what differs and ask: keep theirs, add the missing parts, or replace (the old file goes to trash). Never decide for them.
4. **Ask before anything outside the vault**: installing software, creating a GitHub repo, scheduling jobs, editing an LLM tool's settings file, cloning a skills repo. Say what it does and wait for yes.
5. **Tailor, don't force.** Ask for names and choices in step 2 (owner name, brain folder name, which LLMs, GitHub on/off, Drive backup on/off). Defaults reproduce the reference setup; the user may change any of them.
6. **Never handle secrets.** Never ask the user to paste a password or token into the chat. Sign-ins happen in the tool's own window (for example `gh auth login`).
7. **Audit before you add skills.** The `shared-skills` step brings skills in through the one-command installer from the repo README (or the release zip). Every new third-party skill, and any third-party repo that `cli-hub` or `tracker` would build or run, goes through `skill-reviewer audit` first, and nothing is installed until the owner has seen the verdict.
8. Stay beginner-friendly: one action per step, say which app to open, what to type or click, and what the user should see.

## How to run it
Run the script from this skill's folder:

```
python3 scripts/brain_setup.py check --vault "<path to the vault>"
```

On Windows use `py` instead of `python3`. After step 2 the vault path is remembered, so `--vault` can be left out.

| Command | What it does |
|---|---|
| `check` | Status of every step: OK, MISSING, DIFFERS, MANUAL (needs the user), OFF (turned off in config), BLOCKED (an earlier step is missing). Ends with the next step to do |
| `guide <step>` | The step's instructions (why + what to do). With no step: the first one still to do |
| `init --set key=value ...` | Writes the user's names and choices (`references/config.md`) |
| `apply` | Creates what is missing in the vault, the LLM rule pointers and a local git repo with the secret scan (nothing leaves the computer). Never touches existing files |
| `apply <step> ...` | Same for named steps. Jobs, GitHub, skills, cli-hub and tracker steps run only when named |
| `apply <step> --fix` | Also adds missing lines (`.gitignore`, pointers) or writes suggested versions of notes to `05 Inbox/setup proposals/` |
| `apply <step> --replace` | Replaces differing notes; the old copy goes to the dated trash first |
| `apply ... --dry-run` | Shows what would happen, changes nothing |
| `explain on` / `explain off` | Explanations toggle (saved in the config) |
| `trash` | Lists trash folders past their purge date. Never purges |
| `rename_layout.py --vault <v> --map <map.json> [--brain <name>] [--apply]` | Renames notes/folders from a map and rewrites every reference (Markdown links, `%20` links, plain-text paths, scripts). Dry run by default; fails if an old reference is left. `assets/layout/numbering-v1.json` upgrades a vault made with unnumbered names |

## The flow
1. Run `check`. Tell the user in one short table what is already done and what is left.
2. Walk the steps in this order, skipping `OK` ones. For each: `guide <step>`, explain (if on), ask where needed, act, run `check` again to confirm.

| # | Step | Script applies it? |
|---|---|---|
| 1 | `software`: Obsidian, git, Python, GitHub CLI, Google Drive, the user's LLM tools | No: guide the install (`references/software.md`) |
| 2 | `config`: names and choices | `init` |
| 3 | `organization`: explain each organization rule; the user accepts them or types their own scheme, which then drives everything after | `init` + yes |
| 4 | `delegations`: ask once which actions you may do on the user's behalf (checklist or decision card, risk per item); saved per project | `init` + yes, then writes the block |
| 5 | `folders`: vault skeleton, one `00 Start here.md` per folder | yes |
| 6 | `rules`: Shared rules, Autonomy and consent, Operating model, Model map, one rules file per LLM family | yes |
| 7 | `knowledge`: Templates, logs, playbooks (restore, trash, shared skills) | yes |
| 8 | `handoffs`: how LLMs hand work to each other (handoff page, Requests, Change log, Findings). A swappable module | yes |
| 9 | `trash`: dated trash and purge check | yes |
| 10 | `llm-wiring`: each LLM tool loads the vault rules; paste lines for chat apps | yes (asks first) |
| 11 | `git-local`: vault becomes a git repo with a secret scan before every commit | yes |
| 12 | `github`: private GitHub repo + secret scan on GitHub | partly: the user creates the repo |
| 13 | `sync-job`: vault and GitHub kept in step every 5 minutes | yes (asks first) |
| 14 | `backup-job`: hourly Google Drive backup, 30 days of versions | yes (asks first) |
| 15 | `health-check`: problems show up as a note in the Inbox | with step 14 |
| 16 | `shared-skills`: one copy of every skill for every LLM tool, kept current by an hourly job | yes (asks first) |
| 17 | `cli-hub`: optional, macOS only: the CLI Hub app, one window to launch and update every AI CLI (off by default; asks first; the Swift build is never run without a yes) | clone only; prints the build commands |
| 18 | `tracker`: optional all-projects tracker: a `Tracker checklist.json` per project and one page showing every project's progress (off by default) | yes (only if the user opts in) |
| 19 | `learning`: optional Learning on the Go tutor (off by default; asks first) | yes (only if the user opts in) |
| 20 | `projects`: first project folder with State block and Findings | yes |
| 21 | `admin-project`: one "Brain & System Admin" project in the user's main LLM (Second Brain admin + Skills install/sync threads, weekly audit as a scheduled run) | writes the note; the user creates the project |

3. Finish with `check`. Everything should read OK, OFF, or MANUAL with a reason the user accepted. Show the final table, then point to `Human/99 Owner only/01 Personalization lines.md` for the chat apps.

## Repair mode
Same flow. The user's existing files always win: `DIFFERS` is a question, never an automatic change. A job that reports a problem points to its log; read the end of the log and `guide <step>` before proposing a fix.

## Names and numbering
Every note and folder is numbered (`NN Name`, lower = read first; `00 Start here.md` once per folder; 90-99 = background slots: 91 Findings, 92 Status log, 95 Archive, 98 Trash, 99 not edited by LLMs). A vault made with the older unnumbered names is reported as `DIFFERS ... old name` and is never duplicated: run `rename_layout.py` with `assets/layout/numbering-v1.json` (dry run first, then `--apply`), inside git so it can be reverted.

## Files
- `references/steps.md`: every step, why and how, with manual instructions for macOS, Linux and Windows.
- `references/software.md`: what to install, from where, and how to check it.
- `references/config.md`: every setting and its default.
- `references/description.md`: full description of every step, what it creates and never does, and the optional HUD mod.
- `assets/`: templates the script copies (notes, automation scripts, scheduler files).
