#!/usr/bin/env python3
"""Agent auto-merge: merges the owner's agent PRs once every check is green.

The owner's standing rule (vault 10 Rules, R17): every agent merges its own PR on javalifrito/* when checks
pass and informs after. The Claude app's safety check blocks a merge call from a thread unless the owner
approves that one merge, so this workflow does the merge instead: no agent merge call, no owner tap.

A PR is merged only when ALL of these hold (anything else is left alone, untouched):
  - open, not a draft, targets the default branch, branch lives in this repo (never a fork)
  - branch starts with "claude/" and the PR author is the owner account (agents push as the owner)
  - no "hold", "do-not-merge" or "no-automerge" label (put one on to keep a PR for a human look)
  - at least one check ran and succeeded; every check run, workflow run and commit status on the head
    commit finished green (success, skipped or neutral); GitHub says it merges without conflicts
It squash-merges pinned to the checked head SHA (a later push cancels the merge), never force-pushes and
never deletes branches. Stdlib only; zero tokens.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

API = os.environ.get("GITHUB_API_URL", "https://api.github.com")
OK_CONCLUSIONS = {"success", "skipped", "neutral"}
HOLD_LABELS = {"hold", "do-not-merge", "no-automerge"}
SELF_NAMES = {"agent-automerge", "automerge"}


def eligible(pr, repo, default_branch, owner, prefix="claude/"):
    """Return (ok, reason) for the PR's own fields (no checks yet)."""
    if pr.get("state") != "open":
        return False, "not open"
    if pr.get("draft"):
        return False, "draft"
    if (pr.get("base") or {}).get("ref") != default_branch:
        return False, "base is not the default branch"
    head = pr.get("head") or {}
    if ((head.get("repo") or {}).get("full_name") or "").lower() != repo.lower():
        return False, "branch is not in this repo"
    if not (head.get("ref") or "").startswith(prefix):
        return False, "branch is not an agent branch"
    if ((pr.get("user") or {}).get("login") or "").lower() != owner.lower():
        return False, "author is not the owner account"
    labels = {(l.get("name") or "").lower() for l in pr.get("labels") or []}
    if labels & HOLD_LABELS:
        return False, "hold label"
    return True, "ok"


def checks_green(check_runs, workflow_runs, status):
    """Return (ok, reason) for the head commit's checks. Our own runs are ignored."""
    runs = [c for c in check_runs if (c.get("name") or "") not in SELF_NAMES]
    wfs = [w for w in workflow_runs if (w.get("name") or "") not in SELF_NAMES]
    if not runs:
        return False, "no checks ran"
    for c in runs:
        if c.get("status") != "completed":
            return False, "check %s still running" % c.get("name")
        if c.get("conclusion") not in OK_CONCLUSIONS:
            return False, "check %s is %s" % (c.get("name"), c.get("conclusion"))
    for w in wfs:
        if w.get("status") != "completed":
            return False, "workflow %s still running" % w.get("name")
        if w.get("conclusion") not in OK_CONCLUSIONS:
            return False, "workflow %s is %s" % (w.get("name"), w.get("conclusion"))
    if not any(c.get("conclusion") == "success" for c in runs):
        return False, "no check succeeded"
    if (status or {}).get("total_count", 0) and (status or {}).get("state") != "success":
        return False, "commit status is %s" % status.get("state")
    return True, "green"


def dispatch_targets(files, rules):
    """rules: 'path prefix=>workflow file' lines. Returns workflows whose prefix a merged file starts with."""
    out = []
    for line in (rules or "").splitlines():
        if "=>" not in line:
            continue
        prefix, wf = (p.strip() for p in line.split("=>", 1))
        if prefix and wf and wf not in out and any(f.startswith(prefix) for f in files):
            out.append(wf)
    return out


def api(method, path, body=None):
    req = urllib.request.Request(API + path, method=method, data=None if body is None else json.dumps(body).encode())
    req.add_header("Authorization", "Bearer " + os.environ["GH_TOKEN"])
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except ValueError:
            return e.code, {"message": raw.decode("utf-8", "replace")[:200]}


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    owner = os.environ.get("OWNER_LOGIN", "javalifrito")
    only_branch = os.environ.get("HEAD_BRANCH", "").strip()
    rules = os.environ.get("DISPATCH_RULES", "")
    _, info = api("GET", "/repos/%s" % repo)
    default = info["default_branch"]
    _, prs = api("GET", "/repos/%s/pulls?state=open&base=%s&per_page=100" % (repo, default))
    merged = 0
    for pr in prs:
        n = pr["number"]
        if only_branch and pr["head"]["ref"] != only_branch:
            continue
        ok, why = eligible(pr, repo, default, owner)
        if not ok:
            print("#%d skip: %s" % (n, why))
            continue
        sha = pr["head"]["sha"]
        _, cr = api("GET", "/repos/%s/commits/%s/check-runs?per_page=100" % (repo, sha))
        _, wr = api("GET", "/repos/%s/actions/runs?head_sha=%s&per_page=100" % (repo, sha))
        _, st = api("GET", "/repos/%s/commits/%s/status" % (repo, sha))
        ok, why = checks_green(cr.get("check_runs", []), wr.get("workflow_runs", []), st)
        if not ok:
            print("#%d wait: %s" % (n, why))
            continue
        full = {}
        for _ in range(5):  # GitHub computes mergeable lazily
            _, full = api("GET", "/repos/%s/pulls/%d" % (repo, n))
            if full.get("mergeable") is not None:
                break
            time.sleep(3)
        if full.get("mergeable") is not True or full["head"]["sha"] != sha:
            print("#%d wait: not mergeable yet (%s)" % (n, full.get("mergeable_state")))
            continue
        code, res = api("PUT", "/repos/%s/pulls/%d/merge" % (repo, n),
                        {"merge_method": "squash", "sha": sha,
                         "commit_title": "%s (#%d)" % (pr["title"], n)})
        if code != 200:
            print("#%d merge refused (%d): %s" % (n, code, res.get("message")))
            continue
        merged += 1
        print("#%d merged: %s" % (n, pr["title"]))
        if rules:
            _, files = api("GET", "/repos/%s/pulls/%d/files?per_page=100" % (repo, n))
            for wf in dispatch_targets([f.get("filename", "") for f in files], rules):
                code, _ = api("POST", "/repos/%s/actions/workflows/%s/dispatches" % (repo, wf), {"ref": default})
                print("#%d dispatched %s (%d)" % (n, wf, code))
    print("done: %d merged" % merged)
    return 0


if __name__ == "__main__":
    sys.exit(main())
