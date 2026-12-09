"""Tests for brain_setup.py: fresh setup, idempotence, never overwrite, explain toggle, public safety.

Run: python3 -m unittest discover -s skills/ai-starting-setup/scripts/tests
"""
import contextlib
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import brain_setup as bs  # noqa: E402

SKILL = HERE.parent.parent


def call(*argv, home, osn="linux"):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = bs.main(list(argv), home=home, osn=osn)
    return rc, out.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.home = self.root / "home"
        (self.home / ".claude").mkdir(parents=True)
        self.vault = self.root / "vault"
        self.v = ["--vault", str(self.vault)]

    def tearDown(self):
        self.tmp.cleanup()

    def init(self, *extra):
        return call("init", *self.v, "--set", "owner_name=Alex", "--set", "brain_folder=Alex's Brain",
                    "--set", "llms=claude-code,codex", "--set", "skills.enabled=false",
                    "--set", "organization.choice=default", *extra, home=self.home)

    def status(self):
        rc, out = call("check", *self.v, "--json", home=self.home)
        return {s["id"]: s for s in json.loads(out)["steps"]}


class FreshSetup(Base):
    def test_no_config_blocks_vault_steps(self):
        st = self.status()
        self.assertEqual(st["config"]["status"], "missing")
        self.assertEqual(st["folders"]["status"], "blocked")
        rc, _ = call("apply", *self.v, home=self.home)
        self.assertEqual(rc, 3)  # apply refuses without a config
        self.assertFalse(self.vault.exists())

    def test_apply_creates_then_all_ok_and_rerun_changes_nothing(self):
        self.init()
        rc, out = call("apply", *self.v, home=self.home)
        self.assertEqual(rc, 0)
        brain = self.vault / "Alex's Brain"
        for rel in ["01 LLM Rules/01 Shared rules.md", "01 LLM Rules/02 Autonomy and consent.md",
                    "01 LLM Rules/07 Claude rules.md", "01 LLM Rules/08 OpenAI rules.md",
                    "06 Bridge/03 Change log.md", "04 Knowledge/06 Playbooks/01 Restore from backup.md"]:
            self.assertTrue((brain / rel).exists(), rel)
        self.assertFalse((brain / "01 LLM Rules/09 Google rules.md").exists())  # gemini not chosen
        for rel in ["01 LLM Rules/10 Organization rules.md", "06 Bridge/01 LLM handoff.md"]:
            self.assertTrue((brain / rel).exists(), rel)
        for rel in ["Human/01 Profile/01 Me and setup.md", "Human/99 Owner only/02 Admin project.md", "Machine/00 Start here.md"]:
            self.assertTrue((self.vault / rel).exists(), rel)
        self.assertFalse((brain / "99 Owner only").exists())
        self.assertFalse((brain / "03 Profile").exists())
        self.assertIn("Brain & System Admin", (self.vault / "Human/99 Owner only/02 Admin project.md").read_text())
        self.assertTrue((self.vault / "Projects/01 Second Brain/91 Findings.md").exists())
        self.assertTrue((self.vault / ".githooks/pre-commit").exists())
        self.assertIn("second-brain:start", (self.home / ".claude/CLAUDE.md").read_text())
        text = (brain / "01 LLM Rules/02 Autonomy and consent.md").read_text()
        self.assertIn("Alex", text)
        self.assertNotIn("{{", text)
        st = self.status()
        for sid in ["config", "organization", "folders", "rules", "knowledge", "handoffs", "trash", "git-local", "projects"]:
            self.assertEqual(st[sid]["status"], "ok", (sid, st[sid]))
        rc, out = call("apply", *self.v, home=self.home)
        self.assertEqual(out.count("nothing to do"), len(bs.SAFE_DEFAULT) - 1, out)  # delegations only notes "not asked yet"

    def test_jobs_need_naming_and_off_is_respected(self):
        self.init("--set", "backup.enabled=false")
        rc, out = call("apply", *self.v, home=self.home)
        self.assertNotIn("vault-sync.sh", out)  # default apply never schedules jobs
        rc, out = call("apply", *self.v, "backup-job", home=self.home)
        self.assertIn("off in your config", out)
        self.assertFalse((self.home / "bin/vault_backup.py").exists())

    def test_dry_run_changes_nothing(self):
        self.init()
        before = sorted(p for p in self.root.rglob("*"))
        rc, out = call("apply", *self.v, "--dry-run", home=self.home)
        self.assertIn("would create", out)
        self.assertEqual(before, sorted(p for p in self.root.rglob("*")))


class RootGuard(Base):
    def test_root_guard_warns_on_strays_and_ignores_hidden(self):
        self.init()
        call("apply", *self.v, home=self.home)
        self.assertEqual(self.status()["root-guard"]["status"], "ok")
        (self.vault / "Random folder").mkdir()
        (self.vault / "notes.md").write_text("x")
        (self.vault / ".hidden").mkdir()
        st = self.status()["root-guard"]
        self.assertEqual(st["status"], "warn")
        text = " ".join(st["details"])
        self.assertIn("Random folder", text)
        self.assertIn("notes.md", text)
        self.assertNotIn(".hidden", text)
        self.assertNotIn("Machine,", text.split("Move")[0])  # zones are never flagged

    def test_old_layout_is_detected_and_migrated(self):
        self.init()
        call("apply", *self.v, home=self.home)
        brain = self.vault / "Alex's Brain"
        (brain / "03 Profile").mkdir()
        (self.vault / "Human/01 Profile/01 Me and setup.md").rename(brain / "03 Profile/01 Me and setup.md")
        st = self.status()["folders"]
        self.assertEqual(st["status"], "differs")
        self.assertIn("old layout", " ".join(st["details"]))
        mp = Path(__file__).resolve().parents[2] / "assets/layout/zones-v1.json"
        rl = Path(__file__).resolve().parents[1] / "rename_layout.py"
        subprocess.run([sys.executable, str(rl), "--vault", str(self.vault), "--brain", "Alex's Brain",
                        "--human", "Human", "--machine", "Machine", "--map", str(mp), "--apply"],
                       capture_output=True, text=True)
        self.assertTrue((self.vault / "Human/01 Profile/01 Me and setup.md").exists())


