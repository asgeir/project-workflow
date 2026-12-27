#!/usr/bin/env python3
"""Checks the plugin: its skills against the Agent Skills format, and the scaffold by
setting up a throwaway repository and running its checks and hooks there.

    python3 tests/check_plugin.py

Needs git, gitleaks (which the profiles' secrets steps run) and Python 3.11 or later. Exits with status 1 if anything fails.
"""

import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "project-workflow"
SCAFFOLD = PLUGIN / "skills" / "bootstrap" / "scripts" / "scaffold.py"
NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
# The Agent Skills specification's fields, and Claude Code's own.
KNOWN = {"name", "description", "license", "compatibility", "metadata", "allowed-tools",
         "disable-model-invocation", "argument-hint", "model", "user-invocable"}

failures = []


def expect(condition, what):
    print(f"    {'ok  ' if condition else 'FAIL'} {what}")
    if not condition:
        failures.append(what)


# --- the skills ----------------------------------------------------------------------

def check_skills():
    print("--- skills")
    json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())
    json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
    for directory in sorted(d for d in (PLUGIN / "skills").iterdir() if d.is_dir()):
        text = (directory / "SKILL.md").read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
        expect(m is not None, f"{directory.name}: has frontmatter")
        if not m:
            continue
        fields = dict(line.split(":", 1) for line in m.group(1).splitlines())
        fields = {k.strip(): v.strip() for k, v in fields.items()}
        expect(set(fields) <= KNOWN, f"{directory.name}: only known fields "
               f"({', '.join(sorted(set(fields) - KNOWN)) or 'none other'})")
        expect(fields.get("name") == directory.name and NAME.match(directory.name),
               f"{directory.name}: name matches the directory")
        expect(1 <= len(fields.get("description", "")) <= 1024,
               f"{directory.name}: description is 1-1024 characters "
               f"({len(fields.get('description', ''))})")
        expect(m.group(2).count("\n") < 500, f"{directory.name}: body under 500 lines")
        for ref in re.findall(r"\]\(((?:references|scripts|assets)/[^)\s]+)\)", m.group(2)):
            expect((directory / ref).exists(), f"{directory.name}: names {ref}, which exists")


# --- the scaffold, in a throwaway repository -----------------------------------------

ANSWERS = {
    "project_name": "Widget",
    "project_summary": "Widget is a test project.",
    "default_branch": "main",
    "layout_rows": "| `src/` | The code |",
    "build_commands": "make\nmake test",
    "setup": "Install make.",
    "design_triggers": "the public API",
    "prior_art": "the relevant standards",
    "stability_rule": "1.x stays compatible.",
    "run_it": "run `widget` and use it",
    "rough_edges": True,
    "dogfood": "Build Widget with Widget.",
    "ci_note": "",
    "writing_style": "Plain English.",
    "licence": "MIT licence",
    "review_extra_checks": "- nothing else",
    "release_steps": "",
}

FILE_STEPS = """
[[step]]
name = "no BAD"
run = "! grep -l BAD {files}"
stdin = "! grep -q BAD"
files = ["*.txt"]
stages = ["pre-commit"]

[[step]]
name = "no WORSE"
run = "! grep -l WORSE {files}"
files = ["*.dat"]
stages = ["pre-commit"]

[[step]]
name = "no lower"
run = "! grep -l '[a-z]' {files}"
stdin = "! grep -q '[a-z]'"
fix = 'for f in {files}; do tr a-z A-Z < "$f" > "$f.tmp" && mv "$f.tmp" "$f"; done'
files = ["*.up"]
stages = ["pre-commit"]

[[step]]
name = "slow"
run = "sleep 30 & echo $! > slow.pid; wait"
timeout = 1
stages = []
"""

STEP = """
[[step]]
name = "tests"
run = "test -f src/ok"
stages = ["pre-commit", "pre-push"]
when_code = true
tested_tree = true
"""


def sh(repo, *args, env=None):
    return subprocess.run(args, cwd=repo, capture_output=True, text=True, env=env)


