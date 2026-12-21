# Skills index

Read this first. Pick a shelf, then a skill. Full audit/source details: CATALOG.md.

## New (last 14 days)

`ai-starting-setup`, `architect`, `arena`, `automate-me`, `benchmark-checklist`, `blast-radius`, `brainstorming`, `bro`, `correct`, `create-formal-verification-skill`, `create-verification-skill`, `diagnosing-superpowers`, `dispatching-parallel-agents`, `executing-plans`, `figure-it-out`, `finishing-a-development-branch`, `how`, `impeccable`, `in-your-own-words`, `interrogate`, `json-canvas`, `ketchup`, `ketchup-video`, `learning-on-the-go`, `mac-control`, `maintain-formal-verification-skill`, `maintain-verification-skill`, `make-bot-ui`, `new-proj`, `no-comments`, `no-prose`, `obsidian-bases`, `obsidian-cli`, `obsidian-markdown`, `ponytail`, `ponytail-audit`, `ponytail-debt`, `ponytail-gain`, `ponytail-help`, `ponytail-review`, `ponytail-task-to-pr`, `poteto-help`, `poteto-mode`, `principle-attack-the-premise`, `principle-boundary-discipline`, `principle-build-the-lever`, `principle-encode-lessons-in-structure`, `principle-exhaust-the-design-space`, `principle-experience-first`, `principle-explain-the-number`, `principle-fix-root-causes`, `principle-foundational-thinking`, `principle-guard-the-context-window`, `principle-laziness-protocol`, `principle-make-operations-idempotent`, `principle-migrate-callers-then-delete-legacy-apis`, `principle-minimize-reader-load`, `principle-model-the-domain`, `principle-never-block-on-the-human`, `principle-outcome-oriented-execution`, `principle-prove-it-works`, `principle-redesign-from-first-principles`, `principle-separate-before-serializing-shared-state`, `principle-sequence-verifiable-units`, `principle-subtract-before-you-add`, `principle-test-behavior-not-implementation`, `principle-type-system-discipline`, `recall`, `receiving-code-review`, `reflect`, `reframe`, `requesting-code-review`, `setup-pstack`, `sharpen`, `show-me-your-work`, `skill-reviewer`, `skill-security-audit`, `statechart`, `subagent-driven-development`, `swarm`, `systematic-debugging`, `task-observer`, `tdd`, `teach`, `technical-writing`, `test-driven-development`, `thermo-nuclear-code-quality-review`, `typescript-best-practices`, `unslop`, `using-git-worktrees`, `using-superpowers`, `vercel-composition-patterns`, `vercel-react-view-transitions`, `verification-before-completion`, `why`, `writing-plans`, `writing-skills`

## Shelves