class Repair(Base):
    def setUp(self):
        super().setUp()
        self.init()
        call("apply", *self.v, home=self.home)
        self.rules = self.vault / "Alex's Brain/01 LLM Rules/01 Shared rules.md"

    def test_differs_is_flagged_never_overwritten(self):
        self.rules.write_text("# My own rules\n\n## Communication (mine)\nshort\n")
        st = self.status()
        self.assertEqual(st["rules"]["status"], "differs")
        self.assertTrue(any("Advisor principles" in d for d in st["rules"]["details"]))
        call("apply", *self.v, "rules", home=self.home)
        self.assertIn("My own rules", self.rules.read_text())

    def test_fix_writes_proposal_replace_trashes_old(self):
        self.rules.write_text("# Mine\n")
        call("apply", *self.v, "rules", "--fix", home=self.home)
        self.assertEqual(self.rules.read_text(), "# Mine\n")
        prop = list((self.vault / "Alex's Brain/05 Inbox/setup proposals").rglob("01 Shared rules.md"))
        self.assertEqual(len(prop), 1)
        call("apply", *self.v, "rules", "--replace", home=self.home)
        self.assertIn("## Advisor principles", self.rules.read_text())
        trashed = list((self.vault / "98 Trash").rglob("01 Shared rules.md"))
        self.assertEqual(len(trashed), 1)
        self.assertEqual(trashed[0].read_text(), "# Mine\n")
        self.assertIn("Purge date", (trashed[0].parent / "README.txt").read_text())

    def test_heading_notes_in_brackets_do_not_count(self):
        t = self.rules.read_text().replace("## Bridge", "## Bridge (mother rule, owner 2026-11-30)")
        self.rules.write_text(t)
        self.assertEqual(self.status()["rules"]["status"], "ok")

    def test_existing_tool_file_gets_pointer_only_with_fix(self):
        f = self.home / ".claude/CLAUDE.md"
        f.write_text("my settings\n")
        self.assertEqual(self.status()["llm-wiring"]["status"], "differs")
        call("apply", *self.v, "llm-wiring", home=self.home)
        self.assertEqual(f.read_text(), "my settings\n")
        call("apply", *self.v, "llm-wiring", "--fix", home=self.home)
        t = f.read_text()
        self.assertTrue(t.startswith("my settings\n") and "second-brain:start" in t)

    def test_project_without_state_block_flagged(self):
        p = self.vault / "Projects/02 Other"
        p.mkdir(parents=True)
        (p / "00 Start here.md").write_text("# Other\n")
        st = self.status()["projects"]
        self.assertEqual(st["status"], "differs")  # differs outranks missing
        self.assertTrue(any("02 Other" in d for d in st["details"]))


class Commands(Base):
    def test_explain_toggle_and_guide(self):
        self.init()
        rc, out = call("guide", *self.v, "github", home=self.home)
        self.assertIn("### Why", out)
        self.assertIn("gh repo create", out)
        call("explain", *self.v, "off", home=self.home)
        rc, out = call("guide", *self.v, "github", home=self.home)
        self.assertNotIn("### Why", out)
        self.assertIn("gh repo create", out)
        self.assertNotIn("{{", out)

    def test_every_step_has_a_guide(self):
        self.init()
        for s in bs.STEPS:
            rc, out = call("guide", *self.v, s.id, home=self.home)
            self.assertIn("### Do", out, s.id)

    def test_trash_report_never_deletes(self):
        self.init()
        old = self.vault / "98 Trash/2020-01-01"
        old.mkdir(parents=True)
        (old / "x.md").write_text("x")
        rc, out = call("trash", *self.v, home=self.home)
        self.assertIn("2020-01-01", out)
        self.assertTrue((old / "x.md").exists())

    def test_macos_jobs_use_app_wrapper_for_documents(self):
        self.vault = self.home / "Documents" / "Vault"
        self.v = ["--vault", str(self.vault)]
        self.init()
        rc, out = call("apply", *self.v, "sync-job", "--dry-run", home=self.home, osn="macos")
        self.assertIn("VaultSync.app", out)
        self.assertIn("LaunchAgents/com.secondbrain.vault-sync.plist", out)

    def test_windows_prints_schtasks(self):
        self.init()
        rc, out = call("apply", *self.v, "sync-job", "--dry-run", home=self.home, osn="windows")
        self.assertIn("schtasks /Create", out)