def scaffold(repo, answers, scratch):
    path = pathlib.Path(scratch) / "answers.json"
    path.write_text(json.dumps(answers))
    return sh(repo, sys.executable, str(SCAFFOLD), "--answers", str(path), "--profile",
              "generic", "--target", str(repo))


def check_scaffold():
    print("--- scaffold")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
                "GIT_CONFIG_GLOBAL": os.devnull})
    os.environ.clear()
    os.environ.update(env)
    with tempfile.TemporaryDirectory() as scratch:
        repo = pathlib.Path(scratch) / "repo"
        repo.mkdir()
        sh(repo, "git", "init", "-q", "-b", "main")

        missing = dict(ANSWERS)
        del missing["licence"]
        result = scaffold(repo, missing, scratch)
        expect(result.returncode == 1 and "licence" in result.stdout,
               "a missing answer is named, and nothing is written")
        expect(not (repo / "AGENTS.md").exists(), "nothing written after a missing answer")

        result = scaffold(repo, ANSWERS, scratch)
        report = json.loads(result.stdout)
        expect(result.returncode == 0 and not report["pending"], "the first run writes everything")
        leftovers = [f for f in report["written"]
                     if "{{" in (repo / f).read_text(encoding="utf-8")]
        expect(not leftovers, f"no placeholders left ({', '.join(leftovers) or 'none'})")
        expect(os.access(repo / ".githooks" / "pre-commit", os.X_OK), "the hooks are executable")
        expect("docs/rough-edges.md" in report["written"], "the rough-edges module is written")

        def check(*args):
            return sh(repo, sys.executable, "tools/check.py", *args)

        expect(check("links").returncode == 0, "check.py links passes on the scaffold")
        expect(check("design").returncode == 0, "check.py design passes on the scaffold")
        expect(check("hooks").returncode == 0, "check.py hooks installs the hooks")

        sh(repo, "git", "add", "-A")
        result = sh(repo, "git", "commit", "-q", "-m", "Set up")
        # git sends a hook's output to stderr
        expect(result.returncode != 0 and "commit on a branch" in result.stderr,
               "the hook refuses a commit on main")
        sh(repo, "git", "commit", "-q", "--no-verify", "-m", "Set up")

        toml = repo / "tools" / "checks.toml"
        toml.write_text(toml.read_text().replace('code_paths = ["src/", "tests/", "tools/"]',
                                                 'code_paths = ["src/"]') + STEP)
        sh(repo, "git", "commit", "-q", "--no-verify", "-am", "Add a step")
        sh(repo, "git", "switch", "-q", "-c", "feature")
        (repo / "src").mkdir()
        (repo / "src" / "ok").write_text("ok\n")
        sh(repo, "git", "add", "-A")
        result = sh(repo, "git", "commit", "-q", "-m", "Add code")
        expect(result.returncode == 0 and "--- tests" in result.stderr,
               "a commit with code runs the step, and passes")

        result = check("pre-push")
        expect(result.returncode != 0 and "changes code but not CHANGELOG.md" in result.stdout,
               "pre-push: a branch that changes code without the changelog fails")
        expect("passed at a commit of this tree" in result.stdout,
               "pre-push: a step that passed at the commit isn't run again")

        changelog = repo / "CHANGELOG.md"
        changelog.write_text(changelog.read_text().replace("### Added\n", "### Added\n\n- Code.\n"))
        sh(repo, "git", "commit", "-q", "-am", "Say what changed")
        result = check("pre-push")
        expect(result.returncode == 0, "pre-push passes with a changelog entry")
        expect("passed at a commit of this tree" in result.stdout,
               "a documentation commit after a tested one doesn't need the tests again")

        (repo / "src" / "ok").write_text("changed\n")
        sh(repo, "git", "commit", "-q", "--no-verify", "-am", "Change code unchecked")
        result = check("pre-push")
        expect("--- tests" in result.stdout and "passed at a commit" not in result.stdout,
               "code committed without the hook is tested at the push")

        sh(repo, "git", "switch", "-q", "-c", "no-changelog", "main")
        (repo / "src").mkdir(exist_ok=True)
        (repo / "src" / "ok").write_text("ok\n")
        sh(repo, "git", "add", "-A")
        sh(repo, "git", "commit", "-q", "--no-verify", "-m", "Refactor\n\nChangelog: none")
        expect(check("changelog").returncode == 0, "the trailer 'Changelog: none' is accepted")
        (repo / "src" / "ok").write_text("later\n")
        sh(repo, "git", "commit", "-q", "--no-verify", "-am", "Change code later")
        result = check("changelog")
        expect(result.returncode != 0 and "Change code later" in result.stdout,
               "the trailer excuses its own commit, not a later one that changes code")
        sh(repo, "git", "reset", "-q", "--hard", "HEAD~1")

        sh(repo, "git", "branch", "-q", "-m", "main", "trunk")  # as in a shallow CI checkout
        result = check("changelog")
        expect(result.returncode == 0 and "not checked" in result.stdout,
               "with no default branch to compare with, the changelog isn't checked")
        result = sh(repo, sys.executable, "tools/check.py", "changelog",
                    env={**os.environ, "CI": "true"})
        expect(result.returncode != 0 and "fetch it" in result.stdout,
               "in CI, no default branch to compare with fails the changelog check")
        sh(repo, "git", "branch", "-q", "-m", "trunk", "main")

        check_staged_and_timeout(repo, toml, sh, check)
        check_secrets(repo, sh)
        check_vouch(repo, toml, sh, scratch)

        design = repo / "docs" / "design"
        (design / "0003-gap.md").write_text(
            "# 0003\n\n| | |\n|---|---|\n| **Status** | Draft |\n| **Created** | 2026-01-01 |\n"
            "| **Updated** | 2026-01-01 |\n| **Updates** | [0001](0001-design-documents.md) |\n\n## Summary\n")
        out = check("design").stdout
        expect("have gaps" not in out and "0003-gap.md: number" not in out,
               "design: a gap in the numbers is allowed (another branch may hold 0002)")
        expect("README.md: no row for 0003-gap.md" in out, "design: a missing roster row is found")
        expect("doesn't name 0003" in out, "design: a link without its reverse is found")
        (design / "0003-gap.md").unlink()

        # A status with a qualifier after it, as long-lived projects write them.
        (design / "0002-phased.md").write_text(
            "# 0002\n\n| | |\n|---|---|\n| **Status** | Accepted; phase 1 implemented |\n"
            "| **Created** | 2026-01-01 |\n| **Updated** | 2026-01-01 |\n\n## Summary\n")
        roster = design / "README.md"
        before = roster.read_text()
        roster.write_text(before + "| [0002](0002-phased.md) | Phased | Accepted | |\n")
        result = check("design")
        expect(result.returncode != 0 and "0002-phased.md isn't what the document says" in
               result.stdout and "roster --fix" in result.stdout,
               "design: a roster row that differs from its document is found, with the fix")
        result = check("roster", "--fix")
        expect(result.returncode == 0 and "wrote 1 row(s): 0002" in result.stdout,
               "roster --fix writes the row that differs")
        result = check("design")
        expect(result.returncode == 0, "design: 'Accepted; phase 1 implemented' is a status")
        check_roster_and_roadmap(repo, design, roster, before, check)

        result = scaffold(repo, ANSWERS, scratch)
        report = json.loads(result.stdout)
        expect(not report["written"] and "AGENTS.md" in report["pending"],
               "a second run overwrites nothing, and leaves the templates pending")
        expect((pathlib.Path(report["pending_dir"]) / "AGENTS.md").exists(),
               "the pending templates are under .git/workflow-pending")


