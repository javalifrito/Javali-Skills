---
name: new-proj
description: Start a new project in the owner's Second Brain so it follows every rule from its first message. Use when the owner asks for a new project, types /new-proj, or a project folder is missing day-one items. Thin wrapper over the vault script `brain.py new-project`; never copies rules.
---

# New project

The rule card (javali-vault root CLAUDE.md) holds the rules. This skill only runs the script that gives a project its day-one items and collects the owner's OKs. If a step here and the card ever differ, the card wins.

`<vault>` = your javali-vault clone. `B` = `python3 "<vault>/Machine/09 Resources/01 brain/brain.py" --vault "<vault>"`.

1. **Already exists?** `B new-project --check "<NN name>"`. Exit 0: nothing to do, say so. Exit 1: it lists the gaps; continue at step 3 for that folder.
2. **Dry run:** `B new-project "<name>" --goal "<owner's words, verbatim>" [--shares-with "<NN name>"] --dry-run`. Do not reword the goal: copy the owner's message.
3. **One owner card** (phone, R09) with the dry run's facts: name and number, goal words, shared with, code repo yes/no. Recommend an option. Cost check line on the card.
4. **Create:** the same command without `--dry-run`, plus `--llm <vendor/model> --who "<you>" --chat "<chat name>"` so you are checked in. A code repo only on the owner's yes: run the `gh api` line the script prints.
5. **Peer inbox (R36):** in the new project's first session, create its inbox task, then `B peers register --project "<claude.ai name>" --inbox <trig_id>`.
6. **Owner step:** give the fenced block the script printed in its own copy box, as a beginner tutorial: create the claude.ai project, paste the block into its instructions, attach the javali-vault repo.
7. **Finish:** `B new-project --check "<NN name>"` must exit 0 (only the peer inbox may stay open until step 5). Commit through a PR; CI brain-check 17 gates the goal sections. Check out with the `room out` line the script printed.

Never: write rules into the project instructions or the skill; create a repo, trigger or claude.ai project without the owner's yes; delete anything.
