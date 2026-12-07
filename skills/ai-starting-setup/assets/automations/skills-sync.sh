#!/bin/sh
# Shared skills sync: pull the skills repo, then link every skill into every LLM tool.
# Installed by ai-starting-setup (source: assets/automations/skills-sync.sh). Zero tokens.
# Never deletes or moves anything (sync_skills.py runs in its default, add-links-only mode).
S="{{skills_dir}}"
LOG="{{log_dir}}/skills-sync.log"
LAST="{{log_dir}}/skills-sync-last.txt"
log() { echo "$(date -u +%FT%TZ) $*" >> "$LOG"; }
mkdir -p "{{log_dir}}"
[ -f "$S/tools/sync_skills.py" ] || { log "skills repo not found at $S"; exit 1; }
LOCK="{{log_dir}}/skills-sync.lock"
if ! mkdir "$LOCK" 2>/dev/null; then
  if [ -n "$(find "$LOCK" -maxdepth 0 -mmin +15 2>/dev/null)" ]; then rmdir "$LOCK" 2>/dev/null; mkdir "$LOCK" 2>/dev/null || { log "locked, skipping"; exit 0; }
  else log "another run in progress, skipping"; exit 0; fi
fi
trap 'rmdir "$LOCK" 2>/dev/null' EXIT
log "run start"
RC=0
if git -C "$S" pull --ff-only --quiet >>"$LOG" 2>&1; then
  python3 "$S/tools/sync_skills.py" >>"$LOG" 2>&1 || RC=1
else
  log "pull failed (offline or diverged), syncing the current checkout"
  python3 "$S/tools/sync_skills.py" --no-fetch >>"$LOG" 2>&1
  RC=1
fi
if [ "$RC" -eq 0 ]; then date -u +%FT%TZ > "$LAST"; log "sync ok"; else log "sync failed"; fi
exit "$RC"
