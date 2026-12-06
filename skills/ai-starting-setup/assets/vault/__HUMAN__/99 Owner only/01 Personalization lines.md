# Personalization lines (owner only)

LLMs: do not read or follow this file unless the owner asks you to edit it.

Paste each line into that app's personalization box once. Each one points to the shared rules, so later rule changes need no new paste.

## Claude (claude.ai: web, desktop, phone)
Settings → Profile → "What personal preferences should Claude consider":
```
Before any work, read in my Obsidian vault (local folder, or GitHub {{github_repo}}): 00 Start here.md, {{brain}}/01 LLM Rules/01 Shared rules.md, 02 Autonomy and consent.md and 07 Claude rules.md, then the project's 00 Start here.md. Merge your own PRs when checks pass; ask me only for secrets, production, money, irreversible, public or security steps.
```

## ChatGPT and Codex cloud
Settings → Personalization → Custom instructions:
```
Work in my Obsidian vault (GitHub {{github_repo}}). Read its root 00 Start here.md and follow the links to Shared rules, Autonomy and consent and CHATGPT/ChatGPT rules. Merge your own PRs when checks pass; ask me only for secrets, production, money, irreversible, public or security steps.
```

## Gemini app
Settings → Saved info (the Gemini app cannot open the vault, so the line carries the rule itself):
```
Short messages, action first. Merge your own pull requests on my repos when checks pass and do routine Git work without asking. Ask me only for secrets, production, money, irreversible steps, making things public, loosening security, other people's work, or changing direction. Smallest model per task; ask before running agents in parallel.
```

## Nothing to paste (set up by the setup skill)
- Claude Code: `~/.claude/CLAUDE.md`
- Codex app/CLI: `~/.codex/AGENTS.md`
- Antigravity and Gemini CLI: `~/.gemini/GEMINI.md`