FAKE_GH = """#!/bin/sh
# Records each call; has every commit, and accepts every status.
echo "$*" >> "$FAKE_GH_CALLS"
exit 0
"""


def check_vouch(repo, toml, sh, scratch):
    """Vouching ([vouch]): what pre-push posts, and for which commits, through a fake gh."""
    print("--- vouch")
    start = sh(repo, "git", "rev-parse", "HEAD").stdout.strip()
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "ok").write_text("ok\n")  # what the "tests" step looks for
    sh(repo, "git", "add", "-A")
    sh(repo, "git", "commit", "-q", "--no-verify", "-m", "Before vouching\n\nChangelog: none")
    toml.write_text(toml.read_text() + f'''
[vouch]
context = "test-local"
platform = "{sys.platform}"
remote_wait = 5
''')
    sh(repo, "git", "commit", "-q", "--no-verify", "-am", "Vouch")
    bin_dir = pathlib.Path(scratch) / "fake-bin"
    bin_dir.mkdir()
    (bin_dir / "gh").write_text(FAKE_GH)
    (bin_dir / "gh").chmod(0o755)
    calls = pathlib.Path(scratch) / "gh-calls"
    env = {k: v for k, v in os.environ.items() if k != "CI"}
    env.update({"PATH": f"{bin_dir}{os.pathsep}{env['PATH']}", "FAKE_GH_CALLS": str(calls)})
    head = sh(repo, "git", "rev-parse", "HEAD").stdout.strip()
    zero = "0" * 40

    def push(url, commit, extra=None):
        return subprocess.run([sys.executable, "tools/check.py", "pre-push", "origin", url],
                              cwd=repo, capture_output=True, text=True,
                              input=f"refs/heads/x {commit} refs/heads/x {zero}\n",
                              env={**env, **(extra or {})})

    result = push("git@github.com:owner/repo.git", head)
    expect(result.returncode == 0 and "will post to 1 commit(s)" in result.stdout,
           "a passing push from the hook starts the poster for the commit it checked")
    log = pathlib.Path(sh(repo, "git", "rev-parse", "--git-path", "check-vouch.log")
                       .stdout.strip())
    log = log if log.is_absolute() else repo / log
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and not (log.exists() and "posted" in log.read_text()):
        time.sleep(0.1)
    posted = calls.read_text() if calls.exists() else ""
    expect(f"repos/owner/repo/statuses/{head}" in posted and "context=test-local" in posted
           and "state=success" in posted,
           "the poster posts the status to the pushed commit, under [vouch]'s context")
    expect(f"posted test-local = success to owner/repo" in
           sh(repo, sys.executable, "tools/check.py", "vouch-log").stdout,
           "vouch-log shows what was posted")

    parent = sh(repo, "git", "rev-parse", "HEAD~1").stdout.strip()
    result = push("https://github.com/owner/repo", parent)
    expect("isn't the tree that was checked" in result.stdout and "will post" not in result.stdout,
           "a pushed commit whose tree wasn't checked isn't vouched for")
    result = push("/srv/git/repo.git", head)
    expect("isn't a GitHub repository" in result.stdout, "a remote not on GitHub isn't posted to")
    result = push("git@github.com:owner/repo.git", head, {"CI": "true"})
    expect(result.returncode == 0 and "--- vouch" not in result.stdout, "CI doesn't vouch")
    (repo / "src" / "ok").write_text("uncommitted\n")
    result = push("git@github.com:owner/repo.git", head)
    expect("differs from HEAD" in result.stdout and "will post" not in result.stdout,
           "with changes not committed, nothing is vouched for")
    sh(repo, "git", "checkout", "-q", "--", "src/ok")

    # The hook passes git's arguments and lines on: a real push to a remote not on GitHub.
    bare = pathlib.Path(scratch) / "remote.git"
    sh(repo, "git", "init", "-q", "--bare", str(bare))
    result = subprocess.run(["git", "push", "-q", str(bare), "HEAD:refs/heads/x"], cwd=repo,
                            capture_output=True, text=True, env=env)
    output = result.stdout + result.stderr  # git passes the hook's stdout through
    expect(result.returncode == 0 and "--- vouch" in output
           and "isn't a GitHub repository" in output,
           "the hook gives check.py the remote's URL and the pushed commits")

    sh(repo, "git", "reset", "-q", "--hard", start)