| Shelf | About | Skills |
|---|---|---|
| Safety and skill management | Audit, review, write and improve skills before and after they are installed. | 5 |
| Second brain and Obsidian | Obsidian vaults, notes, bases, canvases and the multi-LLM second brain. | 6 |
| Software engineering | Plan, build, test, debug, review and ship code. | 71 |
| Design and UI | Frontend design, critique, polish and UI animation. | 2 |
| Work habits and learning | How you work and learn alongside the LLM. | 12 |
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
| `architect` | Sketch types and module structure before coding, then steer the build. (pstack, /architect) | Small edits with an obvious shape. | pstack |
| `arena` | Run several parallel attempts at one task and graft the best parts. (pstack) | Cheap or routine tasks; it multiplies token cost. | pstack |
| `benchmark-checklist` | Vet a performance measurement before trusting it. (pstack) | Profiling or fixing the slowdown itself. | pstack |
| `blast-radius` | Find what a change could break outside the diff before shipping. (pstack) | Reviewing code style; use a code review skill. | pstack |
| `brainstorming` | Explore intent and design before any new feature or creative work. | Writing the plan; use writing-plans. | superpowers |
| `correct` | Find mistakes agents keep repeating in a repo and make them impossible. (pstack) | Fixing one bug; use systematic-debugging. | pstack |
| `create-formal-verification-skill` | Generate a project skill that formally proves a key code property. (pstack) | Projects without a high-cost bug area; use tests. | pstack |
| `create-verification-skill` | Generate a project skill that drives the app like a user. (pstack) | One-off manual checks. | pstack |
| `diagnosing-superpowers` | Find out why a superpowers session went wrong, slow or costly. | Debugging your own code; use systematic-debugging. | superpowers |
| `dispatching-parallel-agents` | Split 2+ independent tasks across parallel agents. | Tasks that share state or depend on each other. | superpowers |
| `executing-plans` | Carry out a written plan yourself in the current session. | Plans with independent tasks; use subagent-driven-development. | superpowers |
| `figure-it-out` | Design an auditable playbook for big work no other playbook fits. (pstack) | Tasks a normal plan covers; use writing-plans. | pstack |
| `finishing-a-development-branch` | Decide how to merge, PR or discard finished work. | Starting work; use using-git-worktrees. | superpowers |
| `how` | Explain how code works before you change it. (pstack, /how) | Design rationale; use why. | pstack |
| `interrogate` | Adversarial multi-model review that stress-tests code or a plan. (pstack) | Quick everyday reviews; costly multi-model run. | pstack |
| `maintain-formal-verification-skill` | Bring formal verification back in line after code changes. (pstack) | Projects without a formal verification skill. | pstack |
| `maintain-verification-skill` | Keep a project's verification skill and feature map honest. (pstack) | Projects without a verification skill. | pstack |
| `make-bot-ui` | Build a UI that wakes a Cursor bot by webhook, on Tailscale. (pstack) | The owner's Mac without a yes: it installs Tailscale with sudo. | pstack |
| `no-comments` | Review and clean code comments with the Comment Sicko agent. (pstack) | Writing docs; use technical-writing. | pstack |
| `no-prose` | Replace agent prose rules with code, lints and tests. (pstack) | javali-vault: its CLAUDE.md is generated; never run it there. | pstack |
| `ponytail` | Smallest change that fully solves a coding task; anti over-engineering. (ponytail) | Tasks where the owner asked for a full or robust build. | ponytail |
| `ponytail-audit` | Whole-repo quality audit: bugs, security, load, bloat. (ponytail) | Reviewing one change; use ponytail-review. | ponytail |
| `ponytail-debt` | List shortcut: comments as a debt ledger. (ponytail) | Repos that never used ponytail shortcut comments. | ponytail |
| `ponytail-gain` | Show ponytail's benchmark savings. (ponytail) | Measuring your own project's savings. | ponytail |
| `ponytail-help` | Quick reference for ponytail levels and commands. (ponytail) | Installing or updating ponytail; the sync job does that. | ponytail |
| `ponytail-review` | Review one change: logic, safety, simplicity. (ponytail) | Whole-repo audits; use ponytail-audit. | ponytail |
| `ponytail-task-to-pr` | Turn a task into a PR, then review and fix it. (ponytail) | Repos where you may not open PRs. | ponytail |
| `poteto-help` | Guide to pstack setup and which pstack skill or playbook to use. (pstack) | Non-pstack questions. | pstack |
| `poteto-mode` | pstack's full working style: playbooks, subagents, verified work. (pstack, /poteto-mode) | Overriding the owner's rule card; the card wins on autonomy. | pstack |
| `principle-attack-the-premise` | After two fixes with one premise fail, question the premise. (pstack principle) | A first failed attempt. | pstack |
| `principle-boundary-discipline` | Wire validation and error handling at system boundaries. (pstack principle) | Internal pure functions. | pstack |
| `principle-build-the-lever` | Build a tool or script before doing repetitive work by hand. (pstack principle) | Truly one-off edits. | pstack |
| `principle-encode-lessons-in-structure` | Turn a repeated instruction into a lint, check or script. (pstack principle) | First-time instructions. | pstack |
| `principle-exhaust-the-design-space` | Explore many designs for a novel UI or architecture choice. (pstack principle) | Decisions with a clear precedent. | pstack |
| `principle-experience-first` | Weigh product and UX tradeoffs from the user's side. (pstack principle) | Pure backend refactors. | pstack |
| `principle-explain-the-number` | Explain a metric before trusting or acting on it. (pstack principle) | Non-numeric decisions. | pstack |
| `principle-fix-root-causes` | Debug to the root cause, not the symptom. (pstack principle) | Emergency hotfixes you will revisit. | pstack |
| `principle-foundational-thinking` | Pick core types and data structures before writing logic. (pstack principle) | Tiny scripts. | pstack |
| `principle-guard-the-context-window` | Keep context small: big outputs, long files, fan-out. (pstack principle) | Short sessions. | pstack |
| `principle-laziness-protocol` | Keep diffs small; refuse needless layers. (pstack principle) | Builds the owner asked to be complete. | pstack |
| `principle-make-operations-idempotent` | Make commands safe to re-run after crashes. (pstack principle) | Read-only code. | pstack |
| `principle-migrate-callers-then-delete-legacy-apis` | Move all callers to a new API, then delete the old. (pstack principle) | Public APIs with outside users. | pstack |
| `principle-minimize-reader-load` | Shape code so it is easy to trace. (pstack principle) | Generated code. | pstack |
| `principle-model-the-domain` | Model state explicitly when logic branches a lot. (pstack principle) | Stateless helpers. | pstack |
| `principle-never-block-on-the-human` | Proceed on reversible work instead of asking. (pstack principle) | Secrets, money, production or public steps: ask (rule card). | pstack |
| `principle-outcome-oriented-execution` | Run planned migrations phase by phase toward the outcome. (pstack principle) | Unplanned small fixes. | pstack |
| `principle-prove-it-works` | Verify the result before declaring done. (pstack principle) | Nothing: always applies. | pstack |
| `principle-redesign-from-first-principles` | Redesign when a new requirement doesn't fit the design. (pstack principle) | Requirements that fit cleanly. | pstack |
| `principle-separate-before-serializing-shared-state` | Split shared state before parallel actors write it. (pstack principle) | Single-writer code. | pstack |
| `principle-sequence-verifiable-units` | Split multi-step work into checkable units. (pstack principle) | Single small edits. | pstack |
| `principle-subtract-before-you-add` | Remove before adding during refactors or rewrites. (pstack principle) | Greenfield code. | pstack |
| `principle-test-behavior-not-implementation` | Test behaviour, not internals, when writing tests. (pstack principle) | Choosing a test framework. | pstack |
| `principle-type-system-discipline` | Design tight types and signatures. (pstack principle) | Untyped quick scripts. | pstack |
| `receiving-code-review` | Evaluate review feedback with rigor before implementing it. | Asking for a review; use requesting-code-review. | superpowers |
| `requesting-code-review` | Ask for review after finishing a task or before merging. | Handling feedback you received; use receiving-code-review. | superpowers |
| `setup-pstack` | Pick pstack's models and budget per role. (pstack) | Claude-only setups: it writes a Cursor rules file. | pstack |
| `sharpen` | Make a task deeper, not bigger, and rewrite the prompt. (pstack) | Tasks already well specified. | pstack |
| `show-me-your-work` | Keep a TSV decision log for long unattended runs. (pstack) | Short interactive tasks. | pstack |
| `statechart` | Check a TLA+ model or Lean proof and draw it. (pstack) | Projects without TLA+ or Lean; needs bun and Java. | pstack |
| `subagent-driven-development` | Run a plan's independent tasks through subagents in this session. | A single sequential plan; use executing-plans. | superpowers |
| `swarm` | Fan out parallel workers and return one report. (pstack) | Small tasks; costs many agents. | pstack |
| `systematic-debugging` | Find the root cause of any bug or failing test before fixing. | Writing new features; use test-driven-development. | superpowers |
| `tdd` | Test-first work when you ask for TDD or a failing test. (pstack) | Normal coding; use test-driven-development by default. | pstack |
| `test-driven-development` | Write the failing test first when building a feature or bugfix. | Diagnosing an existing bug; use systematic-debugging. | superpowers |
| `thermo-nuclear-code-quality-review` | Very strict maintainability review of a branch: structure, giant files, spaghetti. (Cursor) | Bug hunting; use a correctness review. | thermo-nuclear-code-quality-review |
| `typescript-best-practices` | TypeScript conventions for writing and reviewing TS code. (pstack) | Other languages. | pstack |
| `using-git-worktrees` | Get an isolated workspace before feature work or plan execution. | Merging or closing a branch; use finishing-a-development-branch. | superpowers |
| `vercel-composition-patterns` | React composition: compound components, flexible APIs, fewer boolean props. | Visual design or animation; use impeccable. | vercel-composition-patterns |
| `verification-before-completion` | Run checks and show evidence before claiming work is done. | Reviewing someone's code; use requesting-code-review. | superpowers |
| `why` | Explain why code works this way or why a choice was made. (pstack) | How it works; use how. | pstack |
| `writing-plans` | Turn a spec into a step-by-step implementation plan. | Open-ended ideation; use brainstorming. | superpowers |