class SkillsSyncJob(Base):
    """The hourly skills-sync job: installed with shared-skills, checked, logged, never destructive."""

    def setUp(self):
        super().setUp()
        self.init()
        self.repo = self.root / "skills"
        (self.repo / "tools").mkdir(parents=True)
        (self.repo / "tools" / "sync_skills.py").write_text("print('new demo')\n")
        self.cfg = ["--set", "skills.local_path=" + str(self.repo)]

    def init(self):
        call("init", *self.v, "--set", "skills.local_path=" + str(self.root / "skills"), home=self.home)

    def test_apply_schedules_hourly_cron(self):
        rc, out = call("apply", *self.v, "shared-skills", "--dry-run", home=self.home)
        self.assertIn("skills-sync", out)
        self.assertIn("# second-brain:skills-sync", out)
        self.assertEqual(bs.DEFAULTS["jobs"]["skills_sync_minutes"], 60)

    def test_macos_plist_runs_hourly_without_app_wrapper(self):
        self.vault = self.home / "Documents" / "Vault"
        self.v = ["--vault", str(self.vault)]
        self.init()
        rc, out = call("apply", *self.v, "shared-skills", "--dry-run", home=self.home, osn="macos")
        self.assertIn("com.secondbrain.skills-sync.plist", out)
        self.assertNotIn("SkillsSync.app", out)

    def test_script_renders_and_never_deletes(self):
        ctx = bs.Ctx(self.vault, self.home, bs.merge(bs.DEFAULTS, {"skills": {"local_path": str(self.repo)}}), "linux")
        text = ctx.render((bs.ASSETS / "automations" / "skills-sync.sh").read_text())
        self.assertNotIn("{{", text)
        self.assertIn("--ff-only", text)
        self.assertIn("--no-fetch", text)
        for bad in ("--adopt", "--yes", "rm -", "git reset", "git clean"):
            self.assertNotIn(bad, text)

    def _run_script(self, repo, logs):
        ctx = bs.Ctx(self.vault, self.home, bs.merge(bs.DEFAULTS, {
            "skills": {"local_path": str(repo)}, "jobs": {"log_dir": str(logs)}}), "linux")
        sh = self.root / "skills-sync.sh"
        sh.write_text(ctx.render((bs.ASSETS / "automations" / "skills-sync.sh").read_text()))
        return subprocess.run(["sh", str(sh)], capture_output=True, text=True).returncode

    def test_script_success_writes_last_and_log(self):
        remote = self.root / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
        work = self.root / "work"
        subprocess.run(["git", "clone", "-q", str(remote), str(work)], check=True, capture_output=True)
        (work / "tools").mkdir()
        (work / "tools" / "sync_skills.py").write_text("print('new demo')\n")
        g = ["git", "-C", str(work), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(g + ["add", "-A"], check=True)
        subprocess.run(g + ["commit", "-qm", "x"], check=True)
        subprocess.run(g + ["push", "-q", "origin", "HEAD"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(work), "branch", "--set-upstream-to=origin/" +
                        subprocess.run(["git", "-C", str(work), "branch", "--show-current"], capture_output=True, text=True).stdout.strip()],
                       capture_output=True)
        logs = self.root / "logs"
        self.assertEqual(self._run_script(work, logs), 0)
        self.assertTrue((logs / "skills-sync-last.txt").exists())
        self.assertIn("new demo", (logs / "skills-sync.log").read_text())

    def test_script_pull_failure_still_syncs_and_fails(self):
        logs = self.root / "logs"
        repo = self.root / "offline"
        (repo / "tools").mkdir(parents=True)
        (repo / "tools" / "sync_skills.py").write_text("import sys; print('args', sys.argv[1:])\n")
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        self.assertEqual(self._run_script(repo, logs), 1)
        log = (logs / "skills-sync.log").read_text()
        self.assertIn("args ['--no-fetch']", log)
        self.assertFalse((logs / "skills-sync-last.txt").exists())

    def test_check_flags_stale_job(self):
        rc, out = call("check", *self.v, home=self.home)
        self.assertIn("shared-skills", out)
        self.assertIn("skills-sync", out)


class HealthCheckSkills(unittest.TestCase):
    def setUp(self):
        import importlib.util
        ctx = bs.Ctx(Path("/v"), Path("/h"), bs.merge(bs.DEFAULTS, {}), "linux")
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        src = ctx.render((bs.ASSETS / "automations" / "health_check.py").read_text())
        mod = self.dir / "hc_mod.py"
        mod.write_text(src)
        spec = importlib.util.spec_from_file_location("hc_mod", mod)
        self.hc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.hc)
        self.logs = self.dir / "logs"
        self.logs.mkdir()
        import datetime
        self.now = datetime.datetime.now(datetime.timezone.utc)
        self.fmt = lambda mins: (self.now - datetime.timedelta(minutes=mins)).strftime("%Y-%m-%dT%H:%M:%SZ")

    def tearDown(self):
        self.tmp.cleanup()

    def test_silent_when_job_not_installed(self):
        self.assertEqual(self.hc.skills_status(self.logs, self.now, 60), (None, []))

    def test_fresh_ok_lists_new_skills_from_last_run_only(self):
        (self.logs / "skills-sync-last.txt").write_text(self.fmt(10))
        (self.logs / "skills-sync.log").write_text(
            "2026-01-01T00:00:00Z run start\nnew old-one\n2026-01-01T01:00:00Z run start\nnew a\nnew b shelf=x\nremoved c\n")
        self.assertEqual(self.hc.skills_status(self.logs, self.now, 60), (None, ["a", "b"]))

    def test_stale_after_three_intervals(self):
        (self.logs / "skills-sync.log").write_text("x run start\n")
        (self.logs / "skills-sync-last.txt").write_text(self.fmt(179))
        self.assertIsNone(self.hc.skills_status(self.logs, self.now, 60)[0])
        (self.logs / "skills-sync-last.txt").write_text(self.fmt(181))
        self.assertIn("last success", self.hc.skills_status(self.logs, self.now, 60)[0])

    def test_check_reports_new_skills(self):
        (self.logs / "skills-sync-last.txt").write_text(self.fmt(1))
        (self.logs / "skills-sync.log").write_text("x run start\nnew a\nnew b\n")
        (self.logs / "vault-sync-last.txt").write_text(self.fmt(1))
        problems = self.hc.check(self.dir / "vault", self.logs, 0, self.now)
        self.assertIn("new skills: a, b", problems)


