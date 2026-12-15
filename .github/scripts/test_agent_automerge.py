import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agent_automerge as am  # noqa: E402

REPO = "javalifrito/javali-vault"


def pr(**kw):
    base = {"state": "open", "draft": False, "base": {"ref": "main"},
            "head": {"ref": "claude/x", "repo": {"full_name": REPO}, "sha": "abc"},
            "user": {"login": "javalifrito"}, "labels": []}
    base.update(kw)
    return base


def run(name="test", status="completed", conclusion="success"):
    return {"name": name, "status": status, "conclusion": conclusion}


class Eligible(unittest.TestCase):
    def ok(self, p):
        return am.eligible(p, REPO, "main", "javalifrito")[0]

    def test_agent_pr_is_eligible(self):
        self.assertTrue(self.ok(pr()))

    def test_refuses_everything_else(self):
        self.assertFalse(self.ok(pr(draft=True)))
        self.assertFalse(self.ok(pr(state="closed")))
        self.assertFalse(self.ok(pr(base={"ref": "dev"})))
        self.assertFalse(self.ok(pr(head={"ref": "claude/x", "repo": {"full_name": "evil/javali-vault"}})))
        self.assertFalse(self.ok(pr(head={"ref": "feature/x", "repo": {"full_name": REPO}})))
        self.assertFalse(self.ok(pr(user={"login": "someone"})))
        self.assertFalse(self.ok(pr(labels=[{"name": "Hold"}])))
        self.assertFalse(self.ok(pr(head={"ref": "claude/x", "repo": None})))


class Green(unittest.TestCase):
    def test_all_green(self):
        self.assertTrue(am.checks_green([run(), run("b", conclusion="skipped")], [run()], {"total_count": 0})[0])

    def test_no_checks_means_no_merge(self):
        self.assertFalse(am.checks_green([], [], {})[0])
        self.assertFalse(am.checks_green([run("automerge")], [], {})[0])

    def test_only_skipped_is_not_enough(self):
        self.assertFalse(am.checks_green([run(conclusion="skipped")], [], {})[0])

    def test_red_or_running_blocks(self):
        self.assertFalse(am.checks_green([run(), run("b", conclusion="failure")], [], {})[0])
        self.assertFalse(am.checks_green([run(), run("b", status="in_progress", conclusion=None)], [], {})[0])
        self.assertFalse(am.checks_green([run()], [run("ci", status="queued", conclusion=None)], {})[0])
        self.assertFalse(am.checks_green([run()], [run("ci", conclusion="cancelled")], {})[0])
        self.assertFalse(am.checks_green([run()], [], {"total_count": 1, "state": "pending"})[0])

    def test_own_runs_are_ignored(self):
        self.assertTrue(am.checks_green([run(), run("automerge", status="in_progress", conclusion=None)],
                                        [run("agent-automerge", status="in_progress", conclusion=None)], {})[0])


class Dispatch(unittest.TestCase):
    def test_prefix_rules(self):
        rules = "Javali's Brain/06 Bridge/09 Mac orders/inbox/ => mac-orders-watchdog.yml\nbad line\n"
        self.assertEqual(am.dispatch_targets(["Javali's Brain/06 Bridge/09 Mac orders/inbox/a.json"], rules),
                         ["mac-orders-watchdog.yml"])
        self.assertEqual(am.dispatch_targets(["README.md"], rules), [])
        self.assertEqual(am.dispatch_targets(["x"], ""), [])


if __name__ == "__main__":
    unittest.main()
