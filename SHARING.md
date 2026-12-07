# One copy of every skill, for every LLM

Every skill lives once on the computer. Each LLM tool sees it through a symlink, so there are no duplicate skill files to keep in step.

```
~/Projects/javali-skills/skills/<name>/      our own skills (this repo)
~/.agents/vendor/<owner>__<repo>/            third-party repos, pinned to the audited commit
        │
        ▼
~/.agents/skills/<name>   → the real folder     the hub (Codex reads it directly)
        │
        ├── ~/.claude/skills/<name>          → hub   Claude Code
        ├── ~/.gemini/config/skills/<name>   → hub   Antigravity
        └── ~/.gemini/skills/<name>          → hub   Gemini CLI (only if installed)
```

All of it is driven by [`shared-skills.json`](shared-skills.json) and [`tools/sync_skills.py`](tools/sync_skills.py) (Python 3.9+, standard library only).

## Use

```bash
cd ~/Projects/javali-skills && git pull
python3 tools/sync_skills.py --dry-run   # shows every link it would make
python3 tools/sync_skills.py             # applies; safe to run again any time
python3 tools/sync_skills.py --adopt     # also replaces old duplicate copies (moved to ~/.agents/trash/<date>/)
```

Restart the LLM tool afterwards so it rescans its skills.

- **Add a third-party skill:** audit it with `skill-security-audit`, add a `sources` entry (repo, full commit SHA as `ref`, `path` to the skill or to a folder of skills), add a CATALOG row, run the script.
- **Update one:** audit the new commit, change its `ref`, run the script.
- **Add our own skill:** put it in `skills/<name>/`, run the script.
- **Every new skill (ours or third-party):** run `python3 tools/skill_library.py build`, then fill `for` and `not_for` (max ~15 words each, name the nearest wrong use) and the shelf in `skill-library.json`, run `build` again and commit `SKILLS-INDEX.md` too. CI runs `check` and fails on a stale index, an `unsorted` shelf or a `TODO`.
- **New-skill alerts:** after each sync the script copies the index to the hub as `00-SKILLS-INDEX.md` (the first file any LLM reads there) and prints `new <name>` / `removed <name>` against `~/.agents/.skills-seen.json`. A tool reading the hub on the next sync sees the new skill; no per-tool install.
- **Remove one:** delete its entry or folder, run the script; it removes only the links it made.

Rules the script keeps: it never deletes a real folder (only `--adopt` moves one to the dated trash, with a README naming the purge date); it fails if two sources ship a skill with the same name; it only creates links for tools that are installed.

## What stays tool-specific

- **claude.ai and Claude cloud sessions** cannot read the Mac. They use the skills synced to the Claude account (uploaded zips and plugins such as `zizi-skills`, `design-superpowers`). Those are managed in claude.ai and cannot be symlinked; to have a shared skill there too, upload its zip (Settings, Capabilities, Skills) or install its official plugin.
- **Plugin extras** (hooks, slash commands, agents) only exist when a tool installs the plugin. A shared skill folder gives every tool the skill itself, not the plugin's hooks. Superpowers and Impeccable both work as plain skills.
- **Explicit-only skills** need a per-tool switch (Claude front matter, Codex `agents/openai.yaml`). We do not edit third-party files, so shared third-party skills are auto-invoked everywhere.
- **Gemini app, ChatGPT app, Grok:** no skills; use the vault adapter paste line.

## Start rule (every LLM, every new tool)

The `skills-sync` job (installed by the ai-starting-setup `shared-skills` step) pulls the repo and runs `sync_skills.py` hourly, so every tool stays in sync with zero tokens. An LLM only reads `~/.agents/skills/00-SKILLS-INDEX.md` when choosing a skill, and runs the sync by hand only if the health check says it is stale. When the owner installs a new LLM tool:

1. `git -C <skills-repo> pull` then `python3 <skills-repo>/tools/sync_skills.py`. Your tool now has every shared skill.
2. Read the `local` lines it prints: skills installed only in some tool. For each one, review it (below) and either share it or trash it.
3. Adding a new tool: add its skills folder to `targets` in `shared-skills.json` (or read the hub directly), run the script, record it in the vault `_Adapter template`.

## Share a skill you found or made

During any project, in any tool. Example: Codex finds a good web skill while building a site; once shared, Claude and Antigravity have it on the next sync.

1. **Is it useful?** Used, or clearly needed, in real work; not a duplicate of a shared skill. If not, move it to `~/.agents/trash/<date>/` (never delete) and stop.
2. **Third-party** (has an upstream repo): run `skill-security-audit` on it, then add a `sources` entry pinned to the full commit SHA. Do not copy its files here.
3. **Ours or no upstream:** copy the whole folder to `skills/<name>/`, including files for other tools (`agents/openai.yaml`, Gemini or Antigravity extras, `scripts/`, `references/`). Strip personal data first: **this repo is public**. Anything private (client work, personal paths, the private factory skills) stays out and goes to the owner as a question.
4. Add a CATALOG row, run `python3 tools/sync_skills.py --adopt` (the local copy becomes a link), open a PR.
5. Write a first line in the vault [Skills learnings](#learnings).

## Learnings

What each skill is good for, where it fails, what to avoid and when to use it lives in the **private vault**, `Javali's Brain/04 Knowledge/05 Skills learnings.md`, not in this public repo. Every LLM adds a line after a task where a skill helped or failed. The weekly audit reads it and proposes Keep, Tweak or Retire for each skill.