class PublicSafety(unittest.TestCase):
    """The skill lives in a public repo: no personal names, paths, emails or private repo names."""
    BANNED = re.compile(r"javali|juan|frias|/Users/|@gmail|Madrid|finance.bot|Hostinger|kdbx-name", re.I)
    ALLOWED = {"README.md"}  # names the public repo it is downloaded from

    def test_no_personal_data(self):
        hits = []
        for p in SKILL.rglob("*"):
            if p.is_file() and p.suffix != ".pyc" and p.name not in self.ALLOWED and "tests" not in p.parts:
                for n, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                    if self.BANNED.search(line):
                        hits.append("%s:%d" % (p.relative_to(SKILL), n))
        self.assertEqual(hits, [])

    def test_templates_have_no_unknown_tokens(self):
        known = set(bs.Ctx(Path("/v"), Path("/h"), bs.merge(bs.DEFAULTS, {}), "linux").tokens()) | {
            "label", "args", "seconds", "log"}
        for p in (SKILL / "assets").rglob("*"):
            if p.is_file():
                for tok in re.findall(r"\{\{(\w+)\}\}", p.read_text(encoding="utf-8")):
                    self.assertIn(tok, known, "%s uses {{%s}}" % (p.name, tok))


if __name__ == "__main__":
    unittest.main()


class Numbering(Base):
    """Vaults made before numbering v1 keep working: old names are reported, never duplicated, and renamable."""

    def make_old_vault(self):
        self.init()
        call("apply", *self.v, home=self.home)
        brain = self.vault / "Alex's Brain"
        pairs = [(o.replace("__BRAIN__", "Alex's Brain"), n.replace("__BRAIN__", "Alex's Brain"))
                 for o, n in bs.legacy_pairs()]
        for old, new in reversed(pairs):  # undo: new -> old (folder last-in, first-out)
            if (self.vault / new).exists():
                (self.vault / old).parent.mkdir(parents=True, exist_ok=True)
                (self.vault / new).rename(self.vault / old)
        (brain / OLD["rules"]).write_text(
            "# Shared rules\nSee [x](../04%20Knowledge/" + OLD["link"] + ") and `06 Bridge/" + OLD["log"] + "`.\n")
        return brain

    def test_old_names_flagged_not_recreated(self):
        brain = self.make_old_vault()
        self.assertTrue((brain / OLD["claude"]).exists())
        st = self.status()
        self.assertEqual(st["rules"]["status"], "differs")
        self.assertIn("old name", " ".join(st["rules"]["details"]))
        call("apply", *self.v, home=self.home)
        self.assertFalse((brain / NEW["rules"]).exists())
        self.assertFalse((brain / NEW["claude"]).exists())

    def test_rename_layout_renames_and_rewrites_links(self):
        import rename_layout as rl
        brain = self.make_old_vault()
        m = str(SKILL / "assets/layout/numbering-v1.json")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rl.main(["--vault", str(self.vault), "--map", m, "--brain", "Alex's Brain"]), 0)
            self.assertTrue((brain / OLD["rules"]).exists())  # dry run changed nothing
            self.assertEqual(rl.main(["--vault", str(self.vault), "--map", m, "--brain", "Alex's Brain", "--apply"]), 0)
        t = (brain / NEW["rules"]).read_text()
        self.assertIn("../04%20Knowledge/" + NEW["link"], t)
        self.assertIn("`06 Bridge/" + NEW["log"] + "`", t)
        self.assertTrue((brain / NEW["claude"]).exists())
        self.assertFalse((brain / "01 LLM Rules" / OLD["claude"].split("/")[1]).exists())
        st = self.status()
        self.assertNotIn("old name", " ".join(st["rules"]["details"]))  # only the stub's missing headings remain
        self.assertEqual(st["knowledge"]["status"], "ok")

    def test_rewrite_is_idempotent_and_respects_boundaries(self):
        import rename_layout as rl
        old, new = "Change" + " log.md", "03 Change" + " log.md"
        pat, table = rl.build_pattern(rl.tails("B/06 Bridge/" + old, "B/06 Bridge/" + new))
        s = "`%s` · %s.bak · My%s · %s" % (new, old, old, old)
        out = pat.sub(lambda m: table[m.group(0)], s)
        self.assertEqual(out, "`%s` · %s.bak · My%s · %s" % (new, old, old, new))
        w = "[[B/06 Bridge/Change" + " log|log]] [[Change" + " log#top]] Change" + " log rules"
        self.assertEqual(pat.sub(lambda m: table[m.group(0)], w),
                         "[[B/06 Bridge/03 Change log|log]] [[03 Change log#top]] Change" + " log rules")

    def test_move_deeper_and_foreign_paths_are_left_alone(self):
        import rename_layout as rl
        tr = "05 task" + "-router [X]"
        pat, table = rl.build_pattern(rl.tails("P/03 F/" + tr, "P/03 F/95 Archive/" + tr))
        s = "`%s` · P/03 F/%s · P/03 F/95 Archive/%s" % (tr, tr, tr)
        out = s
        for _ in range(4):
            out = pat.sub(lambda m: rl._swap(m, table), out)
        self.assertEqual(out, "`95 Archive/%s` · P/03 F/95 Archive/%s · P/03 F/95 Archive/%s" % (tr, tr, tr))
        core = "Core" + " rules.md"
        pat, table = rl.build_pattern(rl.tails("P/03 Drafts/" + core, "P/03 Drafts/01 " + core))
        s = "`%s` -> `B/01 LLM Rules/%s` · [x](../%s)" % (core, core, core)
        self.assertEqual(pat.sub(lambda m: rl._swap(m, table), s),
                         "`01 %s` -> `B/01 LLM Rules/%s` · [x](../01 %s)" % (core, core, core))


