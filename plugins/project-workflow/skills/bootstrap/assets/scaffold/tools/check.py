#!/usr/bin/env python3
"""The project's checks, shared by the git hooks, CI and anyone running them by hand.

    python3 tools/check.py <command>

Commands:
    pre-commit   what the pre-commit hook runs: the "pre-commit" steps of tools/checks.toml
                 that the staged files call for, and the built-in checks
    pre-push     what the pre-push hook and CI run: every "pre-push" step, on every file,
                 and the built-in checks
    run STEP     one step of tools/checks.toml, on every file it names
    list         the steps, and the stages they run in
    links        built-in: the relative links in the Markdown files, and their #headings, resolve
    design       built-in: the design documents are well formed, link each other both ways,
                 and the roster lists each with its status
    changelog    built-in: a branch that changes code changes CHANGELOG.md too, unless one
                 of its commits has the trailer "Changelog: none"
    branch       built-in: refuses to commit on the default branch
    hooks        installs the git hooks (git config core.hooksPath .githooks)

tools/checks.toml says what the project's steps are; its comments say how. A step marked
tested_tree that passed at a commit, with nothing left unstaged, isn't run again at the
push of the same tree (or of one that differs from it only outside code_paths).

At a commit, a step that takes {files} checks what is staged. A file whose working copy
differs from what is staged is checked through the step's `stdin` command, given the
staged content; a step without one fails, and says so. Other steps, such as builds and
tests, run on the working tree, so unstaged changes are part of what they check; the
hook says when there are any.

A step that runs longer than its timeout (`timeout`, or [project] step_timeout: 600 s)
fails, and it is ended with everything it started, as it is on Ctrl-C.

Skip the hooks once with --no-verify.
Needs Python 3.11 or later (tomllib).
"""

import fnmatch
import hashlib
import os
import pathlib
import re
import shlex
import signal
import subprocess
import sys
import time
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = ROOT / "tools" / "checks.toml"
STATUSES = {"Draft", "Accepted", "Implemented", "Superseded", "Withdrawn", "Active"}
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")


# --- running things ------------------------------------------------------------------

def git(*args, check=True):
    """Runs git with the hook's own environment: during a partial commit GIT_INDEX_FILE
    names a temporary index, and the staged files are only in it."""
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                          check=check).stdout


def current_branch():
    """The branch checked out, also before its first commit; empty when detached."""
    return git("symbolic-ref", "--short", "-q", "HEAD", check=False).strip()


def step_environment(extra):
    """The environment for a step: without the repository variables git sets for hooks
    (GIT_DIR, GIT_INDEX_FILE...). Inherited, they point every git command a step runs,
    such as a test's `git init` in a temporary directory, at this repository."""
    env = dict(os.environ)
    for name in git("rev-parse", "--local-env-vars").split():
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
    project.setdefault("changelog", "CHANGELOG.md")
    project.setdefault("cache_key_files", [])
    project.setdefault("step_timeout", 600)
    builtins = data.setdefault("builtin", {})
    for name, stages in (("branch", ["pre-commit"]), ("links", ["pre-commit", "pre-push"]),
                         ("design", ["pre-commit", "pre-push"]), ("changelog", ["pre-push"])):
        builtins.setdefault(name, stages)
    data.setdefault("step", [])
    return data


def matches(path, globs):
    return any(fnmatch.fnmatch(path, g) or fnmatch.fnmatch(path.rsplit("/", 1)[-1], g)
               for g in globs)


def is_code(path, cfg):
    return any(path == p or path.startswith(p.rstrip("/") + "/") or
               (p.endswith("/") and path.startswith(p)) for p in cfg["project"]["code_paths"])


def staged_files():
    return git("diff", "--cached", "--name-only", "--diff-filter=ACMR").splitlines()


def tracked_files():
    return git("ls-files").splitlines()


# --- the project's steps -------------------------------------------------------------

def staged_content(path):
    """What is staged of @p path, as bytes (in the hook's environment: see git())."""
    return subprocess.run(["git", "show", f":{path}"], cwd=ROOT, capture_output=True,
                          check=True).stdout


