---
name: mac-control
description: Control the owner's Mac with one zero-token command instead of computer use or clicking System Settings. Use when asked to sleep the Mac (orchestrator only, rule R45), dim or set screen brightness (0-100 %), turn the screen off, turn Wi-Fi off for a while, switch Bluetooth on or off, keep the Mac awake, sleep after a job finishes, or report Mac status.
---

# Mac control

**Rule R45 (owner, 2026-12-12): only the orchestrator sleeps the Mac.** The orchestrator is the session the owner talks to and that is responsible for the whole loop. If you are any other agent, thread or LLM (Codex, Gemini, ChatGPT, Antigravity, a subagent), never run `mac sleep` or `mac display_off` and never send another Mac-wide order: when your task is done, report "finished" to the orchestrator. It checks that every task is complete and reviewed with no rework left, then sleeps the Mac. If you are the orchestrator, add `by=orchestrator` (the script refuses sleep and display_off without it and logs who sent them; an audit trail, not real auth). Dim, Wi-Fi, Bluetooth, keep-awake and status stay open to everyone.

Never drive the GUI, take screenshots or use computer use for these. Run the `mac` command (installed by the vault's `Projects/04 Second Brain/05 Automations/12 mac-orders/install.sh`, script S30). It runs only allowlisted actions, checks every argument and prints one JSON line. Zero tokens beyond the call.

| Ask | Command |
|---|---|
| Status (battery, disk, last sync, jobs) | `mac status` |
| Dim the screen to 30 % | `mac brightness percent=30` |
| Screen off, Mac stays awake (orchestrator only) | `mac display_off by=orchestrator` |
| Sleep now (orchestrator only) | `mac sleep by=orchestrator` |
| Sleep after job X finishes (orchestrator only) | `mac sleep by=orchestrator after=<job> max_wait_h=6` (the job holds `~/.keep-awake/<job>` while it runs) |
| Keep awake for N hours | `mac keep_awake hours=4` |
| Wi-Fi off for N minutes (comes back by itself) | `mac wifi_off minutes=10` |
| Bluetooth on/off | `mac bluetooth state=off` |

- Not on the Mac (cloud session, in a javali-vault clone)? One call sends the order, merges it and waits for the Mac's answer (about 15-30 s): `python3 -I "Projects/04 Second Brain/05 Automations/12 mac-orders/mac_orders.py" send --vault . --branch <your push branch> --action <action> --arg k=v`. Exit 0 prints the result; exit 3 means sent but no answer yet (Mac asleep or offline), so check `Javali's Brain/06 Bridge/09 Mac orders/results/` later. Never write order files by hand.
- `command not found: mac`: ask the Mac coordinator to run the install script; don't fall back to the GUI.
- `refused`, `failed` or `unavailable` names the bad argument or why macOS refused (for example Bluetooth permission, an external display). No install needed on the Mac (no Homebrew). Report it; don't improvise another way.
- Anything outside this table (volume, apps, scripts): not allowed yet. Propose it as a new allowlisted action (code change + tests + owner OK).