## Design and UI

| Skill | For | Not for | Source |
|---|---|---|---|
| `impeccable` | Design, critique, audit, polish or animate any frontend or design system. | React code architecture; use vercel-composition-patterns. | impeccable |
| `vercel-react-view-transitions` | Add React View Transition animations and page or shared-element transitions. | General UI polish; use impeccable. | vercel-react-view-transitions |

## Work habits and learning

| Skill | For | Not for | Source |
|---|---|---|---|
| `automate-me` | Turn your working style into a personal -mode skill. (pstack) | Writing a general skill; use skill-creator or writing-skills. | pstack |
| `bro` | Restate the last message in plain words, no jargon. (pstack) | Explaining a whole body of work; use teach. | pstack |
| `in-your-own-words` | Restate the user's goals and problem to check understanding. (pstack) | Summarising finished work; use ketchup. | pstack |
| `ketchup` | Catch the user up on what changed since their last message. (pstack) | Long handoffs between sessions; use recall. | pstack |
| `ketchup-video` | Catch-up as a short subtitled slide video. (pstack) | Phone-only use; needs local video tools. | pstack |
| `learning-on-the-go` | Explain new concepts in short cards and quiz, when learning mode is on. | Doing the task itself; it only teaches along the way. | own |
| `recall` | Rebuild recent working context from chat history and live state. (pstack) | Vault projects: use the brain.py start command first. | pstack |
| `reflect` | Turn session learnings into concrete edits. (pstack) | Vault rules: those change only in 10 Rules. | pstack |
| `reframe` | Learn the expert words for what you're building. (pstack) | Explaining code; use how. | pstack |
| `teach` | Explain a body of work so a person truly understands it. (pstack) | One message; use bro. | pstack |
| `technical-writing` | Write technical docs to a layered style standard. (pstack) | Casual chat replies. | pstack |
| `unslop` | Cut AI tells from any writing. (pstack) | Code; prose only. | pstack |

## Mac and devices

| Skill | For | Not for | Source |
|---|---|---|---|
| `mac-control` | Sleep (orchestrator only, R45), dim, screen off, Wi-Fi, Bluetooth or keep-awake on the Mac via one command. | Clicking apps or non-Mac devices; use computer use. | own |
