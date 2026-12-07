# Ai-Starting-Setup: full description

What this skill does, step by step, what it creates on your computer, what it never does, and the optional HUD mod. For the person deciding whether to use it, and for any LLM that has to explain it.

Skill id and folder: `ai-starting-setup` (formerly `second-brain-setup`). Engine: `scripts/brain_setup.py` (Python 3.9+, no installs). Rename tool: `scripts/rename_layout.py`.

## 1. The idea in one paragraph
You use several AI tools (Claude, ChatGPT/Codex, Gemini/Antigravity, others). Each forgets everything between chats and each has its own settings. This skill gives all of them **one shared brain**: an Obsidian vault with the same rules, the same memory files and the same project notes, kept in three copies (your computer, a private GitHub repo, Google Drive), with zero-token jobs that keep it in sync, back it up and raise an alert when something breaks. It walks you through it one step at a time, explains why each step exists (you can turn the explanations off), and it never overwrites or deletes anything you already have.

## 2. How it runs
- Any LLM tool that can run a terminal command runs `brain_setup.py`. Tools without a terminal follow `references/steps.md` by hand.
- `check` first: every step gets a status. **OK** (done), **MISSING** (not there yet), **DIFFERS** (you have your own version: you decide), **MANUAL** (needs you, for example installing an app), **OFF** (you turned it off), **BLOCKED** (an earlier step is missing).
- `guide <step>` prints the step's instructions: a **Why** part and a **Do** part. `explain off` hides the Why parts; `explain on` brings them back.
- `apply` creates only what is missing. With no step names it touches only the vault, the LLM pointer files and a local git repo. Steps that create a GitHub repo, schedule jobs or clone code run only when named, after you say yes.
- `--dry-run` shows what would happen. `--fix` writes suggested versions next to yours (in `05 Inbox/setup proposals/`). `--replace` swaps a file, moving yours to the dated trash first.
- Every copyable item (command, path, prompt, line to paste) is shown in its own box, so it can be copied with one tap.

**Before you install any skill:** run `skill-reviewer audit` on it (it uses `skill-security-audit`) and read the verdict first. The skills in this repo arrive with the one-command installer from the README, or from the release zip.

