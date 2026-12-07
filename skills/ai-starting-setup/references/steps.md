# Steps

One section per step, in order. `brain_setup.py guide <step>` prints a section; with explanations off it leaves out the **Why** parts. Every command, path or text to copy is in its own box.

Words used here: **vault** = the Obsidian folder that holds the second brain. **Terminal** = the app where you type commands (macOS: Terminal; Windows: PowerShell; Linux: your terminal). **Repo** = a folder tracked by git, usually with a copy on GitHub.

## software
### Why
A second brain without Obsidian is just loose files, and the sync and backup jobs need git and Python. Each LLM tool you use must be installed before the setup can point it at your rules.
### Do
1. Run the check and read the `software` lines:
```
{{setup}} check
```
2. For each tool marked "not found", open `references/software.md` in this skill and follow its section. Install only what the user wants; required ones are Obsidian, git and Python.
3. Run the check again. Repeat until `software` is OK (or MANUAL only for tools the user chose to skip).

## config
### Why
Your names and choices live in one small file inside the vault (`.second-brain/config.json`, no secrets). Every other step reads it, so nothing is hard-coded and a friend can make different choices.
### Do
Ask the user, one question at a time (the default is in brackets):
1. Your name, as the rules should call you [Owner]
2. Where the vault folder is or should be [`~/Documents/Obsidian Vault`]
3. Name of the brain folder inside the vault [`<Name>'s Brain`]
4. Which LLM tools you use: claude-code, claude-ai, codex, chatgpt, antigravity, gemini-cli, gemini-app
5. Keep a private copy on GitHub? [yes] If yes, your GitHub user name and a repo name [`my-vault`]
6. Hourly backup to Google Drive? [yes]
7. One shared copy of skills for every LLM tool? [yes] If yes, which skills repo (your own, or a public one you trust)

Then write the answers (example; replace the values):
```
{{setup}} init --set owner_name="Alex" --set brain_folder="Alex's Brain" --set llms=claude-code,codex,antigravity --set github.user=alex --set github.repo=my-vault
```
All keys: `references/config.md`. Run `init` again any time to change one.

## organization
### Why
A vault stays easy to use only if everything is named and placed the same way, by you and by every LLM. This step explains the default organization rules one by one, so you can accept them or write your own scheme. Your choice is saved and every later step, and every LLM, follows it.
### Do
1. Show the user the default rules, one short paragraph each, with the "Why" of each (they are in this skill: `assets/vault/__BRAIN__/01 LLM Rules/10 Organization rules.md`, section "Default rules"):
   1. Numbers give a reading order (`NN Name`, lower = read first)
   2. `00 Start here.md` first in every folder
   3. 01-89 = content, next free number, never renumber
   4. 90-99 = background slots at the bottom (90 Bridge, 91 Findings, 92 Status log, 95 Archive, 98 Trash, 99 not edited by LLMs)
   5. One trash for the whole vault, dated, with a purge date
   6. What is never numbered (code, tool file names, dated files, script alerts)
   7. Group at about 10 items
   8. Rules files follow the tool family (Claude, OpenAI, Google)
   9. Code lives outside the vault
2. Ask: "Keep these rules, or describe how you would like it organized?" Wait for the answer.
3. If they accept:
```
{{setup}} init --set organization.choice=default
```
4. If they describe their own scheme, write it back to them in a few clear lines, confirm, then save it (replace the text; keep it on one line):
```
{{setup}} init --set organization.choice=custom --set organization.custom="<their scheme in one paragraph>"
```
   If their scheme says "no numbers", also run:
```
{{setup}} init --set organization.numbering=false
```
5. Write the rules note:
```
{{setup}} apply organization
```
Later changes: run `init` again and `apply organization --replace` (the old note goes to trash). If the new scheme renames existing notes, write a rename map and use `scripts/rename_layout.py` (dry run first).