def check_roster_and_roadmap(repo, design, roster, before, check):
    """The roster is written from the documents, and an Accepted document is on the
    roadmap. Starts with 0002-phased.md there, Accepted; phase 1 implemented."""
    header = ("| | |\n|---|---|\n| **Status** | {} |\n| **Created** | 2026-01-01 |\n"
              "| **Updated** | 2026-01-02 |\n{}\n## Summary\n")
    expect("| [0002](0002-phased.md) | 0002 | Accepted; phase 1 implemented | |"
           in roster.read_text().splitlines(), "roster --fix writes the whole status")

    (design / "0004-done.md").write_text("# 0004: Done\n\n" + header.format(
        "Implemented", '| **Implemented in** | "Do it (0004)" (2026-01-03), "More" (2026-01-05) |\n'))
    (design / "0003-between.md").write_text("# 0003: Between\n\n" + header.format("Draft", ""))
    after = roster.read_text()
    roster.write_text(after + "\nText after the table.\n")
    check("roster", "--fix")
    lines = roster.read_text().splitlines()
    rows = [line for line in lines if line.startswith("| [")]
    expect(rows[-2:] == ["| [0003](0003-between.md) | Between | Draft | |",
                         "| [0004](0004-done.md) | Done | Implemented | 2026-01-03 |"],
           "roster --fix adds missing rows in order, with the main commit's date")
    expect(lines[-1] == "Text after the table.", "roster --fix leaves the text around the rows")
    expect("as the documents say" in check("roster", "--fix").stdout,
           "a second roster --fix has nothing to write")
    expect(check("design").returncode == 0, "design passes on what roster --fix wrote")

    result = check("roadmap")
    expect(result.returncode != 0 and "0002-phased.md is Accepted" in result.stdout
           and "0003" not in result.stdout and "0004" not in result.stdout,
           "roadmap: an Accepted design the roadmap doesn't link is found, and no other")
    expect("0002-phased.md is Accepted" in check("pre-push").stdout,
           "pre-push runs the roadmap check")
    roadmap = repo / "docs" / "roadmap.md"
    saved = roadmap.read_text()
    roadmap.write_text(saved + "\n- [0002](design/0002-phased.md), phase 2\n")
    expect(check("roadmap").returncode == 0, "roadmap: a linked Accepted design passes")
    roadmap.unlink()
    expect(check("roadmap").returncode != 0, "roadmap: without a roadmap, an Accepted design fails")
    roadmap.write_text(saved)

    for name in ("0002-phased.md", "0003-between.md", "0004-done.md"):
        (design / name).unlink()
    roster.write_text(before)
    expect(check("roadmap").returncode == 0, "roadmap passes with nothing Accepted")


