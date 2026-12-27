#!/usr/bin/env python3
"""The project's checks, shared by the git hooks, CI and anyone running them by hand.

    python3 tools/check.py <command>

Commands:
    pre-commit   what the pre-commit hook runs: the "pre-commit" steps of tools/checks.toml
                 that the staged files call for, and the built-in checks
    pre-push     what the pre-push hook and CI run: every "pre-push" step, on every file,
                 and the built-in checks; from the hook, then vouches (below)
    vouch        runs pre-push, then posts [vouch]'s status to HEAD on GitHub, now
    vouch-log    what the last vouches did
    run STEP     one step of tools/checks.toml, on every tracked file it names; it names
                 the untracked ones it leaves out
    run STEP --untracked  the same, on the untracked files too (git's ignored ones aside)
    list         the steps, and the stages they run in
    links        built-in: the relative links in the Markdown files, and their #headings, resolve
    design       built-in: the design documents are well formed, link each other both ways,
                 and each one's row in the roster is as the document says
    roster --fix  writes those rows: title, status and date, from the documents
    roadmap      built-in: each Accepted design document is linked from the roadmap
    changelog    built-in: a branch that changes code changes CHANGELOG.md too, unless each
                 commit that changes code has the trailer "Changelog: none"
    branch       built-in: refuses to commit on the default branch
    hooks        installs the git hooks (git config core.hooksPath .githooks)

tools/checks.toml says what the project's steps are; its comments say how. The built-in
checks are in tools/workflow_checks.py, which is the same in every project: change it in
the project-workflow plugin, not here. In CI (CI=true), the changelog check fails when it
has no default branch to compare with, rather than skipping. A step marked
tested_tree that passed at a commit, with nothing left unstaged, isn't run again at the
push of the same tree (or of one that differs from it only outside code_paths).

At a commit, a step that takes {files} checks what is staged. A step with a `fix`
command (a formatter's, say) first runs it on the staged files whose working copy is
what is staged, and stages what it changed. A file whose working copy differs from what
is staged is left alone, since fixing it would commit its unstaged changes: it is checked
through the step's `stdin` command, given the staged content; a step without one fails,
and says so. Other steps, such as builds and
tests, run on the working tree, so unstaged changes are part of what they check; the
hook says when there are any.

A step that runs longer than its timeout (`timeout`, or [project] step_timeout: 600 s)
fails, and it is ended with everything it started, as it is on Ctrl-C.

Vouching: with a [vouch] table in checks.toml, a pre-push hook that passes on the
platform it names posts a commit status to GitHub for each pushed commit whose tree is the
one just checked (with nothing uncommitted), so that a pull request needn't wait for a
hosted runner of that platform. A process in the background posts it once GitHub has the
commit, through `gh`; `vouch-log` shows what it did. In CI (CI=true) nothing is posted.

    [vouch]
    context = "macos-local"   # the status's name, as branch protection requires it
    platform = "darwin"       # sys.platform where the hook vouches
    remote_wait = 120         # seconds to wait for GitHub to have the commits

Skip the hooks once with --no-verify.
Needs Python 3.11 or later (tomllib).
"""

import fnmatch
import hashlib
import os
import pathlib
import platform
import re
import shlex
import signal
import subprocess
import sys
import time
import tomllib

import workflow_checks  # beside this file: the built-in checks, the same in every project

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = ROOT / "tools" / "checks.toml"


# --- running things ------------------------------------------------------------------

def git(*args, check=True):
    """Runs git with the hook's own environment (see workflow_checks.git)."""
    return workflow_checks.git(ROOT, *args, check=check)


def step_environment(extra, keep_git_env=False):
    """The environment for a step: without the repository variables git sets for hooks
    (GIT_DIR, GIT_INDEX_FILE...). Inherited, they point every git command a step runs,
    such as a test's `git init` in a temporary directory, at this repository. With
    @p keep_git_env they stay, for a step that reads what is being committed: during
    `git commit -a` or `git commit FILE` that is only in the index GIT_INDEX_FILE names."""
    env = dict(os.environ)
    for name in [] if keep_git_env else git("rev-parse", "--local-env-vars").split():
        env.pop(name, None)
    env.update({k: str(v) for k, v in (extra or {}).items()})
    return env


