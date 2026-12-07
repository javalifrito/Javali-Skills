import contextlib
import datetime
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import skill_library as sl  # noqa: E402

TODAY = datetime.date.today()


def make_skill(folder: Path, name: str, desc: str = "Does a thing. More text.") -> None:
    d = folder / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text("---\nname: {}\ndescription: {}\n---\nbody\n".format(name, desc))


def entry(shelf="eng", added=None, not_for="Other use."):
    return {"shelf": shelf, "for": "Does a thing", "not_for": not_for,
            "added": (added or TODAY).isoformat()}


class LibraryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.roots = self.dir / "skills"
        make_skill(self.roots, "alpha")
        make_skill(self.roots, "beta")
        self.data = self.dir / "lib.json"
        self.index = self.dir / "INDEX.md"
        self.write_data({"alpha": entry(), "beta": entry()})

    def tearDown(self):
        self.tmp.cleanup()

    def write_data(self, skills, **extra):
        d = {"new_days": 14,
             "shelves": [{"id": "eng", "title": "Engineering", "about": "Code."},
                         {"id": "misc", "title": "Misc", "about": "Other."}],
             "source_defaults": {"pack": "misc"}, "skills": skills}
        d.update(extra)
        self.data.write_text(json.dumps(d))

    def cli(self, *argv, roots=None):
        cmd = list(argv) + ["--data", str(self.data), "--index", str(self.index)]
        if cmd[0] in ("build", "check"):
            cmd += ["--roots"] + (roots or [str(self.roots)])
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = sl.main(cmd)
        return code, buf.getvalue().splitlines()

    def test_build_layout_and_determinism(self):
        code, out = self.cli("build")
        self.assertEqual(code, 0)
        text = self.index.read_text()
        self.assertIn("Read this first. Pick a shelf, then a skill.", text)
        self.assertLess(text.index("## Shelves"), text.index("## Engineering"))
        self.assertIn("| `alpha` | Does a thing | Other use. | own |", text)
        self.assertIn("| Engineering | Code. | 2 |", text)
        self.cli("build")
        self.assertEqual(text, self.index.read_text())

    def test_dry_run_writes_nothing(self):
        code, out = self.cli("build", "--dry-run")
        self.assertEqual(code, 0)
        self.assertFalse(self.index.exists())

    def test_unknown_skill_auto_added(self):
        make_skill(self.roots, "gamma", "Fixes widgets quickly. Use when broken.")
        code, out = self.cli("build")
        self.assertIn("new gamma shelf=unsorted", out)
        e = json.loads(self.data.read_text())["skills"]["gamma"]
        self.assertEqual((e["for"], e["not_for"], e["added"]),
                         ("Fixes widgets quickly", "TODO", TODAY.isoformat()))

    def test_source_default_shelf(self):
        other = self.dir / "other"
        make_skill(other, "delta")
        code, out = self.cli("build", roots=[str(self.roots), "pack=" + str(other)])
        self.assertIn("new delta shelf=misc", out)
        self.assertIn("`delta`", self.index.read_text())

    def test_gone_detection(self):
        self.write_data({"alpha": entry(), "beta": entry(), "old": entry()})
        code, out = self.cli("build")
        self.assertIn("gone old", out)
        self.assertTrue(json.loads(self.data.read_text())["skills"]["old"]["gone"])
        self.assertNotIn("`old`", self.index.read_text())
        code, out = self.cli("build")
        self.assertNotIn("gone old", out)

    def test_check_ok_then_stale(self):
        self.cli("build")
        code, out = self.cli("check")
        self.assertEqual((code, out), (0, ["ok 2 skills, 2 shelves"]))
        self.index.write_text(self.index.read_text() + "\nedit\n")
        code, out = self.cli("check")
        self.assertEqual(code, 1)
        self.assertTrue(any("stale" in l for l in out))

    def test_check_todo_unsorted_unknown_shelf(self):
        self.write_data({"alpha": entry(not_for="TODO"), "beta": entry(shelf="nope")})
        self.cli("build")
        code, out = self.cli("check")
        self.assertEqual(code, 1)
        self.assertTrue(any("alpha still has TODO" in l for l in out))
        self.assertTrue(any("beta has unknown shelf nope" in l for l in out))
        self.write_data({"alpha": entry(), "beta": entry(shelf="unsorted")})
        self.cli("build")
        code, out = self.cli("check")
        self.assertTrue(any("beta is unsorted" in l for l in out))

    def test_check_missing_entry(self):
        self.cli("build")
        make_skill(self.roots, "gamma")
        code, out = self.cli("check")
        self.assertEqual(code, 1)
        self.assertTrue(any("missing entry for gamma" in l for l in out))

    def test_new_window(self):
        old = TODAY - datetime.timedelta(days=30)
        self.write_data({"alpha": entry(added=old), "beta": entry()})
        self.cli("build")
        new = self.index.read_text().split("## Shelves")[0]
        self.assertIn("`beta`", new)
        self.assertNotIn("`alpha`", new)
        # age does not make check fail: the New section is ignored
        code, _ = self.cli("check")
        self.assertEqual(code, 0)

    def test_new_none(self):
        old = TODAY - datetime.timedelta(days=30)
        self.write_data({"alpha": entry(added=old), "beta": entry(added=old)})
        self.cli("build")
        self.assertIn("\nnone\n", self.index.read_text())

    def test_hub_first_run_new_removed(self):
        self.cli("build")
        hub = self.dir / "hub"
        make_skill(hub, "alpha")
        state = self.dir / "state.json"
        code, out = self.cli("hub", "--hub", str(hub), "--state", str(state))
        self.assertEqual(out, ["first run 1 skills"])
        self.assertEqual((hub / "00-SKILLS-INDEX.md").read_text(), self.index.read_text())
        make_skill(hub, "beta")
        code, out = self.cli("hub", "--hub", str(hub), "--state", str(state))
        self.assertEqual(out, ["new beta"])
        (hub / "alpha" / "SKILL.md").unlink()
        (hub / "alpha").rmdir()
        code, out = self.cli("hub", "--hub", str(hub), "--state", str(state))
        self.assertEqual(out, ["removed alpha"])
        code, out = self.cli("hub", "--hub", str(hub), "--state", str(state))
        self.assertEqual(out, [])


if __name__ == "__main__":
    unittest.main()