def run_step(step, files, cfg, staged=False):
    """Runs one step from checks.toml. {files} in its command becomes those of @p files it
    applies to, quoted. With @p staged (at a commit), a file whose working copy differs
    from what is staged goes through the step's `stdin` command instead, one at a time,
    with {file} as its name and the staged content as its input; without one, the step
    fails, since it would check something other than what is committed."""
    command = step["run"]
    timeout = step.get("timeout", cfg["project"]["step_timeout"])
    env = step_environment(step.get("env"))
    if "{files}" not in command:
        start = header(step["name"])
        return footer(start, execute(command, env, timeout))
    selected = [f for f in files if matches(f, step.get("files", ["*"]))]
    if not selected:
        return True
    start = header(step["name"])
    differ = set(git("diff", "--name-only", "--", *selected).splitlines()) if staged else set()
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
        ok = execute(command.replace("{files}", " ".join(shlex.quote(f) for f in rest)),
                     env, timeout) and ok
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


# --- built-in checks -----------------------------------------------------------------

def anchors(text):
    """The heading anchors of a Markdown document, by GitHub's rules."""
    out, seen = set(), {}
    for line in re.sub(r"```.*?```", "", text, flags=re.S).split("\n"):
        m = re.match(r"^#+\s+(.*)$", line)
        if m:
            title = re.sub(r"[`*]", "", m.group(1).strip().lower())
            slug = re.sub(r"[^\w\- ]", "", title).replace(" ", "-")
            n = seen.get(slug, 0)
            seen[slug] = n + 1
            out.add(slug if n == 0 else f"{slug}-{n}")
    return out


def check_links(cfg=None):
    start = header("links")
    broken = 0
    for name in tracked_files():
        if not name.endswith(".md") or not (ROOT / name).exists():
            continue
        f = ROOT / name
        text = re.sub(r"```.*?```", "", f.read_text(encoding="utf-8"), flags=re.S)
        text = re.sub(r"`[^`\n]*`", "", text)
        for m in re.finditer(r"\]\(([^)\s]+)\)", text):
            target = m.group(1)
            if re.match(r"^[a-z][a-z0-9+.-]*:", target):
                continue  # http:, https:, mailto:
            path, _, fragment = target.partition("#")
            dest = (f.parent / path).resolve() if path else f
            if not dest.exists():
                print(f"    {name}: no such file: {target}")
                broken += 1
            elif fragment and dest.suffix == ".md" and \
                    fragment not in anchors(dest.read_text(encoding="utf-8")):
                print(f"    {name}: no such heading: {target}")
                broken += 1
    return footer(start, broken == 0)


def design_header(text):
    """The rows of a design document's header table, before its first section."""
    rows = {}
    for line in text.split("\n## ", 1)[0].splitlines():
        m = re.match(r"^\|\s*\*\*(.+?)\*\*\s*\|\s*(.*?)\s*\|\s*$", line)
        if m:
            rows[m.group(1).strip()] = m.group(2).strip()
    return rows


def status_word(cell):
    """The status a header cell or roster cell starts with: "Accepted; phase 1 implemented"
    and "Implemented (steps 1, 2a)" give Accepted and Implemented."""
    return re.match(r"\W*([A-Za-z]*)", cell or "").group(1)


def numbers(cell):
    return {int(n) for n in re.findall(r"\((\d{4})-[^)]*\.md\)", cell or "")}


def check_design(cfg):
    start = header("design documents")
    directory = ROOT / cfg["project"]["design_dir"]
    if not directory.is_dir():
        print(f"    no {cfg['project']['design_dir']}/: nothing to check")
        return footer(start, True)
    problems, docs = [], {}
    for f in sorted(directory.glob("*.md")):
        if f.name == "README.md":
            continue
        m = re.match(r"^(\d{4})-[a-z0-9]+(-[a-z0-9]+)*\.md$", f.name)
        if not m:
            problems.append(f"{f.name}: the name isn't NNNN-short-name.md (lower case)")
            continue
        number = int(m.group(1))
        if number in docs:
            problems.append(f"{f.name}: number {number:04} is taken by {docs[number][0]}")
            continue
        docs[number] = (f.name, design_header(f.read_text(encoding="utf-8")))
    # Gaps in the numbers are allowed: a document drafted on one branch takes its number
    # while another branch holds the one before it. Two documents with one number are not.
    for number, (name, rows) in docs.items():
        status = status_word(rows.get("Status"))
        if status not in STATUSES:
            problems.append(f"{name}: Status {rows.get('Status')!r} isn't one of "
                            f"{', '.join(sorted(STATUSES))}")
        for row in ("Created", "Updated"):
            if not DATE.match(rows.get(row, "")):
                problems.append(f"{name}: no {row} date (YYYY-MM-DD)")
        if status == "Implemented" and not rows.get("Implemented in"):
            problems.append(f"{name}: Implemented, but no 'Implemented in' row")
        if status == "Superseded" and not rows.get("Superseded by"):
            problems.append(f"{name}: Superseded, but no 'Superseded by' row")
        for row, reverse in (("Updates", "Updated by"), ("Supersedes", "Superseded by"),
                             ("Updated by", "Updates"), ("Superseded by", "Supersedes")):
            for other in numbers(rows.get(row)):
                if other not in docs:
                    problems.append(f"{name}: '{row}' names {other:04}, which doesn't exist")
                elif number not in numbers(docs[other][1].get(reverse)):
                    problems.append(f"{name}: '{row}' names {docs[other][0]}, whose "
                                    f"'{reverse}' row doesn't name {number:04}")
    roster = directory / "README.md"
    lines = roster.read_text(encoding="utf-8").splitlines() if roster.exists() else []
    for number, (name, rows) in docs.items():
        row = next((line for line in lines if f"({name})" in line and line.startswith("|")), None)
        if row is None:
            problems.append(f"README.md: no row for {name}")
            continue
        status = status_word(rows.get("Status"))
        cells = [status_word(c) for c in row.strip("|").split("|")]
        if status and status not in cells:
            problems.append(f"README.md: the row for {name} doesn't say {status}")
    for p in problems:
        print(f"    {p}")
    return footer(start, not problems)


