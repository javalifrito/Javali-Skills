# Organization rules

How every note and folder in this vault is named and placed. Every LLM follows this file when it creates, moves or renames anything.

**Owner's choice:** {{org_choice}}

## The owner's own scheme
{{org_custom}}

If a scheme is written above, it wins over the default rules below wherever they disagree. When the owner changes it, the LLM proposes a rename map (old -> new paths), shows a dry run, and applies it only with the owner's yes (see "Renaming").

## Default rules (and why)
1. **Numbers give a reading order.** Every note and folder a person browses starts with two digits and a space: `NN Name`. Lower = read first. *Why:* Obsidian sorts by name, so the number decides what you see first, and "read 01 before 02" needs no explanation.
2. **`00 Start here.md` is always first**, once per folder, and lists everything in that folder. *Why:* any person or LLM opening a folder knows where to start and what belongs there.
3. **01-89 = content.** A new item takes the next free number. Never renumber others to insert; gaps are fine. *Why:* renumbering breaks links and memory for no gain; importance changes weekly, reading order rarely.
4. **90-99 = background slots at the bottom, same meaning everywhere:** `90 Bridge` (how an area links to others), `91 Findings` (improvement ideas), `92 Status log` (task board + history), `95 Archive` (finished, kept; only once it holds 3+ items), `98 Trash` (vault root only), `99` = not edited by LLMs (owner-only notes, generated files). *Why:* things that must exist but are not daily reading always sit at the bottom, so you know where to scroll.
5. **One trash for the whole vault:** `{{trash}}/<YYYY-MM-DD>/` with a `README.txt` giving the purge date (2-4 weeks). Nothing is deleted; purge only with the owner's yes. *Why:* one place to look, one purge, and every removal can be undone.
6. **Not numbered:** code and tool folders, names tools look for (`README.md`, `SKILL.md`, `AGENTS.md`, `LICENSE`, `package.json`), files that start with a date (the date sorts them), git repos inside the vault, and alerts written by scripts in `05 Inbox`. *Why:* code and tools find files by exact name; dates already sort.
7. **Group at about 10.** A folder may hold up to ~10 numbered items loose; past that, or for a real family, group them into numbered subfolders. *Why:* fewer clicks for small folders, order for big ones.
8. **Rules follow the tool, not the model.** Each tool family has one rules file named by the config it reads: Claude (Claude Code, claude.ai), OpenAI (ChatGPT, Codex), Google (Gemini, Gemini CLI, Antigravity). A tool joins the family whose config file it reads.
9. **Code lives outside the vault** (for example `~/Projects/<repo>`), with a link from the project note. *Why:* the vault stays light to sync and back up.

## Renaming
Never rename by hand: links are often plain text, which Obsidian does not update. Use the skill's `rename_layout.py` with a map of old -> new paths: it rewrites every reference (Markdown links, `%20` links, wikilinks, plain paths, scripts), runs as a dry run first, and fails if an old name is left. Do it inside git so it can be reverted, log it in `{{bridge}}/03 Change log.md`, and tell every LLM in `{{bridge}}/02 Requests.md`. Pointer files and pasted settings name only stable files; if a rename touches them, update `{{human}}/99 Owner only/01 Personalization lines.md` and tell the owner what to re-paste.