def check_secrets(repo, sh):
    """The profiles' gitleaks steps stop a token at a commit, also one made with
    `git commit -a`, which stages into a temporary index (keep_git_env)."""
    import random
    import string
    rng = random.Random(7)  # made up here, so that no token is in this file
    token = "ghp_" + "".join(rng.choice(string.ascii_letters + string.digits) for _ in range(36))
    sh(repo, "git", "switch", "-q", "-c", "secrets", "main")
    (repo / "config.txt").write_text("nothing yet\n")
    sh(repo, "git", "add", "config.txt")
    sh(repo, "git", "commit", "-q", "--no-verify", "-m", "Add config")
    (repo / "config.txt").write_text(f'token = "{token}"\n')
    result = sh(repo, "git", "commit", "-q", "-am", "Add the token")
    expect(result.returncode != 0 and "leaks found" in result.stderr,
           "a token committed with `git commit -a` is stopped (gitleaks reads the hook's index)")
    sh(repo, "git", "add", "config.txt")
    result = sh(repo, "git", "commit", "-q", "-m", "Add the token")
    expect(result.returncode != 0 and "leaks found" in result.stderr,
           "a staged token is stopped at the commit")
    sh(repo, "git", "checkout", "-q", "--", ".")
    sh(repo, "git", "reset", "-q", "--hard")


