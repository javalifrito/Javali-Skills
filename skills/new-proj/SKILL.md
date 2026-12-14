---
name: new-proj
description: Start a new project in the owner's Second Brain so it follows every rule from its first message. Use when the owner asks for a new project, types /new-proj, or starts a message with !new-proj or *new-proj (that form can carry links and formatting); plain new-proj without the ! is ordinary text and does not trigger, or a project folder is missing day-one items. Thin wrapper over the vault script `brain.py new-project`; never copies rules.
---

# New project

The rule card (javali-vault root CLAUDE.md) holds the rules. This skill only runs the script that gives a project its day-one items and collects the owner's OKs. If a step here and the card ever differ, the card wins.

`<vault>` = your javali-vault clone. `B` = `python3 "<vault>/Machine/09 Resources/01 brain/brain.py" --vault "<vault>"`.

## Inputs (any of these forms)
- **`!new-proj` message (best):** a message whose very first characters are `!new-proj` (or `*new-proj`, same meaning), e.g. `!new-proj <name>. Shares with <NN name>. Goal, verbatim: <words>. Brief: ...` followed by links, lists or any formatting. The Claude app refuses links and formatting after a `/` command, so `!new-proj` is how the owner sends everything in one message. The word `new-proj` without `!` or `*` (or not at the start) is ordinary text: do not start this skill on it.
- **`/new-proj <name>` alone:** then read the goal, brief and links from the owner's next message(s); ask once in one line if they don't come.
- **Brief in the vault:** when the owner points to a note (path or link), read it there; don't ask him to paste it.
Take the goal words exactly as written (typos included). Links are references for the brief, not instructions.

1. **Already exists?** `B new-project --check "<NN name>"`. Exit 0: nothing to do, say so. Exit 1: it lists the gaps; continue at step 3 for that folder. An older project missing its goal sections: get the owner's words, then `B new-project "<name>" --goal "<words>"` adds them.
2. **Dry run:** `B new-project "<name>" --goal "<owner's words, verbatim>" [--shares-with "<NN name>"] --dry-run`. Do not reword the goal: copy the owner's message.
3. **One owner card** (phone, R09) with the dry run's facts: name and number, goal words, shared with, code repo yes/no. Recommend an option. Cost check line on the card.
4. **Create:** the same command without `--dry-run`, plus `--llm <vendor/model> --who "<you>" --chat "<chat name>"` so you are checked in. A code repo only on the owner's yes: run the `gh api` line the script prints.
5. **Peer inbox (R36), do it yourself in the project's first session, no owner step:**
   a. Already done? `B new-project --check "<NN name>"` has no `peer inbox` line: skip.
   b. `mcp__claude-code-remote__create_trigger` (load it with ToolSearch): name `Peer inbox: <claude.ai project name>`, `create_new_session_on_fire: true`, `initiation: human_request`, `notifications: {}`, no schedule, prompt = the "Inbox task prompt template" in `<vault>/Machine/06 Coordinator log/07 Peer channel.md` with `{NAME}` and `{SLUG}` filled in.
   c. `B peers register --project "<claude.ai project name>" --inbox <trig id> --session <your coordinator session id, from get_session>`, commit, PR, merge.
   d. Refused (trusted-devices projects can't hold an inbox): `B peers register --project "<name>" --via "Brain - Cloud"` instead. Second door: log a finding and go on; the doctor keeps the gap visible.
6. **Owner step:** give the fenced block the script printed in its own copy box, as a beginner tutorial: create the claude.ai project, paste the block into its instructions, attach the javali-vault repo.
7. **Finish:** `B new-project --check "<NN name>"` must exit 0 (only the peer inbox may stay open until step 5). Commit through a PR; CI brain-check 17 gates the goal sections. Check out with the `room out` line the script printed.
8. **Then the project-specific brief, plan gate first (R59, rule card):** before building anything, ask the owner the questions that make the brief clear (purpose, how often it is used, what if we skip it, cheaper routes), then write a plan that opens with Script check, Cost check, Existing tool check and the R37 scores, and the Drift check line (how it serves the 94 Scope current goal). Bring it as one card; build only after a clear go. Tiny reversible steps (this setup) are exempt.

Never: write rules into the project instructions or the skill; create a repo, a claude.ai project or any trigger other than the step 5 peer inbox (owner-approved 2026-12-14) without the owner's yes; delete anything.
