#!/usr/bin/env python3
"""Hourly health check for the vault automations (zero tokens).

Run by the hourly backup launcher after each backup:
  health_check.py --backup-rc <exit code of vault_backup.py>
Checks: shared skills synced recently (lists new skills), GitHub sync pushed recently, sync not blocked by the secret scan,
backup exit code 0, no unresolved SYNC CONFLICT note.
Problem -> writes `{{brain}}/05 Inbox/HEALTH ALERT.md` (overwrites).
All clear and an old alert exists -> moves it to `{{trash}}/<date>/` (trash, not delete).
Every run writes one line to {{log_dir}}/vault-health.log.
"""
import argparse
import datetime
import shutil
import sys
from pathlib import Path

PUSH_MAX_MIN = 30
SKILLS_MIN = {{skills_sync_minutes}}
ALERT_REL = "{{inbox}}/HEALTH ALERT.md"
CONFLICT_REL = "{{inbox}}/SYNC CONFLICT.md"


def utcnow():
    return datetime.datetime.now(datetime.timezone.utc)


def last_push_age_min(last_file, now):
    try:
        t = datetime.datetime.strptime(last_file.read_text().strip(), "%Y-%m-%dT%H:%M:%SZ")
    except (OSError, ValueError):
        return None
    return (now - t.replace(tzinfo=datetime.timezone.utc)).total_seconds() / 60


def sync_blocked(log):
    """True when the sync's last run ended in a failure line."""
    try:
        lines = [l for l in log.read_text(encoding="utf-8", errors="ignore").splitlines() if l[:4].isdigit()]
    except OSError:
        return False
    return bool(lines) and any(k in lines[-1] for k in ("commit blocked", "failed", "no push"))


def skills_status(logs, now, interval_min):
    """(problem or None, [new skill names from the last run]). Silent when the skills job was never installed."""
    log = logs / "skills-sync.log"
    if not log.exists():
        return None, []
    lines = log.read_text(encoding="utf-8", errors="ignore").splitlines()
    start = max([i for i, l in enumerate(lines) if l.endswith(" run start")] or [0])
    new = [l[4:].split()[0] for l in lines[start:] if l.startswith("new ") and l[4:].split()]
    age = last_push_age_min(logs / "skills-sync-last.txt", now)
    if age is None:
        return "Skills sync: no successful run recorded ({{log_dir}}/skills-sync.log). Run: python3 {{skills_dir}}/tools/sync_skills.py", new
    if age > 3 * interval_min:
        return "Skills sync: last success %d min ago (limit %d). Run: git -C {{skills_dir}} pull; python3 {{skills_dir}}/tools/sync_skills.py" % (age, 3 * interval_min), new
    return None, new


def conflict_open(vault):
    p = vault / CONFLICT_REL
    if not p.exists():
        return False
    lines = [l for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    return not (lines and lines[-1].lstrip("- ").startswith("Resolved"))


def check(vault, logs, backup_rc, now):
    problems = []
    age = last_push_age_min(logs / "vault-sync-last.txt", now)
    if age is None:
        problems.append("GitHub sync: no successful push recorded ({{log_dir}}/vault-sync-last.txt).")
    elif age > PUSH_MAX_MIN:
        problems.append("GitHub sync: last push %d min ago (limit %d). See {{log_dir}}/vault-sync.log." % (age, PUSH_MAX_MIN))
    if sync_blocked(logs / "vault-sync.log"):
        problems.append("GitHub sync stopped at its last run (secret scan block or git error): read the end of {{log_dir}}/vault-sync.log.")
    if backup_rc not in (None, 0):
        problems.append("Drive backup exited with code %s. See {{log_dir}}/vault-backup.log." % backup_rc)
    sk, new = skills_status(logs, now, SKILLS_MIN)
    if sk:
        problems.append(sk)
    if new:
        problems.append("new skills: " + ", ".join(new))
    if conflict_open(vault):
        problems.append("Unresolved sync conflict: read `%s`, merge, then add a line starting 'Resolved'." % CONFLICT_REL)
    return problems


def report(vault, logs, problems, now):
    stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    alert = vault / ALERT_REL
    logs.mkdir(parents=True, exist_ok=True)
    with open(logs / "vault-health.log", "a", encoding="utf-8") as f:
        f.write(stamp + " " + ("OK" if not problems else "PROBLEM " + " | ".join(problems)) + "\n")
    if problems:
        alert.parent.mkdir(parents=True, exist_ok=True)
        body = ["# Vault automations need attention (" + stamp + " UTC)", "",
                "Zero-token health check. Fix guide: ai-starting-setup skill, references/steps.md (or run brain_setup.py check).", ""]
        alert.write_text("\n".join(body + ["- " + p for p in problems]) + "\n", encoding="utf-8")
    elif alert.exists():
        day = now.astimezone().strftime("%Y-%m-%d")
        dest = vault / "{{trash}}" / day
        dest.mkdir(parents=True, exist_ok=True)
        shutil.move(str(alert), str(dest / ("HEALTH ALERT resolved " + now.astimezone().strftime("%H%M") + ".md")))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault", default="{{vault}}")
    ap.add_argument("--logs", default="{{log_dir}}")
    ap.add_argument("--backup-rc", type=int, default=None)
    a = ap.parse_args(argv)
    now = utcnow()
    problems = check(Path(a.vault), Path(a.logs), a.backup_rc, now)
    report(Path(a.vault), Path(a.logs), problems, now)
    print("OK" if not problems else "\n".join(problems))
    return 0


if __name__ == "__main__":
    sys.exit(main())
