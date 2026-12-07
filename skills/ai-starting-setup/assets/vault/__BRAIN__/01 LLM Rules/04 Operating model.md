# Operating model (all LLMs)

How every LLM runs a project: kickoff, build, review, close-out. Read at kickoff, at each new phase and at close-out. Built on two open standards most tools read: `AGENTS.md` (always-on rules) and Agent Skills (`SKILL.md` folders).

## Roles
Every project starts with three roles. Never the same session as developer and reviewer of the same work.
- **Orchestrator**: the project's main chat. Owns the brief, the split into chunks, the model plan, integration and every ask to the owner. It validates every model choice.
- **Developer**: builds one chunk at a time.
- **Reviewer**: a separate session with fresh context. Checks the done-when list and the changes. Never below tier T2. Risky work (money, credentials, deploys, public release) gets a reviewer from another vendor.

## Kickoff
1. Read the project's `00 Start here.md` and its open `91 Findings.md` lines.
2. Brief: goal, context, constraints, done-when (`04 Knowledge/03 Templates.md`).
3. Split into chunks, each with a model tier (`05 Model map.md`, after the Model check in Shared rules), a role and a skill.
4. **Skills first:** run the `Cost check` (Shared rules, Script first), then: a script, then an existing skill, then a new skill, then an extra agent.
5. The orchestrator decides whether more is needed to go faster or better: extra developers, extra skills, a research helper, or parallel work. It states the gain, the extra cost and how it runs on the tool in use (below). Parallel work needs the owner's yes.
6. Write the plan in the project's State block.

## Running extra work on any LLM
Pick the cheapest way your tool offers that keeps quality:
| Need | Tools with sub-agents (Claude Code, Codex, Antigravity agent manager) | Chat apps (claude.ai, ChatGPT, Gemini app) |
|---|---|---|
| Keep big searches or logs out of the main context | one read-only sub-agent | a separate chat, paste back the summary |
| Two independent chunks at once | parallel sub-agents on separate branches or worktrees | separate threads or chats, one per chunk |
| A fresh-eyes review | a reviewer sub-agent or separate session | a new chat with only the brief and the result |
| A task another vendor does better or cheaper | hand it over with a brief (`03 Templates.md`) and a Requests entry | same |
Multi-agent runs cost many times the tokens of one chat: use them only when the time saved is worth it.

## The loop
Build, check, review, fix, until the Definition of done is true. Stop only when it is met, when an owner-only item blocks it (ask once, park it, continue others), after 3 failed reviews, or at the budget cap.

## Definition of done
1. Every done-when item has evidence (link, test output, file path).
2. Checks pass. 3. A separate reviewer passed it. 4. Records updated (State block, Change log). 5. Nothing private leaked. 6. One Findings line if something real came up.

## Parallel work
- Default: chunks run one after another. Parallel agents need the owner's yes first.

## Close-out
For each skill the project made or installed: Drop, Memory (lesson kept, skill dropped), Pack, or Tweak. Then update the State block and the Change log.