# Built from pieces so a rename run over this repo cannot rewrite the old names under test.
_S = "Shared" + " rules.md"
OLD = {"rules": "01 LLM Rules/" + _S, "claude": "01 LLM Rules/" + "CLAUDE/Claude" + " rules.md",
       "link": "Playbooks/" + "Restore%20from%20backup.md", "log": "Change" + " log.md"}
NEW = {"rules": "01 LLM Rules/01 " + _S, "claude": "01 LLM Rules/07 Claude" + " rules.md",
       "link": "06%20Playbooks/01%20Restore%20from%20backup.md", "log": "03 Change" + " log.md"}


class Delegations(Base):
    def test_manual_by_default_then_init_sets_ok(self):
        self.init()
        self.assertEqual(self.status()["delegations"]["status"], "manual")
        call("init", *self.v, "--set", "delegations.default=create-repos,rename-files", home=self.home)
        self.assertEqual(self.status()["delegations"]["status"], "missing")
        call("apply", "delegations", *self.v, home=self.home)
        st = self.status()["delegations"]
        self.assertEqual(st["status"], "ok")
        cfg = json.loads((self.vault / ".second-brain/config.json").read_text())
        self.assertEqual(cfg["delegations"]["default"], ["create-repos", "rename-files"])
        self.assertTrue(cfg["delegations"]["asked"])

    def test_unknown_id_is_manual(self):
        self.init("--set", "delegations.default=nuke-everything")
        self.assertEqual(self.status()["delegations"]["status"], "manual")

    def test_apply_writes_block_once_and_never_overwrites(self):
        self.init("--set", "delegations.default=rename-repos")
        rc, out = call("apply", "delegations", *self.v, home=self.home)
        f = self.vault / "Projects/01 Second Brain/00 Start here.md"
        text = f.read_text()
        self.assertIn("## Delegations", text)
        self.assertIn("- [x] Merge my own PRs when checks pass (always on, section 1)", text)
        self.assertIn("- [x] Rename repositories (rename-repos)", text)
        self.assertIn("Unticked items stay ask-first. Always-on items come from section 1.", text)
        self.assertIn("by the setup assistant", text)
        self.assertIn("- [ ] Create repositories (private) (create-repos)", text)
        f.write_text(text + "\nmy edit\n")
        call("apply", "delegations", "--fix", "--replace", *self.v, home=self.home)
        self.assertEqual(f.read_text(), text + "\nmy edit\n")
        self.assertEqual(f.read_text().count("## Delegations"), 1)

    def test_existing_start_without_block_differs_with_proposal(self):
        self.init("--set", "delegations.default=create-repos")
        f = self.vault / "Projects/01 Second Brain/00 Start here.md"
        f.parent.mkdir(parents=True)
        f.write_text("# Mine\n")
        self.assertEqual(self.status()["delegations"]["status"], "differs")
        call("apply", "delegations", "--fix", *self.v, home=self.home)
        self.assertEqual(f.read_text(), "# Mine\n")
        props = list((self.vault / "Alex's Brain/05 Inbox/setup proposals").rglob("00 Start here.md"))
        self.assertEqual(len(props), 1)
        self.assertIn("## Delegations", props[0].read_text())

    def test_guide_lists_every_menu_id(self):
        self.init()
        rc, out = call("guide", "delegations", *self.v, home=self.home)
        for i in bs.DELEGATION_IDS:
            self.assertIn("`%s`" % i, out)
        self.assertNotIn("`merge-own-prs`", out)
        self.assertIn("always on, section 1", out)

    def cfg(self):
        return json.loads((self.vault / ".second-brain/config.json").read_text())

    def test_default_empty_and_other_alone_not_asked(self):
        self.init("--set", "delegations.other=only this")
        c = self.cfg()["delegations"]
        self.assertFalse(c.get("asked"))
        self.assertEqual(self.status()["delegations"]["status"], "manual")
        self.assertEqual(bs.DEFAULTS["delegations"]["default"], [])

    def test_none_means_nothing_extra_and_asked(self):
        self.init("--set", "delegations.default=none")
        c = self.cfg()["delegations"]
        self.assertEqual(c["default"], [])
        self.assertTrue(c["asked"])

    def test_check_missing_then_ok_then_differs_on_id_change(self):
        self.init("--set", "delegations.default=create-repos")
        self.assertEqual(self.status()["delegations"]["status"], "missing")
        call("apply", "delegations", *self.v, home=self.home)
        self.assertEqual(self.status()["delegations"]["status"], "ok")
        call("init", *self.v, "--set", "delegations.default=create-repos,rename-repos", home=self.home)
        self.assertEqual(self.status()["delegations"]["status"], "differs")

    def test_legacy_merge_own_prs_ignored(self):
        self.init("--set", "delegations.default=merge-own-prs,create-repos")
        call("apply", "delegations", *self.v, home=self.home)
        f = self.vault / "Projects/01 Second Brain/00 Start here.md"
        self.assertNotIn("(merge-own-prs)", f.read_text())
        self.assertEqual(self.status()["delegations"]["status"], "ok")

    def test_replace_updates_block_and_trashes_copy(self):
        self.init("--set", "delegations.default=create-repos")
        call("apply", "delegations", *self.v, home=self.home)
        f = self.vault / "Projects/01 Second Brain/00 Start here.md"
        f.write_text(f.read_text() + "\n## Mine\nkeep me\n")
        call("init", *self.v, "--set", "delegations.default=rename-repos", home=self.home)
        call("apply", "delegations", "--replace", *self.v, home=self.home)
        t = f.read_text()
        self.assertIn("- [x] Rename repositories (rename-repos)", t)
        self.assertIn("- [ ] Create repositories (private) (create-repos)", t)
        self.assertIn("keep me", t)
        self.assertEqual(t.count("## Delegations"), 1)
        self.assertTrue(list(self.vault.rglob("98 Archive*/**/00 Start here.md")) or
                        [p for p in self.vault.rglob("00 Start here.md") if "rash" in str(p)])
        self.assertEqual(self.status()["delegations"]["status"], "ok")

    def test_new_project_template_has_block(self):
        self.init()
        call("apply", "projects", *self.v, home=self.home)
        self.assertIn("## Delegations", (self.vault / "Projects/01 Second Brain/00 Start here.md").read_text())

    def test_new_project_gets_status_log(self):
        self.init()
        call("apply", "projects", *self.v, home=self.home)
        log = self.vault / "Projects/01 Second Brain/92 Status log"
        for f in ("00 Start here.md", "01 Board.md", "02 Log.md"):
            self.assertTrue((log / f).exists(), f)
        scope = (self.vault / "Projects/01 Second Brain/94 Scope.md").read_text()
        for h in ("summary:", "## Can do", "## Can't do", "## Hand off to"):
            self.assertIn(h, scope)
        board = (log / "01 Board.md").read_text()
        self.assertIn("# Board · 01 Second Brain", board)
        self.assertNotIn("<project>", board)
        self.assertEqual(self.status()["projects"]["status"], "ok")
        (log / "01 Board.md").unlink()
        self.assertEqual(self.status()["projects"]["status"], "missing")


