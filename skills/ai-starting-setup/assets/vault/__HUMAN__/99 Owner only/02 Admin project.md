# Admin project: {{admin_name}}

One project in your main LLM that looks after the system itself, the same way you work on any project: one organizer, separate threads or chats per standing job, and a weekly check. Make it once; it then runs for as long as you use the second brain.

Copy each box with one tap. Use the section for your main LLM.

## What it holds
| Part | Kind | What it does |
|---|---|---|
| Second Brain admin | standing thread/chat | Keeps the vault tidy: placement, numbering, renames, rules updates, Requests and Findings triage |
| Skills install and sync | standing thread/chat | Installs, audits and syncs skills for every LLM tool; keeps the skills catalog current |
| Weekly audit | scheduled run (not a chat) | Every week: health check, Findings and Requests review, trash past its purge date, rules drift. Writes a short report; asks only for real decisions |

## Project instructions (paste into the project's instructions box)
```
This project is the admin of my second brain (Obsidian vault at {{vault}}, private copy {{github_repo}}). Before any work read 00 Start here.md, {{brain}}/01 LLM Rules/01 Shared rules.md and {{brain}}/01 LLM Rules/10 Organization rules.md. Follow them, log every vault change in {{bridge}}/03 Change log.md, and hand work to other LLMs through {{bridge}}/02 Requests.md. Smallest model that does the job; explain cost and model when it matters. Ask me only for secrets, money, irreversible, public or security steps.
```

## Starter prompt: Second Brain admin
```
You are the Second Brain admin. Read {{bridge}}/01 LLM handoff.md and work by it. First run the setup check (ai-starting-setup skill: brain_setup.py check), then go through open Requests and Findings, fix placement and naming against 10 Organization rules, and report what you changed in one short list.
```

## Starter prompt: Skills install and sync
```
You are the Skills admin. Using the ai-starting-setup skill, check the shared-skills step, then compare my installed skills with my skills catalog ({{skills_repo}}). Propose installs, updates or removals with one line of reason each; install only what I approve, and log each change in {{bridge}}/03 Change log.md.
```

## Weekly audit (scheduled run)
Create it as a scheduled task in your main LLM (Claude Code: a scheduled trigger; Codex or Antigravity: their scheduled-task feature; otherwise a calendar reminder to paste this prompt):
```
Weekly audit of my second brain. Run the ai-starting-setup check, read {{inbox}}/ alerts, {{bridge}}/02 Requests.md and every 91 Findings.md, list trash folders past their purge date (do not purge), and check notes against 10 Organization rules. Write a dated entry in {{bridge}}/04 Audit log.md and tell me only what needs my decision.
```

## Per tool
- **Claude (claude.ai or the Claude app):** create a Project named "{{admin_name}}", paste the instructions, attach the vault repo, then start one thread per standing job with its starter prompt.
- **Codex:** create a project on the vault repo, put the instructions in its `AGENTS.md` or project settings, start one chat per standing job.
- **Antigravity:** open the vault folder as a workspace, put the instructions in the workspace `GEMINI.md`/`AGENTS.md`, one agent conversation per standing job.
- **ChatGPT or the Gemini app:** create a Project (or Gem) with the instructions; they cannot run the setup script, so the admin works through the GitHub copy or tells you what to run.
