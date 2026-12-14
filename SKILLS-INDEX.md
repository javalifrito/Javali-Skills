# Skills index

Read this first. Pick a shelf, then a skill. Full audit/source details: CATALOG.md.

## New (last 14 days)

`ai-starting-setup`, `brainstorming`, `diagnosing-superpowers`, `dispatching-parallel-agents`, `executing-plans`, `finishing-a-development-branch`, `impeccable`, `json-canvas`, `learning-on-the-go`, `mac-control`, `new-proj`, `obsidian-bases`, `obsidian-cli`, `obsidian-markdown`, `receiving-code-review`, `requesting-code-review`, `skill-reviewer`, `skill-security-audit`, `subagent-driven-development`, `systematic-debugging`, `task-observer`, `test-driven-development`, `using-git-worktrees`, `using-superpowers`, `vercel-composition-patterns`, `vercel-react-view-transitions`, `verification-before-completion`, `writing-plans`, `writing-skills`

## Shelves

| Shelf | About | Skills |
|---|---|---|
| Safety and skill management | Audit, review, write and improve skills before and after they are installed. | 5 |
| Second brain and Obsidian | Obsidian vaults, notes, bases, canvases and the multi-LLM second brain. | 6 |
| Software engineering | Plan, build, test, debug, review and ship code. | 14 |
| Design and UI | Frontend design, critique, polish and UI animation. | 2 |
| Work habits and learning | How you work and learn alongside the LLM. | 1 |
| Mac and devices | Controlling the owner's computer and devices. | 1 |

## Safety and skill management

| Skill | For | Not for | Source |
|---|---|---|---|
| `skill-reviewer` | Review, inventory and share skills; audit third-party skills before install. | The deep security scan itself; use skill-security-audit. | own |
| `skill-security-audit` | Security-audit any skill, plugin, MCP server or hook before installing or enabling it. | Reviewing skill quality or sharing a skill; use skill-reviewer. | own |
| `task-observer` | Log corrections and repeated work, then stage skill updates for approval. | Writing a new skill from scratch; use writing-skills. | task-observer |
| `using-superpowers` | Start of a session: learn how to find and invoke skills. | Doing the actual task; pick the task skill instead. | superpowers |
| `writing-skills` | Create or edit a skill and check it works before deployment. | Reviewing someone else's skill; use skill-reviewer. | superpowers |

## Second brain and Obsidian

| Skill | For | Not for | Source |
|---|---|---|---|
| `ai-starting-setup` | Set up, check or repair a multi-LLM Obsidian second brain. | Writing single notes; use obsidian-markdown. | own |
| `json-canvas` | Create and edit .canvas files with nodes, edges and groups. | Database-style views; use obsidian-bases. | json-canvas |
| `new-proj` | Start a new Second Brain project with every day-one item via brain.py new-project. | Setting up a whole new system; use ai-starting-setup. | own |
| `obsidian-bases` | Create and edit Obsidian Bases (.base files): views, filters, formulas. | Plain notes; use obsidian-markdown. | obsidian-bases |
| `obsidian-cli` | Read, search and manage a vault from the Obsidian CLI; debug plugins. | Writing note syntax; use obsidian-markdown. | obsidian-cli |
| `obsidian-markdown` | Write Obsidian Markdown: wikilinks, embeds, callouts, properties. | Bases or canvases; use obsidian-bases or json-canvas. | obsidian-markdown |

## Software engineering

| Skill | For | Not for | Source |
|---|---|---|---|
| `brainstorming` | Explore intent and design before any new feature or creative work. | Writing the plan; use writing-plans. | superpowers |
| `diagnosing-superpowers` | Find out why a superpowers session went wrong, slow or costly. | Debugging your own code; use systematic-debugging. | superpowers |
| `dispatching-parallel-agents` | Split 2+ independent tasks across parallel agents. | Tasks that share state or depend on each other. | superpowers |
| `executing-plans` | Carry out a written plan yourself in the current session. | Plans with independent tasks; use subagent-driven-development. | superpowers |
| `finishing-a-development-branch` | Decide how to merge, PR or discard finished work. | Starting work; use using-git-worktrees. | superpowers |
| `receiving-code-review` | Evaluate review feedback with rigor before implementing it. | Asking for a review; use requesting-code-review. | superpowers |
| `requesting-code-review` | Ask for review after finishing a task or before merging. | Handling feedback you received; use receiving-code-review. | superpowers |
| `subagent-driven-development` | Run a plan's independent tasks through subagents in this session. | A single sequential plan; use executing-plans. | superpowers |
| `systematic-debugging` | Find the root cause of any bug or failing test before fixing. | Writing new features; use test-driven-development. | superpowers |
| `test-driven-development` | Write the failing test first when building a feature or bugfix. | Diagnosing an existing bug; use systematic-debugging. | superpowers |
| `using-git-worktrees` | Get an isolated workspace before feature work or plan execution. | Merging or closing a branch; use finishing-a-development-branch. | superpowers |
| `vercel-composition-patterns` | React composition: compound components, flexible APIs, fewer boolean props. | Visual design or animation; use impeccable. | vercel-composition-patterns |
| `verification-before-completion` | Run checks and show evidence before claiming work is done. | Reviewing someone's code; use requesting-code-review. | superpowers |
| `writing-plans` | Turn a spec into a step-by-step implementation plan. | Open-ended ideation; use brainstorming. | superpowers |

## Design and UI

| Skill | For | Not for | Source |
|---|---|---|---|
| `impeccable` | Design, critique, audit, polish or animate any frontend or design system. | React code architecture; use vercel-composition-patterns. | impeccable |
| `vercel-react-view-transitions` | Add React View Transition animations and page or shared-element transitions. | General UI polish; use impeccable. | vercel-react-view-transitions |

## Work habits and learning

| Skill | For | Not for | Source |
|---|---|---|---|
| `learning-on-the-go` | Explain new concepts in short cards and quiz, when learning mode is on. | Doing the task itself; it only teaches along the way. | own |

## Mac and devices

| Skill | For | Not for | Source |
|---|---|---|---|
| `mac-control` | Sleep (orchestrator only, R45), dim, screen off, Wi-Fi, Bluetooth or keep-awake on the Mac via one command. | Clicking apps or non-Mac devices; use computer use. | own |