class Learning(Base):
    def test_off_by_default_and_not_in_safe_default(self):
        self.init()
        self.assertEqual(self.status()["learning"]["status"], "off")
        self.assertNotIn("learning", bs.SAFE_DEFAULT)
        call("apply", *self.v, home=self.home)
        self.assertFalse((self.vault / "Alex's Brain" / "07 Learning").exists())

    def test_missing_then_apply_then_ok(self):
        self.init("--set", "learning.enabled=true")
        call("apply", *self.v, home=self.home)  # safe default skips it
        self.assertEqual(self.status()["learning"]["status"], "missing")
        rc, _ = call("apply", "learning", *self.v, home=self.home)
        self.assertEqual(rc, 0)
        d = self.vault / "Alex's Brain" / "07 Learning"
        self.assertEqual(json.loads((d / "profile.json").read_text())["mode"], "explain")
        self.assertIn("learn.py mode explain", (d / "00 Start here.md").read_text())
        self.assertEqual(self.status()["learning"]["status"], "ok")

    def test_apply_never_overwrites(self):
        self.init("--set", "learning.enabled=true")
        d = self.vault / "Alex's Brain" / "07 Learning"
        d.mkdir(parents=True)
        (d / "profile.json").write_text('{"mode": "off", "mine": true}')
        (d / "00 Start here.md").write_text("my note")
        call("apply", "learning", *self.v, "--fix", home=self.home)
        self.assertEqual((d / "profile.json").read_text(), '{"mode": "off", "mine": true}')
        self.assertEqual((d / "00 Start here.md").read_text(), "my note")

    def test_numbering_off_uses_plain_folder(self):
        self.init("--set", "learning.enabled=true", "--set", "organization.numbering=false")
        call("apply", "learning", *self.v, home=self.home)
        self.assertTrue((self.vault / "Alex's Brain" / "Learning" / "profile.json").exists())
        self.assertFalse((self.vault / "Alex's Brain" / "07 Learning").exists())


