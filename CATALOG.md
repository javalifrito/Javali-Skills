# Skills catalog

**Looking for a skill? Read [SKILLS-INDEX.md](SKILLS-INDEX.md) first** (shelves, what each skill is for and not for). This file holds the audit and source details.

The one list of skills for every LLM (Claude, Codex, Antigravity/Gemini, Hermes, others). **Check it before any task. Install only what the task needs, at the narrowest scope.** Procedure: vault `Javali's Brain/01 LLM Rules/04 Operating model.md`.

- Format: every skill is an [Agent Skills](https://agentskills.io) folder (`SKILL.md` + optional `scripts/`, `references/`, `assets/`), so the same folder works in every tool that supports the standard.
- Layout: `skills/<name>/` for single skills, `packs/<subject>/` for single-subject packs.
- Third-party skills: pass `skill-guard` (today: `skill-security-audit`) before install. Record the verdict here.
- This repo is **public**: no personal data, project details or secrets in any row.

Tools: CL = Claude (Code + claude.ai), CX = Codex/ChatGPT, AG = Antigravity / Gemini CLI, HM = Hermes. Scope: `global`, `explicit` (invoke by name only), `project`.

| Skill | Use when (one line) | Tools | Scope | Source + pin | Audit | Status |
|---|---|---|---|---|---|---|
| skill-security-audit (becoming `skill-guard`) | Before installing or enabling any skill, plugin, MCP server or hook | CL CX AG | global | this repo `skills/skill-security-audit/` | own | v1.1 |
| skill-reviewer | Before installing a third-party skill (audit), when inventorying a tool's skills, sharing a skill to this repo, or reviewing our own skill before merge | CL CX AG | global | this repo `skills/skill-reviewer/` | own | v1.0 |
| ai-starting-setup | Set up, check or repair a multi-LLM Obsidian second brain (rules, GitHub sync, Drive backup, alerts, shared skills), step by step | CL CX AG + any AGENTS.md tool | explicit | this repo `skills/ai-starting-setup/` | own | v1.0 |
| learning-on-the-go | Optional tutor: when the owner's learning mode is on, explain new concepts in short cards, skip what they know, quick quiz (zero-token script) | CL CX AG + any AGENTS.md tool | explicit | this repo `skills/learning-on-the-go/` | own | v0.1 (MVP) |
| mac-control | Sleep, dim (0-100 %), screen off, Wi-Fi off, Bluetooth, keep awake or status of the owner's Mac: one `mac` command, never the GUI | CL CX AG | global | this repo `skills/mac-control/` | own | v1.0 |
| new-proj | Start a new project with every day-one item: one `brain.py new-project` call + one owner card, never copies rules | CL CX AG | global | this repo `skills/new-proj/` | own | v1.0 |
| obsidian-markdown, obsidian-bases, json-canvas | Writing or editing Obsidian vault notes, bases or canvases | CL CX AG | global (shared) | [obsidianmd/obsidian-skills](https://github.com/obsidianmd/obsidian-skills) `9c9560a` (v1.2.3) | APPROVE 2026-12-01: MIT, official obsidianmd org; pure Markdown/references, scanner hits were false positives | shared via `shared-skills.json` |
| superpowers (14 skills: brainstorming, writing-plans, executing-plans, test-driven-development, systematic-debugging, verification-before-completion, code review, worktrees, subagents, writing-skills…) | Software work: plan, test-first, debug, review, finish a branch | CL CX AG | global (shared) | [obra/superpowers](https://github.com/obra/superpowers) `22f0b46` | APPROVE WITH CONDITIONS 2026-12-01: MIT, well-known author; scanner hits were false positives (local brainstorming server parses its own cookie); no hooks when used as plain skills | shared via `shared-skills.json` |
| impeccable | Design, critique, audit or polish any frontend UI or design system | CL CX AG | global (shared) | [pbakaus/impeccable](https://github.com/pbakaus/impeccable) `5b00d74` (engine 0.1.33) | APPROVE WITH CONDITIONS 2026-12-01: Apache-2.0; its launcher downloads a native engine from the repo's GitHub releases, verified against pinned SHA-256 sums; live mode runs a localhost-only server | shared via `shared-skills.json` |
| task-observer | During multi-step work: logs corrections and repeated workflows, stages skill updates for your approval | CL CX AG | global (shared) | [rebelytics/one-skill-to-rule-them-all](https://github.com/rebelytics/one-skill-to-rule-them-all) `48a5ee9` (v3.13.0) | APPROVE WITH CONDITIONS 2026-12-01: CC-BY-4.0; offline by design; edits skills/CLAUDE.md only as staged changes you approve; heavy (~9k tokens when it loads, triggers on most multi-step tasks); Windows PowerShell probe in references is a diagnostic sample, not run | shared via `shared-skills.json` |
| task-router | Split work into pieces and route model + effort per piece | CL (CX variant paused) | explicit | private; not in this repo yet (factory roadmap S4) | own | frozen until roadmap S8 |
| design-craft | UI design craft for Codex projects | CX | explicit | private factory copy | own | v1.0.0 on CX |
| transitions-dev | Apply CSS transitions on request | CX | explicit, Codex user scope | [skills/transitions-dev at 88b2ba2a549207baf47af45eae9b50882504111e](https://github.com/Jakubantalik/transitions.dev/tree/88b2ba2a549207baf47af45eae9b50882504111e/skills/transitions-dev) | APPROVE WITH CONDITIONS for the patched revision only. In `32-banner-stacking.md`, `addBanner(content)` appends strings as text with `el.append(content)` and accepts trusted DOM nodes. Verified sole upstream change. Unified patch SHA-256 `9182f2c816dba5aff6412169c46ec1021483649f9074020aac5279b23f106293`. | Installed with `allow_implicit_invocation: false` |
| vercel-composition-patterns | React component composition | CL CX AG | global | [upstream](https://github.com/vercel-labs/agent-skills/tree/063bee94c3f4df8453406c830b0a7df0f2860278/skills/composition-patterns) | APPROVE: static guidance and examples | shared |
| vercel-react-view-transitions | React view transitions | CL CX AG | global | [upstream](https://github.com/vercel-labs/agent-skills/tree/063bee94c3f4df8453406c830b0a7df0f2860278/skills/react-view-transitions) | APPROVE: static guidance and examples | shared |

## Install

**One command, or one zip: see [README.md](README.md#install).** `install.sh` / `install.ps1` install every skill; per-skill zips and `javali-skills-full.zip` are on the latest release. Mac manual sync: [SHARING.md](SHARING.md). The table below is the manual way, for one skill or one tool.

| Tool | User / global | Project |
|---|---|---|
| Claude Code | copy `skills/<name>/` to `~/.claude/skills/<name>/` (plugin shop install once ready) | `<repo>/.claude/skills/<name>/` |
| claude.ai | upload `<name>.zip` from the latest release: Settings, Capabilities, Skills | n/a |
| Codex | `~/.agents/skills/<name>/` | `<repo>/.agents/skills/<name>/` |
| Antigravity | `~/.gemini/config/skills/<name>/` | `<repo>/.agents/skills/<name>/` (shared with Codex) |
| Gemini app, Grok | no skills: use the paste line in the vault adapter | n/a |

Explicit-only: Claude `disable-model-invocation: true` in the front matter; Codex `policy.allow_implicit_invocation: false` in `agents/openai.yaml`.

## Close-out outcomes
At the end of a project each skill it made or installed gets one outcome, recorded in its row: **Drop**, **Memory** (lesson kept in the vault, skill dropped), **Pack** (moved to `packs/<subject>/`), or **Tweak** (folded into an installed skill).