def kill_tree(process):
    """Ends @p process and everything it started. On POSIX it leads a process group of its
    own (execute() starts it so), which is asked to end, then killed; what is left of the
    group after the leader exits, such as a server a test started, is killed too."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
        process.wait()
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        process.wait(5)
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait()


def execute(command, env, timeout, stdin=None):
    """Runs @p command in a shell from the repository's root, with @p stdin (bytes) as its
    input if given. It runs in a process group of its own, so that a timeout or Ctrl-C ends
    everything it started; Ctrl-C at the terminal doesn't reach the group by itself.
    Whether it exited with status 0 within @p timeout seconds."""
    if os.name == "nt":
        group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    else:
        group = {"start_new_session": True}
    process = subprocess.Popen(command, shell=True, cwd=ROOT, env=env,
                               stdin=subprocess.PIPE if stdin is not None else None, **group)
    try:
        process.communicate(stdin, timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_tree(process)
        print(f"    timed out after {timeout} s, and was ended with everything it started. If it "
              "needs longer, give the step a larger `timeout` in tools/checks.toml", flush=True)
        return False
    except KeyboardInterrupt:
        kill_tree(process)
        raise
    ok = process.returncode == 0
    if os.name != "nt":
        try:
            os.killpg(process.pid, signal.SIGKILL)  # whatever it left running
        except ProcessLookupError:
            pass
    return ok


def header(name):
    print(f"--- {name}", flush=True)
    return time.monotonic()


def footer(start, ok):
    print(f"    {'ok' if ok else 'FAILED'} ({time.monotonic() - start:.1f} s)", flush=True)
    return ok


# --- configuration -------------------------------------------------------------------

def config():
    if not CONFIG.exists():
        sys.exit(f"{CONFIG.relative_to(ROOT)} is missing")
    with CONFIG.open("rb") as f:
        data = tomllib.load(f)
    project = data.setdefault("project", {})
    project.setdefault("default_branch", "main")
    project.setdefault("code_paths", [])
    project.setdefault("design_dir", "docs/design")
    project.setdefault("roadmap", "docs/roadmap.md")
    project.setdefault("changelog", "CHANGELOG.md")
    project.setdefault("cache_key_files", [])
    project.setdefault("step_timeout", 600)
    builtins = data.setdefault("builtin", {})
    for name, stages in (("branch", ["pre-commit"]), ("links", ["pre-commit", "pre-push"]),
                         ("design", ["pre-commit", "pre-push"]), ("roadmap", ["pre-push"]),
                         ("changelog", ["pre-push"])):
        builtins.setdefault(name, stages)
    data.setdefault("step", [])
    vouch = data.get("vouch")
    if vouch is not None:
        vouch.setdefault("context", "macos-local")
        vouch.setdefault("platform", "darwin")
        vouch.setdefault("remote_wait", 120)
    return data


def matches(path, globs):
    return any(fnmatch.fnmatch(path, g) or fnmatch.fnmatch(path.rsplit("/", 1)[-1], g)
               for g in globs)


def is_code(path, cfg):
    return workflow_checks.in_paths(path, cfg["project"]["code_paths"])


def staged_files():
    return git("diff", "--cached", "--name-only", "--diff-filter=ACMR").splitlines()


def tracked_files():
    return git("ls-files").splitlines()


def untracked_files():
    """Files git doesn't track and doesn't ignore: new files not yet added."""
    return git("ls-files", "--others", "--exclude-standard").splitlines()


def quoted(files):
    return " ".join(shlex.quote(f) for f in files)


# --- the project's steps -------------------------------------------------------------

def staged_content(path):
    """What is staged of @p path, as bytes (in the hook's environment: see git())."""
    return subprocess.run(["git", "show", f":{path}"], cwd=ROOT, capture_output=True,
                          check=True).stdout


def fix_staged(step, selected, env, timeout):
    """Runs @p step's `fix` on those of @p selected whose working copy is what is staged,
    and stages what it changed. A partly staged file is left alone: fixing it would put its
    unstaged changes into the commit. Returns the files that still differ from what is
    staged."""
    differ = set(git("diff", "--name-only", "--", *selected).splitlines())
    whole = [f for f in selected if f not in differ]
    if whole:
        execute(step["fix"].replace("{files}", quoted(whole)), env, timeout)
        changed = git("diff", "--name-only", "--", *whole).splitlines()
        if changed:
            git("add", "--", *changed)
        for path in changed:
            print(f"    fixed and staged: {path}", flush=True)
    return differ


def run_step(step, files, cfg, staged=False):
    """Runs one step from checks.toml. {files} in its command becomes those of @p files it
    applies to, quoted. With @p staged (at a commit), the step's `fix`, if it has one,
    first fixes the files that are wholly staged (fix_staged). Then a file whose working
    copy differs from what is staged goes through the step's `stdin` command instead, one
    at a time, with {file} as its name and the staged content as its input; without one,
    the step fails, since it would check something other than what is committed."""
    command = step["run"]
    timeout = step.get("timeout", cfg["project"]["step_timeout"])
    env = step_environment(step.get("env"), step.get("keep_git_env", False))
    if "{files}" not in command:
        start = header(step["name"])
        return footer(start, execute(command, env, timeout))
    selected = [f for f in files if matches(f, step.get("files", ["*"]))]
    if not selected:
        return True
    start = header(step["name"])
    if staged and "fix" in step:
        differ = fix_staged(step, selected, env, timeout)
    elif staged:
        differ = set(git("diff", "--name-only", "--", *selected).splitlines())
    else:
        differ = set()
    ok = True
    if differ and "stdin" not in step:
        print("    these files have unstaged changes, and this step checks the working copy, "
              "not what is being committed: " + ", ".join(sorted(differ)) + ". Stage them, "
              "set them aside with `git stash --keep-index`, or give the step a `stdin` "
              "command in tools/checks.toml", flush=True)
        ok = False
    for path in sorted(differ) if "stdin" in step else []:
        if not execute(step["stdin"].replace("{file}", shlex.quote(path)), env, timeout,
                       staged_content(path)):
            print(f"    {path}: what is staged fails (checked apart from its working copy)",
                  flush=True)
            ok = False
    rest = [f for f in selected if f not in differ]
    if rest:
        ok = execute(command.replace("{files}", quoted(rest)), env, timeout) and ok
    return footer(start, ok)


def wanted_at_commit(step, staged, cfg):
    """Whether the staged files call for @p step at a commit."""
    if "files" in step and not any(matches(f, step["files"]) for f in staged):
        return False
    if step.get("when_code") and not any(is_code(f, cfg) for f in staged):
        return False
    return True


def run_steps(steps, files, cfg, skip=(), staged=False):
    ok, ran = True, []
    for step in steps:
        if step["name"] in skip:
            print(f"--- {step['name']}: passed at a commit of this tree, not run again")
            continue
        passed = run_step(step, files, cfg, staged)
        if passed:
            ran.append(step["name"])
        ok = ok and passed
        if not passed and not step.get("keep_going"):
            break
    return ok, ran


# --- trees that passed at a commit ---------------------------------------------------

def tested_trees_file():
    return ROOT / git("rev-parse", "--git-path", "check-tested-trees").strip()


def configuration(cfg):
    """A hash of checks.toml and the project's cache key files (such as a build's
    configuration): when they change, what passed before may not pass now."""
    digest = hashlib.sha256(CONFIG.read_bytes())
    for name in cfg["project"]["cache_key_files"]:
        path = ROOT / name
        digest.update(path.read_bytes() if path.exists() else b"none")
    return digest.hexdigest()[:16]


def record_tested_tree(cfg, names):
    """Records the index's tree as having passed @p names, if the working tree is the
    index: otherwise what passed isn't what is committed."""
    if not names or git("diff", "--name-only").strip():
        return
    entry = f"{git('write-tree').strip()} {configuration(cfg)} {','.join(sorted(names))}"
    path = tested_trees_file()
    lines = path.read_text().splitlines() if path.exists() else []
    if entry not in lines:
        path.write_text("\n".join((lines + [entry])[-200:]) + "\n")


def passed_for_head(cfg):
    """The steps that passed at a commit of HEAD's tree, or of a tree that differs from it
    only outside code_paths; none if the working tree or the index isn't HEAD's."""
    path = tested_trees_file()
    if not path.exists() or git("diff", "HEAD", "--name-only").strip():
        return set()
    key = configuration(cfg)
    for line in reversed(path.read_text().splitlines()[-50:]):
        parts = line.split()
        if len(parts) != 3 or parts[1] != key:
            continue
        changed = git("diff", "--name-only", parts[0], "HEAD^{tree}", check=False)
        if not any(is_code(f, cfg) for f in changed.splitlines()):
            return set(parts[2].split(","))
    return set()


# --- built-in checks (tools/workflow_checks.py) --------------------------------------

def report(name, found):
    """Prints a built-in check's (problems, note) between a header and a footer."""
    problems, note = found
    start = header(name)
    for problem in problems:
        print(f"    {problem}")
    if note:
        print(f"    {note}")
    return footer(start, not problems)


def check_links(cfg):
    return report("links", workflow_checks.check_links(ROOT))


def check_design(cfg):
    return report("design documents",
                  workflow_checks.check_design(ROOT, cfg["project"]["design_dir"]))


def check_roadmap(cfg):
    return report("roadmap", workflow_checks.check_roadmap(
        ROOT, cfg["project"]["design_dir"], cfg["project"]["roadmap"]))


def fix_roster(cfg):
    changed = workflow_checks.write_roster(ROOT, cfg["project"]["design_dir"])
    print(f"wrote {len(changed)} row(s): {', '.join(changed)}" if changed
          else "the roster is as the documents say")
    return True


def check_changelog(cfg):
    project = cfg["project"]
    return report("changelog", workflow_checks.check_changelog(
        ROOT, project["default_branch"], project["code_paths"], project["changelog"],
        strict=os.environ.get("CI") == "true"))


def check_branch(cfg):
    return report("branch", workflow_checks.check_branch(ROOT, cfg["project"]["default_branch"]))


BUILTINS = {"links": check_links, "design": check_design, "roadmap": check_roadmap,
            "changelog": check_changelog, "branch": check_branch}


def run_builtins(cfg, stage, wanted=lambda name: True):
    ok = True
    for name, function in BUILTINS.items():
        if stage in cfg["builtin"].get(name, []) and wanted(name):
            ok = function(cfg) and ok
    return ok


# --- the commands --------------------------------------------------------------------

def pre_commit(cfg):
    staged = staged_files()
    if not staged:
        return True
    design_dir = cfg["project"]["design_dir"].rstrip("/") + "/"
    builtin_wanted = {
        "branch": lambda: True,
        "links": lambda: any(f.endswith(".md") for f in staged),
        "design": lambda: any(f.startswith(design_dir) for f in staged),
        "roadmap": lambda: True,
        "changelog": lambda: True,
    }
    ok = run_builtins(cfg, "pre-commit", lambda name: builtin_wanted[name]())
    steps = [s for s in cfg["step"] if "pre-commit" in s.get("stages", [])
             and wanted_at_commit(s, staged, cfg)]
    if ok and steps:
        unstaged = git("diff", "--name-only").split()
        if unstaged:
            print(f"note: {len(unstaged)} file(s) have unstaged changes; steps that take no "
                  "{files}, such as builds and tests, include them")
        ok, ran = run_steps(steps, staged, cfg, staged=True)
        if ok:
            record_tested_tree(cfg, [s["name"] for s in steps if s.get("tested_tree")
                                     and s["name"] in ran])
    if not ok:
        print("\nCommit stopped. Fix the problems above, or commit with --no-verify to skip the checks.")
    return ok


# --- vouching: a status on GitHub for what passed here ---------------------------------

ZERO = re.compile(r"^0+$")


def vouch_log_file():
    return ROOT / git("rev-parse", "--git-path", "check-vouch.log").strip()


def github_repository(url):
    """owner/name from a GitHub remote's URL, or None for another host."""
    found = re.match(r"^(?:git@github\.com:|ssh://git@github\.com/|https://github\.com/)"
                     r"([^/]+/[^/]+?)(?:\.git)?/?$", url.strip())
    return found.group(1) if found else None


def vouch_description():
    if sys.platform == "darwin":
        where = f"macOS {platform.mac_ver()[0]}"
    else:
        where = f"{platform.system()} {platform.release()}"
    return f"check.py pre-push passed on {where} ({platform.machine()})"[:140]


def vouch_targets(commits):
    """Of @p commits, those whose tree is the one the checks ran on, with a reason for each
    left out. The checks ran on the working tree, so only when it and the index are HEAD's
    is HEAD's tree what passed."""
    if git("status", "--porcelain", "--untracked-files=no").strip():
        return [], ["the working tree or the index differs from HEAD, so what passed "
                    "isn't a commit"]
    tree = git("rev-parse", "HEAD^{tree}").strip()
    targets, skipped = [], []
    for commit in commits:
        # Not an f-string: the scaffold takes a doubled brace for a placeholder.
        if git("rev-parse", commit + "^{tree}", check=False).strip() == tree:
            targets.append(commit)
        else:
            skipped.append(f"{commit[:12]} isn't the tree that was checked")
    return targets, skipped


def vouch_wanted(cfg):
    vouch = cfg.get("vouch")
    if vouch is None or os.environ.get("CI") == "true":
        return None
    if sys.platform != vouch["platform"]:
        return None
    return vouch


def start_vouching(cfg, remote_url, pushed):
    """From the pre-push hook, after the checks passed: starts the poster in the background
    for the pushed commits it can vouch for, and says what it does."""
    vouch = vouch_wanted(cfg)
    if vouch is None:
        return
    commits = [local for _, local, _, _ in pushed if not ZERO.match(local)]
    repository = github_repository(remote_url)
    print(f"--- vouch ({vouch['context']})")
    if repository is None:
        print(f"    not posted: {remote_url} isn't a GitHub repository")
        return
    targets, skipped = vouch_targets(commits)
    for reason in skipped:
        print(f"    not posted: {reason}")
    if not targets:
        return
    path = vouch_log_file()
    if path.exists():  # keep the last 200 lines
        path.write_text("".join(path.read_text().splitlines(keepends=True)[-200:]))
    log = path.open("a")
    subprocess.Popen([sys.executable, str(pathlib.Path(__file__).resolve()), "vouch-post",
                      repository, str(vouch["remote_wait"]), *targets],
                     cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                     start_new_session=True)
    print(f"    will post to {len(targets)} commit(s) once GitHub has them "
          "(`check.py vouch-log` shows how it went)")


def gh(*args):
    try:
        return subprocess.run(["gh", *args], cwd=ROOT, capture_output=True, text=True)
    except FileNotFoundError:
        return subprocess.CompletedProcess(args, 1, "", "gh isn't installed (https://cli.github.com)")


def post_status(cfg, repository, commit, wait):
    """Waits up to @p wait seconds for GitHub to have @p commit, then posts the status.
    Returns a line saying what happened."""
    vouch = cfg["vouch"]
    deadline = time.monotonic() + wait
    while True:
        found = gh("api", f"repos/{repository}/commits/{commit}", "--silent")
        if found.returncode == 0:
            break
        if time.monotonic() >= deadline:
            return (f"{commit[:12]}: not posted, GitHub didn't have it after {wait} s "
                    f"({found.stderr.strip() or 'gh failed'})")
        time.sleep(2)
    posted = gh("api", "-X", "POST", f"repos/{repository}/statuses/{commit}", "--silent",
                "-f", "state=success", "-f", f"context={vouch['context']}",
                "-f", f"description={vouch_description()}")
    if posted.returncode != 0:
        return f"{commit[:12]}: posting failed: {posted.stderr.strip()}"
    return f"{commit[:12]}: posted {vouch['context']} = success to {repository}"


def vouch_post(cfg, repository, wait, commits):
    """The poster, in the background: one line in the log for each commit."""
    for commit in commits:
        line = post_status(cfg, repository, commit, wait)
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {line}", flush=True)
    return True


def vouch_now(cfg):
    """check.py vouch: the pre-push checks, then the status on HEAD, in the foreground."""
    if cfg.get("vouch") is None:
        print("checks.toml has no [vouch] table")
        return False
    if os.environ.get("CI") == "true" or sys.platform != cfg["vouch"]["platform"]:
        print(f"vouching is for {cfg['vouch']['platform']}, outside CI")
        return False
    if not pre_push(cfg):
        return False
    url = git("remote", "get-url", "origin", check=False).strip()
    repository = github_repository(url)
    if repository is None:
        print(f"not posted: origin ({url or 'none'}) isn't a GitHub repository")
        return False
    head = git("rev-parse", "HEAD").strip()
    targets, skipped = vouch_targets([head])
    for reason in skipped:
        print(f"not posted: {reason}")
    if not targets:
        return False
    line = post_status(cfg, repository, head, 0)
    print(line)
    return "posted" in line


def vouch_log(cfg):
    path = vouch_log_file()
    lines = path.read_text().splitlines() if path.exists() else []
    print("\n".join(lines[-20:]) if lines else "nothing has been vouched for yet")
    return True


def pre_push(cfg):
    passed = passed_for_head(cfg)
    steps = [s for s in cfg["step"] if "pre-push" in s.get("stages", [])]
    skip = {s["name"] for s in steps if s.get("tested_tree") and s["name"] in passed}
    ok, _ = run_steps(steps, tracked_files(), cfg, skip)
    ok = run_builtins(cfg, "pre-push") and ok
    if not ok:
        print("\nPush stopped. Fix the problems above, or push with --no-verify to skip the checks.")
    return ok


def run_one(cfg, name, untracked=False):
    """Runs one step on every tracked file, and with @p untracked on the untracked ones
    too. Without it, names the untracked files the step would apply to, rather than
    skipping them silently: a new file not yet added is easy to miss."""
    if name in BUILTINS:
        return BUILTINS[name](cfg)
    step = next((s for s in cfg["step"] if s["name"] == name), None)
    if step is None:
        print(f"no step {name!r}; `check.py list` lists them")
        return False
    new = [f for f in untracked_files() if matches(f, step.get("files", ["*"]))]
    ok = run_step(step, tracked_files() + (new if untracked else []), cfg)
    if new and not untracked and "{files}" in step["run"]:
        print(f"    left out, as git doesn't track them: {', '.join(new)}. Stage them (git add), "
              f"or run `python3 tools/check.py run {shlex.quote(name)} --untracked`.")
    return ok


def list_steps(cfg):
    for step in cfg["step"]:
        flags = [x for x in ("when_code", "tested_tree", "keep_going") if step.get(x)]
        print(f"{step['name']:24} {', '.join(step.get('stages', [])) or '(by hand)':22} "
              f"{' '.join(flags)}")
    for name, stages in cfg["builtin"].items():
        print(f"{name + ' (built-in)':24} {', '.join(stages) or '(by hand)'}")
    print(f"\nbuilt-in checks: tools/workflow_checks.py {workflow_checks.VERSION}")
    return True


def install_hooks(cfg):
    git("config", "core.hooksPath", ".githooks")
    print("git hooks installed: .githooks/pre-commit and .githooks/pre-push")
    return True


def main():
    args = sys.argv[1:]
    cfg = config()
    commands = {"pre-commit": pre_commit, "pre-push": pre_push, "list": list_steps,
                "hooks": install_hooks, "vouch": vouch_now, "vouch-log": vouch_log}
    commands.update({name: f for name, f in BUILTINS.items()})
    if len(args) == 2 and args[0] == "run":
        return 0 if run_one(cfg, args[1]) else 1
    if len(args) == 3 and args[0] == "run" and args[2] == "--untracked":
        return 0 if run_one(cfg, args[1], untracked=True) else 1
    if args == ["roster", "--fix"]:
        return 0 if fix_roster(cfg) else 1
    if len(args) == 3 and args[0] == "pre-push":
        # From the hook: the remote's name and URL, and git's lines on stdin.
        pushed = [tuple(line.split()) for line in sys.stdin.read().splitlines()
                  if len(line.split()) == 4]
        if not pre_push(cfg):
            return 1
        start_vouching(cfg, args[2], pushed)
        return 0
    if len(args) >= 4 and args[0] == "vouch-post":
        return 0 if vouch_post(cfg, args[1], int(args[2]), args[3:]) else 1
    if len(args) != 1 or args[0] not in commands:
        print(__doc__)
        return 2
    return 0 if commands[args[0]](cfg) else 1


if __name__ == "__main__":
    sys.exit(main())
