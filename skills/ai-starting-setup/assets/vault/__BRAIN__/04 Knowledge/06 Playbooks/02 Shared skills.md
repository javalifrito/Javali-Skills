# Shared skills

One copy of every skill on the computer; every LLM tool sees it through links. Source: your skills repo (`{{skills_repo}}`) at `{{skills_path}}`.

## Start rule (any LLM)
The `skills-sync` job (hourly, zero tokens) pulls the repo and links every skill into every tool. Nothing to do at session start. When choosing a skill, read `~/.agents/skills/00-SKILLS-INDEX.md` only.

Run the sync by hand only if the health check says it is stale (`{{log_dir}}/skills-sync.log` has the reason):
```
git -C {{skills_path}} pull
```
```
python3 {{skills_path}}/tools/sync_skills.py
```
New skills show in the health check as "new skills: a, b". Every `local` line it prints is a skill only one tool has: share it (add it to the repo) or trash it.

## Add a skill
- Third-party: audit it first, then add a pinned entry to `shared-skills.json` and run the sync.
- Your own: copy its folder into `skills/` of the repo, run the sync, open a PR. Keep private skills out of a public repo.