## delegations
### Why
Agents work faster when they know in advance what they may do for you, and safer when anything you did not tick stays "ask first". This step asks once, at the start of a project, which actions your main LLM and its agents may do on your behalf, and saves the answer in the project so every LLM follows it.
### Do
1. Tailor the menu: keep the items this project will likely need, add what you foresee, drop what it will never need. Items marked always on come from consent section 1: they are pre-ticked and not part of the choice. Menu with the current recommendation pre-ticked:
{{delegation_menu}}
2. Show it as one checklist. If your platform has a multi-select or decision card, use that. Otherwise show `[ ]` boxes the user edits, or numbered options to reply with. Pre-tick your recommendation, keep one line of risk per item, and ask once. For spending and sending, also ask the cap or the recipients.
3. Save the answer (ids from the menu; any extra wishes as free text; `none` means nothing extra; only `delegations.default` records today's date as the answer date, `delegations.other` alone does not):
```
{{setup}} init --set delegations.default=create-repos,rename-repos --set delegations.other="<free text>"
```
4. Write the block into the first project's `00 Start here.md` (only if the file has none; an existing file is never overwritten, `--fix` writes a proposal to the Inbox, `--replace` updates the block after copying the old file to trash):
```
{{setup}} apply delegations
```
New projects made by the `projects` step carry the same block. Later changes come only from the user; run `init` again.

## folders
### Why
One fixed layout means every LLM finds things in the same place. Names follow the organization rules you chose in the previous step, and each folder has a `00 Start here.md` that says what belongs there, so an LLM never guesses.
### Do
1. Preview, then create (existing files are never touched):
```
{{setup}} apply folders --dry-run
```
```
{{setup}} apply folders
```
2. Open the vault in Obsidian: Obsidian → "Open folder as vault" → choose this folder:
```
{{vault}}
```

## rules
### Why
Every LLM reads the same rules first, so they all work the same way: Shared rules (how to work), Autonomy and consent (what they may do without asking you), Operating model (organizer, builder, reviewer, smallest model per task) and Model map. Each tool family also gets a short rules file for its own quirks.
### Do
```
{{setup}} apply rules
```
If the check says DIFFERS, the user already has these files with other sections. Ask: keep yours, add a suggested version to the Inbox to merge by hand (`--fix`), or replace (old file goes to trash, `--replace`). Then read `02 Autonomy and consent.md` together with the user and edit section 2 (what always needs their OK) to their taste.

## knowledge
### Why
Shared memory between LLMs: a Decisions log, Lessons, Skills learnings, templates, and playbooks for restoring a backup, using the trash and syncing skills.
### Do
```
{{setup}} apply knowledge
```

## handoffs
### Why
Several LLMs work on the same vault, often one after another. The Bridge folder is how they hand work over without you repeating yourself: a handoff page every LLM reads, Requests (asks and handoffs between LLMs), a Change log of every edit, Findings for ideas and an Audit log. This is a module: how LLMs talk to each other is still improving, so a better method later replaces only this folder and one Shared rules section.
### Do
```
{{setup}} apply handoffs
```
Show the user `{{bridge}}/01 LLM handoff.md` and the prompt at its top: it is what they say to any LLM to start it on the vault.

## trash
### Why
Nothing is ever deleted by hand. Removed files go to a dated folder with a purge date, so any mistake can be undone for 2-4 weeks. Purging always needs the owner's OK.
### Do
```
{{setup}} apply trash
```
To see what is past its purge date (this never deletes):
```
{{setup}} trash
```

## root-guard
### Why
The vault root holds only the zones (brain, Human, Machine, Projects), `00 Start here.md` and the trash. A stray folder at the root means an LLM or a sync put something where nobody looks for it.
### Do
`check` lists the root and warns with the names that do not belong (hidden entries are ignored). It never moves anything: move each into a zone yourself, or into the trash.
If `check` also reports files in the old layout (Profile, Owner only or Machine inside the brain folder), move them once, dry run first (add `--apply` to do it):
```
python3 "{{skill}}/scripts/rename_layout.py" --vault "{{vault}}" --brain "{{brain}}" --human "{{human}}" --machine "{{machine}}" --map "{{skill}}/assets/layout/zones-v1.json"
```

## llm-wiring
### Why
Each LLM tool reads one settings file at the start of every session. A short pointer in that file sends it to the vault rules, so you never paste rules into each tool again: change a rule once in the vault, every tool follows it.
### Do
1. Ask the user before changing their tools' settings files. Then:
```
{{setup}} apply llm-wiring
```
It creates the file if missing (`~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.gemini/GEMINI.md`). If the file exists without a pointer, add it with:
```
{{setup}} apply llm-wiring --fix
```
2. Chat apps (claude.ai, ChatGPT, Gemini app) can't be set up by a script. Open this note in Obsidian and paste each line into that app's settings, as the note says:
```
{{human}}/99 Owner only/01 Personalization lines.md
```
3. Restart each LLM tool so it reads the new file.

## git-local
### Why
Git keeps every version of every note and lets cloud LLMs work on a copy while your computer is off. A secret scan runs before every save to git and blocks the commit if a note looks like it holds a password or key.
### Do
```
{{setup}} apply git-local
```
If `.gitignore` or `.gitattributes` DIFFERS, show the missing lines and, on yes:
```
{{setup}} apply git-local --fix
```

## github
### Why
A private GitHub repo is the second copy of the brain and the way cloud LLMs (Claude, Codex, ChatGPT) reach it. It must be **private**: the vault holds your notes. A second secret scan (gitleaks) runs on GitHub as a backstop.
### Do
1. Sign in to GitHub in the terminal (a browser window opens; never paste a token into a chat):
```
gh auth login
```
2. Create the private repo (needs the user's yes; replace the name if they chose another):
```
gh repo create {{github_repo}} --private
```
No GitHub CLI? On github.com: "+" (top right) → New repository → name it → choose **Private** → Create.
3. Connect the vault and add the GitHub scan file:
```
{{setup}} apply github
```
4. First upload (in the terminal):
```
cd "{{vault}}"
```
```
git add -A
```
```
git commit -m "First commit of my second brain"
```
```
git push -u origin main
```
If the commit is blocked by the secret scan, it names the file and line: move that secret out of the vault (into a password manager), then commit again.

## sync-job
### Why
A small script keeps the vault and GitHub in step every 5 minutes, with no LLM and no tokens. If the same note changed in both places, it keeps both versions and writes `SYNC CONFLICT.md` in the Inbox for you to merge.
### Do
1. Ask the user, then install:
```
{{setup}} apply sync-job
```
2. Per system:
- **macOS:** it installs a launchd job. If the vault is inside Documents, Desktop, Downloads or iCloud, macOS blocks background jobs from reading it, so the setup also makes a tiny app (`~/Applications/VaultSync.app`). Give it access (see `mac-permissions` below).
- **Linux:** it adds a line to your crontab (`crontab -l` shows it).
- **Windows:** the setup prints a `schtasks` command. Open PowerShell and run it as printed. It needs Git for Windows (it brings Git Bash).
3. Wait 5 minutes, then check it pushed:
```
{{setup}} check
```
Log file, if something looks wrong:
```
{{log_dir}}/vault-sync.log
```

## mac-permissions
### Why
macOS protects Documents, Desktop and Downloads. A background job can only read the vault there if you allow it once, in System Settings.
### Do
1. Open System Settings → Privacy & Security → Full Disk Access.
2. Click "+", press Cmd+Shift+G and paste:
```
~/Applications
```
3. Choose `VaultSync.app` and turn it on. Do the same for `VaultBackup.app` after the backup step.

## backup-job
### Why
The third copy: every hour, changed files are copied to Google Drive, with 30 days of old versions and 3 daily full zips. It is plain Python, zero tokens. It also pulls back files you edited directly in Drive (for example from your phone). Restore guide: `{{brain}}/04 Knowledge/06 Playbooks/01 Restore from backup.md`.
### Do
1. Install Google Drive for desktop and sign in (`references/software.md#google-drive`). The backup goes to this folder in your Drive:
```
{{backup_folder}}
```
2. Ask the user, then install:
```
{{setup}} apply backup-job
```
On macOS give `VaultBackup.app` Full Disk Access (`mac-permissions` above). On Windows run the printed `schtasks` command. On Linux there is no Google Drive app: set `backup.drive_root` to a synced folder (for example one kept by rclone), or turn the backup off.
3. Test it once by hand (prints what it would copy, changes nothing):
```
python3 "{{bin_dir}}/vault_backup.py" --dry-run
```
4. After the next hourly run, check `{{bridge}}/05 Backup log.md` in Obsidian: the newest entry should say OK.

## health-check
### Why
Jobs that fail silently are worse than no jobs. After every backup, a zero-token check looks at the sync and backup logs and, on a problem, writes `HEALTH ALERT.md` in your Inbox with the fix. When things are fine again it moves the alert to the trash by itself.
### Do
Installed with the backup job. Run it once by hand:
```
python3 "{{bin_dir}}/health_check.py" --backup-rc 0
```
It prints `OK` or the problems.

## shared-skills
### Why
Skills are reusable instructions for LLMs. Instead of installing each skill separately in every tool, one copy lives in `~/.agents/skills` and every tool (Claude Code, Codex, Antigravity, Gemini CLI) sees it through a link. A skill added once works everywhere.
### Do
1. You need a skills repo that has `tools/sync_skills.py` and `shared-skills.json` (your own fork of a public one is best). Save its address:
```
{{setup}} init --set skills.repo_url=https://github.com/<user>/<skills-repo> --set skills.local_path=~/Projects/<skills-repo>
```
2. Ask the user, then clone it and link every skill:
```
{{setup}} apply shared-skills
```
3. The same command installs the `skills-sync` job (zero tokens, hourly; `jobs.skills_sync_minutes`): `git pull --ff-only`, then `sync_skills.py` (never `--adopt`, never deletes). It logs to `{{log_dir}}/skills-sync.log` and writes `skills-sync-last.txt` on success. Same schedulers as `sync-job` (launchd, cron, or the printed `schtasks` command). Restart each LLM tool once. After that every tool stays in sync by itself: an LLM only reads `~/.agents/skills/00-SKILLS-INDEX.md` when choosing a skill. The health check warns if the last success is older than 3 times the interval and lists new skills. Only if it says the sync is stale, run by hand (also in `{{brain}}/04 Knowledge/06 Playbooks/02 Shared skills.md`):
```
git -C {{skills_path}} pull
```
```
python3 {{skills_path}}/tools/sync_skills.py
```
How the skills arrive: with the one-command installer from the repo README (it clones the repo and links every skill), or from the release zip (the full zip, offline). Both include `skill-reviewer` and `skill-security-audit`. Every new third-party skill goes through `skill-reviewer audit` (which runs `skill-security-audit`) first, and nothing is installed until the owner has seen the verdict.

## cli-hub
### Why
Every AI CLI (Claude, Codex, Gemini, Antigravity, Copilot) is started in a terminal, updated by its own command, and easy to launch in the wrong folder (the home folder, where it can see everything). CLI Hub is an optional Mac app: one window to start each CLI in a project folder you pick, update it, and see which sessions are open. macOS only; on Linux and Windows this step stays OFF.
### What it changes
Clones the CLI Hub repo into `{{cli_hub_path}}` and, after your yes, builds `CLI Hub.app` there and copies it to `~/Applications`. It never uses sudo and never touches your vault.
### Do
1. macOS only. First, check the Xcode Command Line Tools (the build needs them). If this prints a path, they are installed; if not, run `xcode-select --install` and wait:
```
xcode-select -p
```
2. Turn the step on and save the repo address (ask the user for it; there is no default):
```
{{setup}} init --set cli_hub.enabled=true --set cli_hub.repo_url=<repo address> --set cli_hub.local_path={{cli_hub_path}}
```
3. Audit first: the repo is third-party code that you will build and run. Run `skill-reviewer audit` on the exact commit (pin the full SHA) and show the owner the verdict. Only after a yes, clone it (the script prints the build commands and does not run them):
```
{{setup}} apply cli-hub
```
4. The build takes a few minutes. Tell the user, ask for a yes, then run the printed commands in order: `swift build`, then `scripts/build-app.sh`, then copy `build/CLI Hub.app` to `~/Applications/`.
5. Open it from `~/Applications` (first time: right-click, Open, because the app is not notarized). Run `check` again: it reads OK when the app exists.

## tracker
### Why
With several projects and several LLMs it is hard to see what is done, what is running and what waits for you. Each project keeps one small file, `Tracker checklist.json` (milestones, tasks, state, which LLM is working on what). Any LLM can update it. The tracker reads all of them and shows one page: progress of every project, current tasks, what needs you.
### What it changes
Clones the tracker repo into `{{tracker_path}}` (Python standard library only, no installs). Writes a starter `Tracker checklist.json` into each project folder that lacks one (never overwrites). Writes the combined data file to `{{tracker_output}}`. The format is in the skill: `assets/tracker/CHECKLIST-FORMAT.md` and `checklist.schema.json`; copy them into your tracker project note so every LLM knows how to update a step.
### Do
1. Ask the user for the tracker repo address (no default), then turn the step on:
```
{{setup}} init --set tracker.enabled=true --set tracker.repo_url=<repo address> --set tracker.local_path={{tracker_path}}
```
2. Audit first: the tracker repo is code that `apply tracker` will run on your computer (its validator and index builder, with `python3 -I`). Before the first apply, audit the cloned code with `skill-reviewer audit` (mode `audit`, which runs `skill-security-audit`) on the exact commit, show the owner the verdict and ask. `check` never runs that code; it only tests that the files exist and parse as JSON. Then preview, ask and run:
```
{{setup}} apply tracker --dry-run
```
```
{{setup}} apply tracker
```
3. Show the page. Copy the viewer next to the data file, then serve that folder on this computer only (macOS, Linux):
```
cp {{tracker_path}}/viewer/index.html "$(dirname {{tracker_output}})/"
```
```
cd "$(dirname {{tracker_output}})" && python3 -m http.server --bind 127.0.0.1 8000
```
Windows (cmd or PowerShell, Python installed):
```
copy "{{tracker_path}}\viewer\index.html" "{{tracker_output_dir}}"
```
```
cd /d "{{tracker_output_dir}}" && py -m http.server --bind 127.0.0.1 8000
```
Open `http://127.0.0.1:8000`. Re-run `{{setup}} apply tracker` to refresh the data (or schedule it).
4. Tell every LLM the rule: update the step's state in `Tracker checklist.json` when you start, block or finish work (format: `assets/tracker/CHECKLIST-FORMAT.md`).
Folders starting with `98`, `95` or `.` are skipped. The tracker scans the vault folder named `Projects`.

## learning
### Why
Agents do a lot of things you may never have seen: branches, cron jobs, keys. Learning on the Go is an optional tutor. While an agent works for you it shows a short lesson card only for things you do not know yet, remembers what you learned in a small profile, and can quiz you from a fixed question bank that costs no model tokens. It is off by default because it adds a little text to every task.
### What it changes
Creates `{{brain}}/07 Learning/` with `00 Start here.md` and `profile.json` (mode `explain`). Nothing else: no jobs, no connections, and existing files are never overwritten. `profile.json` is private to you and written only by the script `learn.py`. With numbering off the folder is named `Learning`.
### Do
1. Ask the user if they want an AI tutor beside their work. If yes, turn the step on:
```
{{setup}} init --set learning.enabled=true
```
2. Create the folder and profile:
```
{{setup}} apply learning
```
3. The tutor needs the `learning-on-the-go` skill from the shared skills (step `shared-skills`). Switch the mode any time:
```
python3 ~/.agents/skills/learning-on-the-go/scripts/learn.py mode off
```
Modes: `off`, `explain` (cards for new things), `teach` (cards plus quick checks).

## learning
### Why
Agents do a lot of things you may never have seen: branches, cron jobs, keys. Learning on the Go is an optional tutor. While an agent works for you it shows a short lesson card only for things you do not know yet, remembers what you learned in a small profile, and can quiz you from a fixed question bank that costs no model tokens. It is off by default because it adds a little text to every task.
### What it changes
Creates `{{brain}}/07 Learning/` with `00 Start here.md` and `profile.json` (mode `explain`). Nothing else: no jobs, no connections, and existing files are never overwritten. `profile.json` is private to you and written only by the script `learn.py`. With numbering off the folder is named `Learning`.
### Do
1. Ask the user if they want an AI tutor beside their work. If yes, turn the step on:
```
{{setup}} init --set learning.enabled=true
```
2. Create the folder and profile:
```
{{setup}} apply learning
```
3. The tutor needs the `learning-on-the-go` skill from the shared skills (step `shared-skills`). Switch the mode any time:
```
python3 ~/.agents/skills/learning-on-the-go/scripts/learn.py mode off
```
Modes: `off`, `explain` (cards for new things), `teach` (cards plus quick checks).

## projects
### Why
Every project gets the same small frame: a State block at the top of its `00 Start here.md` (status, next step, open questions) so any LLM can pick it up cold, a `91 Findings.md` for improvement ideas, and a `92 Status log/`: `01 Board.md` (one row per task: ID, task, status emoji, the owner's 💬 comment column, "Result → next" for tasks it triggered, Learn link; ❌ rejected and 🔀 refocused need a Findings line) and `02 Log.md` (one entry per status change). `status_board.py` (repo `tools/`) checks the board, writes its counters and can export it as a tracker checklist. An existing board is never overwritten.

Every project also gets `94 Scope.md`: a one-line summary plus Can do / Can't do / Hand off to. Agents read it before taking an ask; anything outside it is handed to the owning project through the Bridge, or the owner is asked to expand the scope or open a new project, so projects stay clean. Fill it with the user when the project is created.

Every project also gets `93 Restart log/` (a short `00 Start here.md` and `02 Decisions and rules.md`). Long LLM sessions lose capability as their memory grows; the cure is a small, current log outside the chat. Rule for every LLM: in a fresh, recycled or compacted session read only that Start here and the State block, write each decision as one line the moment it is made, and start a fresh session instead of pushing through a long one. Existing files are never overwritten.
### Do
```
{{setup}} apply projects
```
For existing projects that lack the State block, show the user the list and add the block (`{{brain}}/04 Knowledge/03 Templates.md`) with their OK. New project later: make a folder `{{projects}}/NN <name>/`, then run the same command.

## admin-project
### Why
The system needs upkeep like any project: tidy notes, triage ideas, keep skills current, check health weekly. One admin project in your main LLM does that, working exactly like your other projects: an organizer, one standing thread or chat per job (Second Brain admin, Skills install and sync), and a weekly audit that runs on a schedule instead of being a third chat.
### Do
1. Ask which LLM is their main one (where they start most work), then save it and the project name (default "Brain & System Admin"):
```
{{setup}} init --set admin_project.main_llm=<claude-ai|claude-code|codex|antigravity|chatgpt|gemini-app> --set admin_project.name="Brain & System Admin"
```
2. Write the setup note with the instructions and starter prompts:
```
{{setup}} apply admin-project
```
3. Open `{{human}}/99 Owner only/02 Admin project.md` with the user and walk through the section for their main LLM: create the project, paste the instructions, start the two standing threads with their starter prompts, and create the weekly audit as a scheduled task. Each item is in its own copy box.

## finish
### Why
A last check proves every part works, and shows what is left on purpose.
### Do
```
{{setup}} check
```
Show the user the table. Anything still MANUAL needs a reason they accepted. Then remind them: the Change log, Requests and Findings in `{{bridge}}/` are how their LLMs keep each other informed.
