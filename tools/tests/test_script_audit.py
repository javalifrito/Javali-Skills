import contextlib
import io
import json
import plistlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import script_audit as sa  # noqa: E402

DOC = '#!/usr/bin/env python3\n"""Does a real job for the vault, documented here."""\nprint(1)\n'


def put(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
        p.write_bytes(text)
    else:
        p.write_text(text, encoding="utf-8")
    return p


class AuditTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.vault, self.repo, self.hub, self.la = d / "vault", d / "repo", d / "hub", d / "LaunchAgents"
        for x in (self.vault, self.repo, self.hub, self.la):
            x.mkdir()
        put(self.vault, "A/01 job/job.py", DOC + "#job\n")
        put(self.vault, "A/01 job/script.json", json.dumps({"id": "S01", "name": "job", "command": "job.py",
                                                             "status": "live"}))
        put(self.vault, "Machine/02 External scripts.json", json.dumps([
            {"id": "S02", "name": "tool.py", "command": "tool.py", "where": "javali-skills/tools/", "status": "live"},
            {"id": "S03", "name": "gone.py", "command": "gone.py", "where": "javali-skills/tools/", "status": "live"},
            {"id": "S04", "name": "wip", "command": "wip", "status": "building", "status_note": "since 2026-11-01"},
            {"id": "S05", "name": "old.py", "command": "old.py", "where": "javali-skills/tools/", "status": "retired"}]))
        put(self.repo, "tools/tool.py", DOC + "#tool\n")
        put(self.repo, "tools/tests/test_tool.py", "x = 1\n")
        put(self.repo, "skills/sk/SKILL.md", "---\nname: sk\n---\nRun scripts/helper.py\n")
        put(self.repo, "skills/sk/scripts/helper.py", DOC + "#helper\n")

    def tearDown(self):
        self.tmp.cleanup()

    def run_audit(self, *extra):
        out = Path(self.tmp.name) / "report.md"
        buf = io.StringIO()
        argv = ["--vault", str(self.vault), "--root", "javali-skills=%s" % self.repo, "--launchd", str(self.la),
                "--hub", str(self.hub), "--out", str(out), "--json", "--today", "2026-12-09"] + list(extra)
        with contextlib.redirect_stdout(buf):
            code = sa.main(argv)
        return code, json.loads(buf.getvalue()), out

    def flags(self, res, path_part):
        return [f for i in res["flagged"] if path_part in i["path"] for f in i["flags"]]

    def test_clean_items_pass(self):
        code, res, out = self.run_audit()
        self.assertEqual(self.flags(res, "job.py"), [])
        self.assertEqual(self.flags(res, "tools/tool.py"), [])
        self.assertEqual(self.flags(res, "helper.py"), [], "named in its SKILL.md counts as documented")
        self.assertTrue(out.is_file())
        self.assertIn("Review queue", out.read_text())

    def test_register_rows(self):
        _, res, _ = self.run_audit()
        self.assertIn("MISSING-FILE", self.flags(res, "S03 gone.py"))
        self.assertIn("STUCK", self.flags(res, "S04 wip"))
        self.assertEqual(self.flags(res, "S05"), [], "retired rows are not checked")

    def test_unregistered_nodoc_conflict(self):
        put(self.repo, "tools/stray.sh", "echo hi\n")
        put(self.vault, "B/job 2.py", DOC)
        code, res, _ = self.run_audit()
        self.assertEqual(code, 1)
        self.assertEqual(sorted(self.flags(res, "stray.sh")), ["NO-DOC", "UNREGISTERED"])
        self.assertIn("CONFLICT-COPY", self.flags(res, "job 2.py"))

    def test_copies_grouped_per_folder_pair(self):
        put(self.vault, "C/x/a.py", DOC + "#a\n")
        put(self.vault, "C/y/a.py", DOC + "#a\n")
        put(self.vault, "C/x/b.py", DOC + "#b\n")
        put(self.vault, "C/y/b.py", DOC + "#b2\n")
        _, res, _ = self.run_audit()
        groups = [i for i in res["flagged"] if i["kind"] == "copies"]
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["files"], ["a.py", "b.py"])
        self.assertEqual(groups[0]["flags"], ["DUPLICATE", "SAME-NAME"])

    def test_ignore_list(self):
        put(self.repo, "tools/stray.sh", "echo hi\n")
        put(self.repo, "tools/other.sh", "echo ho\n")
        ign = put(Path(self.tmp.name), "ignore.txt", "# accepted\njavali-skills/tools/stray.sh  # by design\n"
                                                    "javali-skills/tools/other.sh NO-DOC # tiny\n")
        _, res, out = self.run_audit("--ignore", str(ign))
        self.assertEqual(self.flags(res, "stray.sh"), [])
        self.assertEqual(self.flags(res, "other.sh"), ["UNREGISTERED"])
        self.assertEqual(res["accepted"], 3)
        self.assertIn("accepted in the ignore list: 3", out.read_text())

    def test_launchd_bare_and_named(self):
        bare = {"Label": "com.javali.thing", "ProgramArguments": ["/bin/bash", "-c", "x"]}
        named = {"Label": "com.javali.ok", "ProgramArguments": ["/bin/ls"], "StandardErrorPath": "/tmp/x.log"}
        other = {"Label": "com.google.update", "ProgramArguments": ["/bin/bash"]}
        for n, d in (("a", bare), ("b", named), ("c", other)):
            put(self.la, n + ".plist", plistlib.dumps(d))
        _, res, _ = self.run_audit()
        self.assertEqual(sorted(self.flags(res, "a.plist")), ["BARE-LAUNCHER", "NO-LOG"])
        self.assertEqual(self.flags(res, "b.plist"), [])
        self.assertEqual(self.flags(res, "c.plist"), [], "only our own jobs are checked")

    def test_local_only_skills(self):
        put(self.hub, "mine/SKILL.md", "x")
        put(self.hub, "sk/SKILL.md", "x")
        (self.hub / "linked").symlink_to(self.repo / "skills/sk")
        _, res, _ = self.run_audit()
        local = [i["path"] for i in res["flagged"] if "LOCAL-ONLY" in i["flags"]]
        self.assertEqual([Path(p).name for p in local], ["mine"])

    def test_dry_run_writes_nothing_and_bad_root(self):
        out = Path(self.tmp.name) / "r.md"
        with contextlib.redirect_stdout(io.StringIO()):
            sa.main(["--vault", str(self.vault), "--root", "r=%s" % self.repo, "--launchd", str(self.la),
                     "--hub", str(self.hub), "--out", str(out), "--dry-run"])
        self.assertFalse(out.exists())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(sa.main(["--root", "r=/no/such/dir"]), 2)

    def test_header_doc(self):
        d = Path(self.tmp.name)
        self.assertTrue(sa.header_doc(put(d, "s.sh", "#!/bin/bash\n# Backs up the vault to Drive every hour.\n")))
        self.assertFalse(sa.header_doc(put(d, "t.sh", "#!/bin/bash\necho hi\n")))
        self.assertTrue(sa.header_doc(put(d, "c.gs", "/**\n * Gmail housekeeping, runs daily inside Gmail.\n */\n")))

    def test_header_register_id_counts_as_registered(self):
        put(self.vault, "D/Code.gs", "/**\n * Gmail housekeeping (Script register S01). Zero tokens.\n */\n")
        _, res, _ = self.run_audit()
        self.assertEqual(self.flags(res, "Code.gs"), [])


if __name__ == "__main__":
    unittest.main()