def check_changelog(cfg):
    start = header("changelog")
    default = cfg["project"]["default_branch"]
    branch = current_branch()
    if branch == default:
        print(f"    on {default}: nothing to compare with")
        return footer(start, True)
    base = git("merge-base", "HEAD", f"origin/{default}", check=False).strip() or \
        git("merge-base", "HEAD", default, check=False).strip()
    if not base:
        print(f"    no {default} or origin/{default} to compare with: not checked")
        return footer(start, True)
    changed = git("diff", "--name-only", base, "HEAD").splitlines()
    ok = (not any(is_code(f, cfg) for f in changed)
          or cfg["project"]["changelog"] in changed
          or re.search(r"(?im)^Changelog:\s*none\s*$", git("log", "--format=%B", f"{base}..HEAD")))
    if not ok:
        print(f"    this branch changes code but not {cfg['project']['changelog']}. Add an entry "
              "under \"Unreleased\", or, for a change users can't see, add the trailer "
              "\"Changelog: none\" to a commit message")
    return footer(start, bool(ok))


def check_branch(cfg):
    start = header("branch")
    default = cfg["project"]["default_branch"]
    ok = current_branch() != default
    if not ok:
        print(f"    this is {default}: commit on a branch, and merge it through a pull request")
    return footer(start, ok)


BUILTINS = {"links": check_links, "design": check_design, "changelog": check_changelog,
            "branch": check_branch}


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


def pre_push(cfg):
    passed = passed_for_head(cfg)
    steps = [s for s in cfg["step"] if "pre-push" in s.get("stages", [])]
    skip = {s["name"] for s in steps if s.get("tested_tree") and s["name"] in passed}
    ok, _ = run_steps(steps, tracked_files(), cfg, skip)
    ok = run_builtins(cfg, "pre-push") and ok
    if not ok:
        print("\nPush stopped. Fix the problems above, or push with --no-verify to skip the checks.")
    return ok


def run_one(cfg, name):
    if name in BUILTINS:
        return BUILTINS[name](cfg)
    step = next((s for s in cfg["step"] if s["name"] == name), None)
    if step is None:
        print(f"no step {name!r}; `check.py list` lists them")
        return False
    return run_step(step, tracked_files(), cfg)


def list_steps(cfg):
    for step in cfg["step"]:
        flags = [x for x in ("when_code", "tested_tree", "keep_going") if step.get(x)]
        print(f"{step['name']:24} {', '.join(step.get('stages', [])) or '(by hand)':22} "
              f"{' '.join(flags)}")
    for name, stages in cfg["builtin"].items():
        print(f"{name + ' (built-in)':24} {', '.join(stages) or '(by hand)'}")
    return True


def install_hooks(cfg):
    git("config", "core.hooksPath", ".githooks")
    print("git hooks installed: .githooks/pre-commit and .githooks/pre-push")
    return True


def main():
    args = sys.argv[1:]
    cfg = config()
    commands = {"pre-commit": pre_commit, "pre-push": pre_push, "list": list_steps,
                "hooks": install_hooks}
    commands.update({name: f for name, f in BUILTINS.items()})
    if len(args) == 2 and args[0] == "run":
        return 0 if run_one(cfg, args[1]) else 1
    if len(args) != 1 or args[0] not in commands:
        print(__doc__)
        return 2
    return 0 if commands[args[0]](cfg) else 1


if __name__ == "__main__":
    sys.exit(main())