def check_staged_and_timeout(repo, toml, sh, check):
    """Steps that take {files} check what is staged; a step that runs too long is ended,
    with what it started."""
    sh(repo, "git", "switch", "-q", "-c", "staged", "main")
    saved = toml.read_text()
    toml.write_text(saved + FILE_STEPS)

    def commit(name, staged, working):
        (repo / name).write_text(staged)
        sh(repo, "git", "add", name)
        (repo / name).write_text(working)
        return sh(repo, "git", "commit", "-q", "-m", f"Add {name}")

    result = commit("a.txt", "good\n", "BAD\n")
    expect(result.returncode == 0,
           "staged content is checked: a good file passes though its working copy is bad")
    result = commit("b.txt", "BAD\n", "good\n")
    expect(result.returncode != 0 and "b.txt: what is staged fails" in result.stderr,
           "staged content is checked: a bad file fails though its working copy is good")
    sh(repo, "git", "reset", "-q")
    result = commit("c.dat", "good\n", "WORSE\n")
    expect(result.returncode != 0 and "checks the working copy" in result.stderr,
           "a step without stdin refuses a file whose working copy differs")
    sh(repo, "git", "reset", "-q")

    (repo / "d.up").write_text("fix me\n")
    sh(repo, "git", "add", "d.up")
    result = sh(repo, "git", "commit", "-q", "-m", "Add d.up")
    expect(result.returncode == 0 and "fixed and staged: d.up" in result.stderr
           and sh(repo, "git", "show", "HEAD:d.up").stdout == "FIX ME\n"
           and not sh(repo, "git", "status", "--porcelain", "d.up").stdout,
           "a step's fix fixes a wholly staged file, and the fix is committed")
    result = commit("e.up", "partly\n", "PARTLY, AND MORE\n")
    expect(result.returncode != 0 and "e.up: what is staged fails" in result.stderr
           and (repo / "e.up").read_text() == "PARTLY, AND MORE\n",
           "a partly staged file isn't fixed: its working copy is untouched, and it fails")
    sh(repo, "git", "reset", "-q")

    (repo / "f.up").write_text("new\n")
    result = check("run", "no lower")
    expect("left out, as git doesn't track them: e.up, f.up" in result.stdout,
           "run STEP names the untracked files it leaves out")
    result = check("run", "no lower", "--untracked")
    expect(result.returncode != 0 and "left out" not in result.stdout,
           "run STEP --untracked checks them too")

    start = time.monotonic()
    result = check("run", "slow")
    took = time.monotonic() - start
    expect(result.returncode != 0 and "timed out after 1 s" in result.stdout and took < 15,
           f"a step past its timeout fails ({took:.1f} s)")
    pid = int((repo / "slow.pid").read_text())
    try:
        os.kill(pid, 0)
        alive = True
    except ProcessLookupError:
        alive = False
    expect(not alive, "what the step started was ended with it")

    toml.write_text(saved)
    for name in ("a.txt", "b.txt", "c.dat", "e.up", "f.up", "slow.pid"):
        (repo / name).unlink(missing_ok=True)
    sh(repo, "git", "switch", "-q", "--force", "main")


def check_version():
    """workflow_checks.py's VERSION names exactly one content (tests/workflow_checks.lock),
    and is no newer than the plugin."""
    print("--- workflow_checks.py's version")
    import hashlib
    module = PLUGIN / "skills/bootstrap/assets/scaffold/tools/workflow_checks.py"
    found = re.search(r'^VERSION = "(.+)"$', module.read_text(), re.M)
    expect(found is not None, "workflow_checks.py has a VERSION")
    version = found.group(1) if found else "0"
    digest = hashlib.sha256(module.read_bytes()).hexdigest()
    locked = {}
    for line in (ROOT / "tests/workflow_checks.lock").read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            v, h = line.split()
            expect(v not in locked, f"the lock names {v} once")
            locked[v] = h
    expect(locked.get(version) == digest,
           f"the lock has workflow_checks.py {version} as it is (if you changed the file, "
           "raise its VERSION and add a line to tests/workflow_checks.lock)")
    plugin = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text())["version"]
    as_tuple = lambda v: tuple(int(n) for n in v.split("."))
    expect(as_tuple(version) <= as_tuple(plugin),
           f"VERSION {version} is no newer than the plugin's {plugin}")


def main():
    check_version()
    check_skills()
    check_scaffold()
    print(f"\n{len(failures)} failure(s)" if failures else "\nall passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