class OptionalApps(Base):
    """cli-hub and tracker: off by default, never overwrite, macOS only for the app."""

    def fake_tracker(self):
        d = self.root / "tracker"
        (d / "sync").mkdir(parents=True)
        (d / "sync" / "validate.py").write_text(
            "import json,sys\nfor f in sys.argv[1:]:\n    json.load(open(f))\n    print('PASS ' + f)\n")
        (d / "sync" / "build_index.py").write_text(
            "import sys\nopen(sys.argv[2], 'w').write('{}')\nprint('built')\n")
        return d

    def projects(self):
        for n in ("01 Alpha", "02 Beta", "98 Old"):
            (self.vault / "Projects" / n).mkdir(parents=True)

    def test_off_by_default_and_not_in_safe_default(self):
        self.init()
        st = self.status()
        self.assertEqual(st["cli-hub"]["status"], "off")
        self.assertEqual(st["tracker"]["status"], "off")
        for sid in ("cli-hub", "tracker"):
            self.assertNotIn(sid, bs.SAFE_DEFAULT)

    def test_cli_hub_off_outside_macos_and_checks_on_macos(self):
        self.init("--set", "cli_hub.enabled=true", "--set", "cli_hub.local_path=" + str(self.root / "hub"))
        rc, out = call("check", *self.v, "--json", home=self.home, osn="linux")
        s = {x["id"]: x for x in json.loads(out)["steps"]}["cli-hub"]
        self.assertEqual((s["status"], s["details"]), ("off", ["macOS only"]))

        def mac():
            rc, out = call("check", *self.v, "--json", home=self.home, osn="macos")
            return {x["id"]: x for x in json.loads(out)["steps"]}["cli-hub"]["status"]
        self.assertEqual(mac(), "manual")  # repo not cloned
        (self.root / "hub").mkdir()
        (self.root / "hub" / "Package.swift").write_text("// swift")
        self.assertEqual(mac(), "missing")  # not built
        (self.home / "Applications" / "CLI Hub.app").mkdir(parents=True)
        self.assertEqual(mac(), "ok")

    def test_cli_hub_apply_prints_build_commands_and_runs_nothing(self):
        hub = self.root / "hub"
        hub.mkdir()
        (hub / "Package.swift").write_text("// swift")
        self.init("--set", "cli_hub.enabled=true", "--set", "cli_hub.local_path=" + str(hub))
        import unittest.mock as um
        with um.patch.object(bs.shutil, "which", return_value="/usr/bin/swift"):
            rc, out = call("apply", "cli-hub", *self.v, home=self.home, osn="macos")
        self.assertIn("swift build", out)
        self.assertIn("scripts/build-app.sh", out)
        self.assertIn("NOT RUN", out)
        self.assertFalse((hub / "build").exists())

    def test_tracker_differs_when_a_project_lacks_the_checklist(self):
        t = self.fake_tracker()
        self.init("--set", "tracker.enabled=true", "--set", "tracker.local_path=" + str(t),
                  "--set", "tracker.output=" + str(self.root / "out" / "tracker-data.json"))
        call("apply", *self.v, home=self.home)
        self.projects()
        st = self.status()["tracker"]
        self.assertEqual(st["status"], "differs")
        self.assertIn("01 Alpha", st["details"][0])
        self.assertIn("02 Beta", st["details"][0])
        self.assertNotIn("98 Old", st["details"][0])

    def test_tracker_apply_writes_checklists_never_overwrites_and_builds(self):
        t = self.fake_tracker()
        out = self.root / "out" / "tracker-data.json"
        self.init("--set", "tracker.enabled=true", "--set", "tracker.local_path=" + str(t),
                  "--set", "tracker.output=" + str(out))
        call("apply", *self.v, home=self.home)
        self.projects()
        mine = self.vault / "Projects" / "01 Alpha" / "Tracker checklist.json"
        mine.write_text('{"mine": true}')
        rc, _ = call("apply", "tracker", *self.v, home=self.home)
        self.assertEqual(rc, 0)
        self.assertEqual(mine.read_text(), '{"mine": true}')
        doc = json.loads((self.vault / "Projects" / "02 Beta" / "Tracker checklist.json").read_text())
        self.assertEqual(doc["name"], "Beta")
        self.assertRegex(doc["started"], r"^\d{4}-\d\d-\d\d$")
        self.assertFalse((self.vault / "Projects" / "98 Old" / "Tracker checklist.json").exists())
        self.assertTrue(out.exists())

    def test_tracker_check_never_runs_cloned_code(self):
        t = self.fake_tracker()
        marker = self.root / "ran.txt"
        (t / "sync" / "validate.py").write_text("open(%r, 'w').write('x')\n" % str(marker))
        (t / "sync" / "build_index.py").write_text("open(%r, 'w').write('x')\n" % str(marker))
        self.init("--set", "tracker.enabled=true", "--set", "tracker.local_path=" + str(t))
        call("apply", *self.v, home=self.home)
        self.projects()
        for d in bs.tracker_projects(bs.Ctx(self.vault, self.home, bs.load_cfg(self.vault)[0], "linux")):
            (d / "Tracker checklist.json").write_text("{}")
        self.assertEqual(self.status()["tracker"]["status"], "ok")
        self.assertFalse(marker.exists())
        (self.vault / "Projects" / "02 Beta" / "Tracker checklist.json").write_text("{nope")
        st = self.status()["tracker"]
        self.assertEqual(st["status"], "differs")
        self.assertIn("not valid JSON", st["details"][0])
        self.assertFalse(marker.exists())

    def test_tracker_apply_runs_validate_and_reports_failure(self):
        t = self.fake_tracker()
        (t / "sync" / "validate.py").write_text("import sys\nprint('FAIL x')\nsys.exit(1)\n")
        self.init("--set", "tracker.enabled=true", "--set", "tracker.local_path=" + str(t),
                  "--set", "tracker.output=" + str(self.root / "out" / "d.json"))
        call("apply", *self.v, home=self.home)
        self.projects()
        rc, out = call("apply", "tracker", *self.v, home=self.home)
        self.assertEqual(rc, 1)
        self.assertIn("FAILED validate.py", out)
        self.assertFalse((self.root / "out" / "d.json").exists())

    def test_clone_failure_is_reported_and_exits_nonzero(self):
        bad = str(self.root / "no-such-repo")
        self.init("--set", "tracker.enabled=true", "--set", "tracker.repo_url=" + bad,
                  "--set", "tracker.local_path=" + str(self.root / "t2"),
                  "--set", "cli_hub.enabled=true", "--set", "cli_hub.repo_url=" + bad,
                  "--set", "cli_hub.local_path=" + str(self.root / "h2"))
        call("apply", *self.v, home=self.home)
        self.projects()
        rc, out = call("apply", "tracker", *self.v, home=self.home)
        self.assertEqual(rc, 1)
        self.assertIn("FAILED git clone", out)
        rc, out = call("apply", "cli-hub", *self.v, home=self.home, osn="macos")
        self.assertEqual(rc, 1)
        self.assertIn("FAILED git clone", out)

    def test_dry_run_wording_before_clone(self):
        self.init("--set", "tracker.enabled=true", "--set", "tracker.repo_url=https://example.com/x/y",
                  "--set", "tracker.local_path=" + str(self.root / "t3"),
                  "--set", "cli_hub.enabled=true", "--set", "cli_hub.repo_url=https://example.com/x/z",
                  "--set", "cli_hub.local_path=" + str(self.root / "h3"))
        rc, out = call("apply", "tracker", "cli-hub", "--dry-run", *self.v, home=self.home, osn="macos")
        self.assertEqual(rc, 0)
        self.assertNotIn("tracker code not found", out)
        self.assertNotIn("would no Package.swift", out)
        self.assertNotIn("would NOTE", out)
        self.assertFalse((self.root / "t3").exists())

    def test_tracker_apply_stops_when_projects_folder_differs(self):
        t = self.fake_tracker()
        out = self.root / "out" / "d.json"
        self.init("--set", "tracker.enabled=true", "--set", "tracker.local_path=" + str(t),
                  "--set", "tracker.output=" + str(out), "--set", "projects_folder=Work")
        (self.vault / "Projects" / "01 Alpha").mkdir(parents=True)
        rc, text = call("apply", "tracker", *self.v, home=self.home)
        self.assertIn("MANUAL", text)
        self.assertFalse((self.vault / "Projects" / "01 Alpha" / "Tracker checklist.json").exists())
        self.assertFalse(out.exists())

    def test_viewer_instructions_bind_localhost_and_have_windows_line(self):
        t = self.fake_tracker()
        self.init("--set", "tracker.enabled=true", "--set", "tracker.local_path=" + str(t),
                  "--set", "tracker.output=" + str(self.root / "out" / "d.json"))
        call("apply", *self.v, home=self.home)
        rc, out = call("apply", "tracker", *self.v, home=self.home)
        self.assertIn("http.server --bind 127.0.0.1 8000", out)
        self.assertIn("py -m http.server --bind 127.0.0.1 8000", out)
        self.assertIn("copy ", out)

    def test_cli_hub_missing_when_repo_url_set_but_not_cloned(self):
        self.init("--set", "cli_hub.enabled=true", "--set", "cli_hub.repo_url=https://example.com/x/z",
                  "--set", "cli_hub.local_path=" + str(self.root / "h4"))
        rc, out = call("check", *self.v, "--json", home=self.home, osn="macos")
        s = {x["id"]: x for x in json.loads(out)["steps"]}["cli-hub"]
        self.assertEqual(s["status"], "missing")

    def test_template_shape(self):
        doc = json.loads((SKILL / "assets" / "tracker" / "Tracker checklist.json").read_text())
        self.assertEqual(doc["phase"], "active")
        self.assertIsNone(doc["finished"])
        ids = [s["id"] for g in doc["groups"] for s in g["steps"]]
        self.assertEqual(len(ids), len(set(ids)))


