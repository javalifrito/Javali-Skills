# Config

Stored in `<vault>/.second-brain/config.json` (synced with the vault; no secrets). Change any key with:
```
python3 scripts/brain_setup.py init --set <key>=<value>
```
Nested keys use dots (`github.user=alex`). Lists use commas (`llms=claude-code,codex`). `true`/`false` and numbers are read as such.

| Key | Default | What it changes |
|---|---|---|
| `owner_name` | `Owner` | How the rules name you |
| `vault_path` | `~/Documents/Obsidian Vault` | Where the vault is (remembered in `~/.second-brain/vault-path`) |
| `brain_folder` | `My Brain` | Folder for rules and knowledge (the reference setup uses `<Name>'s Brain`) |
| `projects_folder` | `Projects` | Folder for project work |
| `trash_folder` | `98 Trash` | Dated trash at the vault root |
| `first_project` | `01 Second Brain` | First project folder created by the `projects` step |
| `explain` | `true` | Explanations in `guide` (also: `explain on` / `explain off`) |
| `llms` | `claude-code,codex,antigravity` | Tools to wire up. Also: `claude-ai`, `chatgpt`, `gemini-cli`, `gemini-app`. Decides which rules files are created |
| `github.enabled` | `true` | Private GitHub copy and the sync job |
| `github.user`, `github.repo` | empty, `my-vault` | Your GitHub user and the vault repo name |
| `backup.enabled` | `true` | Hourly Google Drive backup and the health check |
| `backup.folder` | `Second-brain-backups/obsidian-vault` | Folder inside My Drive |
| `backup.drive_root` | empty (found automatically) | Path of "My Drive" if it is somewhere unusual, or any synced folder on Linux |
| `jobs.label_prefix` | `com.secondbrain` | Name prefix of the scheduled jobs |
| `jobs.sync_minutes`, `jobs.backup_minutes`, `jobs.skills_sync_minutes` | `5`, `60`, `60` | How often the jobs run (the skills job is installed by `shared-skills`) |
| `jobs.bin_dir` | `~/bin` | Where the job scripts are installed |
| `jobs.log_dir` | macOS `~/Library/Logs`, Linux `~/.local/state/second-brain`, Windows `~/AppData/Local/second-brain/logs` | Job logs |
| `jobs.app_wrapper` | `auto` | macOS: wrap jobs in a tiny app when the vault is in a protected folder (`true`, `false`, `auto`) |
| `skills.enabled` | `true` | Shared skills step |
| `skills.repo_url`, `skills.local_path` | empty, `~/Projects/skills` | The skills repo to clone and where |
| `learning.enabled` | `false` | Optional Learning on the Go step: creates the Learning folder and a profile with mode `explain` |
| `cli_hub.enabled` | `false` | Optional CLI Hub step (macOS app to launch and update AI CLIs) |
| `cli_hub.repo_url`, `cli_hub.local_path` | empty, `~/Projects/cli-hub` | The CLI Hub repo to clone and where |
| `tracker.enabled` | `false` | Optional all-projects tracker step |
| `tracker.repo_url`, `tracker.local_path` | empty, `~/Projects/all-projects-tracker` | The tracker repo to clone and where |
| `tracker.output` | `~/.second-brain/tracker/tracker-data.json` | Where the sync writes the data file the viewer reads |
| `organization.choice` | empty | `default` = the default organization rules; `custom` = your own scheme. Set in the `organization` step |
| `organization.custom` | empty | Your own scheme in plain words; written into `10 Organization rules.md` and followed by every LLM |
| `organization.numbering` | `true` | `false` = classic unnumbered note names (`Shared rules.md` instead of `01 Shared rules.md`) |
| `delegations.default` | none | What agents may do on your behalf (merging own PRs and in-project file moves are always on, section 1): `create-repos`, `rename-repos`, `rename-files`, `issues-releases`, `publish-releases`, `install-skills`, `schedule-jobs`, `spend-cap`, `send-outside` (comma list). `none` = nothing extra. Setting it records `delegations.asked` (today); `merge-own-prs` in old configs is ignored |
| `delegations.other` | empty | Free text for anything else you allow |
| `delegations.asked` | empty | Date you answered; empty = not asked yet (the `delegations` step shows MANUAL) |
| `admin_project.name` | `Brain & System Admin` | Name of the admin project in your main LLM |
| `admin_project.main_llm` | empty | The LLM where the admin project lives |
