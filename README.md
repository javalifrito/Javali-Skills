# javali-skills

**Looking for a skill? Read [SKILLS-INDEX.md](SKILLS-INDEX.md) first.**

Skills by [@javalifrito](https://github.com/javalifrito) for every LLM (Claude, Codex, Antigravity/Gemini, Hermes). Agent Skills format, one folder per skill in `skills/`, single-subject packs in `packs/`. **Start with [CATALOG.md](CATALOG.md).**

## Install

One command gets you everything: the Ai-Starting-Setup skill plus the shared skills, linked into every LLM tool you have (Claude Code, Codex, Antigravity, Gemini CLI).

**macOS / Linux** (needs `python3`; `git` recommended):

```bash
curl -fsSL https://raw.githubusercontent.com/javalifrito/javali-skills/main/install.sh | bash
```

Prefer to read it first? Download, read, then run:

```bash
curl -fsSLO https://raw.githubusercontent.com/javalifrito/javali-skills/main/install.sh
less install.sh
bash install.sh
```

**Windows** (PowerShell, needs Python from python.org):

```powershell
irm https://raw.githubusercontent.com/javalifrito/javali-skills/main/install.ps1 | iex
```

**Claude on the web / phone (claude.ai):** download `<skill-name>.zip` from the [latest release](../../releases/latest) (for example `ai-starting-setup.zip`) and upload it at Settings, Capabilities, Skills. Each zip has the skill folder as its top level, as claude.ai expects. Check downloads against `SHA256SUMS.txt` in the same release.

**Offline:** download `javali-skills-full.zip` from the latest release, unzip it, then run `python3 tools/sync_skills.py --dry-run` and `python3 tools/sync_skills.py` from the unzipped folder.

**What the installer does:** clones the repo to `~/Projects/javali-skills` (or pulls updates with `--ff-only`; without git it downloads the full zip), shows a dry run of every link it would make, and asks `Apply? [y/N]`. With no terminal it stops after the dry run and prints the command. Options: `--yes`, `--dir DIR`, `--ref TAG_OR_COMMIT` (or the `JAVALI_SKILLS_DIR` variable). Pass them through the pipe with `... | bash -s -- --yes`. On Windows, download `install.ps1` first and use `-Yes`, `-Dir`, `-Ref`.

**What it never does:** use sudo or admin rights, delete or overwrite your files, send data anywhere. It clones into the folder you choose (default `~/Projects/javali-skills`) and creates links, never overwriting a real folder, in the skills folder of each tool you have installed. Nothing else changes.

**Next step:** open your LLM tool in your vault folder and say "run the ai-starting-setup skill". Or run `python3 ~/Projects/javali-skills/skills/ai-starting-setup/scripts/brain_setup.py check`.

Maintainers: `python3 tools/build_release.py --out dist` builds the zips; pushing a `v*` tag, or publishing a release with a new `v*` tag in the GitHub app, attaches them to that release.

Vault backend tools (zero tokens, stdlib, `--dry-run`, one-line JSON): `tools/ingest.py --vault <vault>` pulls YouTube/news feeds and email digests into `Machine/01 inbox_raw/` (idempotent, logged, 30-day retention to trash); `tools/registry_notes.py --vault <vault>` turns the Resources registry rows into `resource` notes for Obsidian Bases; `tools/ai_log.py` is a hook (Claude Code PostToolUse/Stop, other CLIs alike) that appends one line per AI change to `07 Machine/04 logs/ai-activity/`. `tools/status_board.py check|counts|export|seed --vault <vault>` keeps each project's `92 Status log/01 Board.md` honest: checks IDs, statuses and links (with `--base <ref>`, that changed rows have a log entry), writes the board counters and the start note's `next_step`, exports a board as a tracker checklist, seeds a first board from one. Plan: vault `Projects/04 Second Brain/09 Obsidian as backend plan.md`.

Script health audit: `tools/script_audit.py --vault <vault> --root javali-skills=. --root skill-guard=<dir> --out <report.md>` scans script headers, the vault's Script register, launchd plists and (on the Mac) local skill folders, and writes a short report: unregistered or undocumented scripts, copies across folders, sync-conflict copies, stuck or missing register rows, jobs that start as bare `bash`, skills that live only on one computer. Zero tokens; only its Review queue goes to an LLM (monthly, Sonnet), which suggests keep, trash, combine, register or document.

Signals engine: `tools/signals/signals_engine.py --config cfg.json collect|judge|digest|run|stats` (one stdlib file, vendorable) collects RSS/Atom, YouTube, Google News, pages, X bridges, `.eml` drops and JSONL into SQLite, pre-scores in code and optionally runs a batched AI lens (`lenses/`). See `tools/signals/README.md`.

## Skills

| Skill | What it does |
|---|---|
| [ai-starting-setup](skills/ai-starting-setup/) | Sets up, checks or repairs a second brain every LLM shares: Obsidian vault, shared rules, private GitHub copy, Google Drive backup, health alerts, shared skills. Newbie-friendly, step by step, never overwrites. |
| [learning-on-the-go](skills/learning-on-the-go/) | Optional tutor: when learning mode is on, explains new concepts in short cards, skips what you already know, and runs a quick zero-token quiz. Off by default. |
| [mac-control](skills/mac-control/) | Controls the owner's Mac (sleep, brightness %, screen off, Wi-Fi, Bluetooth, keep awake, status) with one zero-token `mac` command instead of computer use. Needs the vault's mac-orders install. |
| [new-proj](skills/new-proj/) | Starts a new Second Brain project right: runs the vault's `brain.py new-project` (goal verbatim, scope, register, doctor check), collects the owner's OKs on one card. Needs a javali-vault clone. |
| [skill-reviewer](skills/skill-reviewer/) | One reviewer for every LLM: audit a third-party skill before install, inventory what each tool has and move duplicates to a dated trash, share a skill to this repo, review your own skill before merging. |
| [skill-security-audit](skills/skill-security-audit/) | Audits any shared skill, plugin, MCP server or hook before you install it. Returns APPROVE / APPROVE WITH CONDITIONS / REJECT. |

Manual install of one skill (Claude Code): copy its folder to `~/.claude/skills/<skill-name>/`. For all tools at once see [SHARING.md](SHARING.md).