class Organization(Base):
    def test_not_chosen_is_manual_and_writes_nothing(self):
        call("init", *self.v, "--set", "owner_name=Alex", "--set", "skills.enabled=false", home=self.home)
        self.assertEqual(self.status()["organization"]["status"], "manual")
        call("apply", "organization", *self.v, home=self.home)
        self.assertFalse(list(self.vault.rglob("*Organization rules.md")))

    def test_custom_scheme_is_written_and_numbering_off_gives_classic_names(self):
        call("init", *self.v, "--set", "owner_name=Alex", "--set", "brain_folder=Brain", "--set", "skills.enabled=false",
             "--set", "llms=claude-code", "--set", "organization.choice=custom",
             "--set", "organization.custom=Folders by area, no numbers, archive yearly",
             "--set", "organization.numbering=false", home=self.home)
        call("apply", *self.v, home=self.home)
        rules = self.vault / "Brain/01 LLM Rules"
        org = (rules / "Organization rules.md").read_text()
        self.assertIn("Folders by area, no numbers, archive yearly", org)
        self.assertIn("Custom", org)
        self.assertTrue((rules / "Shared rules.md").exists())
        self.assertTrue((rules / "CLAUDE/Claude rules.md").exists())
        self.assertFalse((rules / "01 Shared rules.md").exists())
        self.assertIn("(Organization%20rules.md)", (rules / "Shared rules.md").read_text())
        self.assertNotIn("10 Organization rules", (rules / "Shared rules.md").read_text())
        st = self.status()
        for sid in ["organization", "folders", "rules", "knowledge", "handoffs"]:
            self.assertEqual(st[sid]["status"], "ok", (sid, st[sid]))



class LauncherNameTest(unittest.TestCase):
    def test_readable_never_bash(self):
        self.assertEqual(bs.launcher_name("skills-sync"), "Second Brain Skills Sync")
        self.assertNotIn("bash", bs.launcher_name("vault-backup").lower())