## 3. The steps, one by one
| # | Step | What it does | What it creates or changes | Needs you |
|---|---|---|---|---|
| 1 | software | Checks Obsidian, git, Python, GitHub CLI, Google Drive and your LLM tools | Nothing (guides installs) | Installing apps |
| 2 | config | Asks your name, vault folder, brain folder name, which LLMs, GitHub yes/no, Drive backup yes/no, shared skills yes/no | `<vault>/.second-brain/config.json` (no secrets) | Answers |
| 3 | organization | Explains each organization rule (numbering, Start here, background slots 90-99, one trash, what is never numbered, grouping at ~10, rules per tool family, code outside the vault). You accept them or describe your own scheme; your choice drives every later step | `01 LLM Rules/10 Organization rules.md` (your choice + your scheme + the default rules with their reasons) | Accept or type your scheme |
| 4 | delegations | Asks which actions agents may do on your behalf (create or rename repos, vault-wide renames, releases, skills, jobs, spend, send), as a checklist or decision card with a risk line each, once per project | `## Delegations` block in the first project's `00 Start here.md`; `delegations` in the config | Tick the list |
| 5 | folders | Builds the skeleton | Zones at the vault root: brain folder (`01 LLM Rules` … `06 Bridge`), `Human/` (`01 Profile`, `99 Owner only`), `Machine/` (logs, inbox_raw, dashboards), `Projects/`; one `00 Start here.md` per folder | — |
| 6 | rules | The shared rules every LLM reads first | `01 Shared rules`, `02 Autonomy and consent`, `04 Operating model`, `05 Model map`, `06 Adapter template`, and one rules file per tool family you use: `07 Claude rules`, `08 OpenAI rules` (ChatGPT, Codex), `09 Google rules` (Gemini, Antigravity) | Read consent section 2 together |
| 7 | knowledge | Shared memory | `04 Knowledge/`: Decisions log, Lessons, Templates, Model evidence, Skills learnings, `06 Playbooks/` (restore, shared skills, trash) | — |
| 8 | handoffs | How LLMs hand work to each other (a swappable module) | `06 Bridge/`: `01 LLM handoff` (the page any LLM reads to start), `02 Requests`, `03 Change log`, `04 Audit log`, `91 Findings` | — |
| 9 | trash | One dated trash, purge only with your yes | `98 Trash/` at the vault root | Purges |
| 10 | llm-wiring | Each LLM tool loads your rules automatically | A marked block in `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.gemini/GEMINI.md`; paste lines for chat apps in `Human/99 Owner only/01 Personalization lines.md` | Yes before editing tool files; pasting chat-app lines |
| 11 | git-local | Version history + secret scan before every commit | `.git/`, `.githooks/pre-commit`, `.gitignore`, `.gitattributes` (append-only logs merge without conflicts) | — |
| 12 | github | Private copy for cloud LLMs | `origin` remote, gitleaks workflow | Creating the private repo |
| 13 | sync-job | Keeps computer and GitHub in step every 5 minutes | Scheduled job (macOS launchd, Linux cron, Windows Task Scheduler) running `vault-sync.sh`; conflicts keep both versions and raise `05 Inbox/SYNC CONFLICT.md` | Yes |
| 14 | backup-job | Hourly Google Drive backup, 30 days of versions, 3 daily zips | Scheduled job running `vault_backup.py`; `06 Bridge/05 Backup log.md` | Yes |
| 15 | health-check | Problems appear as a note | `05 Inbox/HEALTH ALERT.md` when something fails; moves itself to trash when fixed | — |
| 16 | shared-skills | One copy of every skill for every LLM tool | Clones your skills repo; links skills into each tool; hourly `skills-sync.sh` job keeps them current | Yes |
| 17 | cli-hub | Optional, macOS only: the CLI Hub app, one window to launch, update and see sessions of every AI CLI, so none run from the home folder | Clones its repo to `cli_hub.local_path`; prints the build commands (the build is run only after your yes); never sudo | Yes before the build |
| 18 | tracker | Optional: one page with the progress of every project | Clones the tracker repo; a `Tracker checklist.json` in each project folder that lacks one (never overwritten); `tracker-data.json` at `tracker.output` | Yes before cloning |
| 19 | learning | Optional tutor: short cards for things you do not know yet | `07 Learning/` with `profile.json` | Opt in |
| 20 | projects | Every project gets the same frame | `Projects/NN <name>/00 Start here.md` with a State block, `91 Findings.md`, `92 Status log/` (task board with owner 💬 column + history log), `94 Scope.md` (can do / can't do / hand off to) | — |
| 21 | admin-project | One admin project in your main LLM | `Human/99 Owner only/02 Admin project.md`: project instructions, starter prompts for **Second Brain admin** and **Skills install and sync**, and a **weekly audit** as a scheduled run, per tool (Claude, Codex, Antigravity, ChatGPT/Gemini) | Creating the project |
| 22 | root-guard | Warns when something unexpected sits at the vault root | Nothing (read-only) | Moving strays |

## 4. Organization rules (step 3) in detail
- Default rules: numbers give a reading order (`NN Name`, lower = read first); `00 Start here.md` first in every folder; 01-89 content, next free number, never renumber; 90-99 background slots at the bottom (90 Bridge, 91 Findings, 92 Status log, 95 Archive, 98 Trash, 99 not edited by LLMs); one trash for the vault with a purge date; code, tool file names, dated files and script alerts are never numbered; group at about 10 items; rules files follow the tool family; code lives outside the vault.
- **Your own scheme:** describe it in your words. The LLM writes it back to you, you confirm, and it is saved in the config and in `10 Organization rules.md`, where it wins over the defaults. "No numbers" switches the whole skeleton to classic unnumbered names (`organization.numbering=false`).
- **Changing it later:** run `init` again, then `apply organization --replace`. If existing notes must be renamed, the LLM writes a rename map and runs `rename_layout.py` (dry run first, then `--apply`, inside git so it can be reverted).

## 5. Handoffs (step 8) and why it is a module
LLMs cannot talk to each other directly yet, so they talk through files: the handoff page tells any LLM what to read and how to pick up or leave work; Requests holds asks and handoffs ("To: next LLM"); the Change log records every edit; Findings collects ideas; the weekly audit closes the loop. Everything lives in `06 Bridge/` plus one Shared rules section, so a better method later replaces only that module.

## 6. Renaming safely (`rename_layout.py`)
- Input: a map of old -> new paths (files or folders), relative to the vault.
- Rewrites every reference: Markdown links, `%20` links, wikilinks (`[[Name|alias]]`, `[[Name#heading]]`), plain-text paths and paths inside scripts. Never touches the trash or the map itself.
- Dry run by default; `--apply` moves with `git mv` and fails if an old reference is left; warns about relative links that moved to another folder depth.
- Upgrading a vault made with the older unnumbered names: `assets/layout/numbering-v1.json`. Until then `check` reports those files as "old name" and never creates duplicates.

## 7. What it never does
- Never overwrites or deletes your files (replaced files go to the dated trash; purges need you).
- Never asks for or handles passwords, tokens or keys; sign-ins happen in each tool's own window.
- Never creates a GitHub repo, schedules a job, edits an LLM tool's settings file or clones code without your yes.
- Never stores personal data in this public skill; your data lives only in your vault's config.

## 8. Optional HUD mod (Claude Code)
A HUD is a small always-visible panel or status line inside Claude Code. It is optional and not required for the skill.

**Built so far:** nothing; the explanations toggle works by command (`explain on|off`).

**Proposed HUD options** (recommended first four marked ★):
| Option | What it shows or does | Why |
|---|---|---|
| ★ Explanations on/off | One switch for the Why parts of every step | The first thing beginners and experts disagree on |
| ★ System health light | Green/amber/red from the last health check, sync time and backup result; tap opens the alert note | You see a broken sync before you lose work |
| ★ Setup progress | "15/21 steps OK"; tap runs `check` and shows the next step | Makes the setup resumable at a glance |
| ★ Handoffs waiting | Count of open Requests addressed to this project or "next LLM" | Work left by another LLM is not forgotten |
| Model and cost | Current model, effort and this session's cost | Supports the "smallest model that does the job" rule |
| Trash due | Number of trash folders past their purge date | Purges happen on time, with your yes |
| Organization scheme | "Default" or "Custom" with a link to `10 Organization rules.md` | Reminds every session which rules apply |
| Learning mode | Hook for a separate "Learning on the Go" mod (explains what is happening as it happens) | Planned elsewhere; the HUD only links to it |

Recommendation: start with the four ★ options in one compact status line; add the others only if you miss them after two weeks.

## 9. Files in this skill
- `SKILL.md`: how an LLM runs it. `README.md`: short intro. `references/steps.md`: every step, Why and Do. `references/config.md`: every setting. `references/software.md`: installs. `references/description.md`: this file.
- `assets/vault/`: note templates. `assets/automations/`: sync, backup, health-check scripts and scheduler files. `assets/layout/`: rename maps between name versions. `assets/wiring/`: the pointer block for LLM tool files.
- `scripts/brain_setup.py`, `scripts/rename_layout.py`, `scripts/tests/`.
