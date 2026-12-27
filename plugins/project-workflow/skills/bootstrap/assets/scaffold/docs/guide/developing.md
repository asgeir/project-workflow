# Developing {{project_name}}

How to build {{project_name}}, run its checks, and get a change merged. The rules a change
follows are in [AGENTS.md](../../AGENTS.md#rules); this guide says how.

- [Set up](#set-up)
- [Build and test](#build-and-test)
- [The checks and the git hooks](#the-checks-and-the-git-hooks)
- [Branches and pull requests](#branches-and-pull-requests)
- [Making a release](#making-a-release)

## Set up

{{setup}}

Then install the git hooks:

```bash
python3 tools/check.py hooks
```

## Build and test

```bash
{{build_commands}}
```

## The checks and the git hooks

`tools/check.py` runs every check, for the git hooks, for CI and by hand. The project's
own steps (formatting, the build, the tests, the linters) are in `tools/checks.toml`.
`python3 tools/check.py list` shows them, and the stages they run in.

- **pre-commit** runs the steps the staged files call for: formatting for the files being
  committed, and the build and fast tests when code is staged. A documentation-only
  commit takes seconds. It also refuses a commit on `{{default_branch}}`, and checks
  links and design documents when they are staged.
- **pre-push** runs every pre-push step on every file, and the built-in checks: links,
  design documents, and that a branch changing code changes the changelog. CI runs
  `python3 tools/check.py pre-push` too, so a push that passes its hook passes CI's
  checks on the same platform. There (where `CI=true`), the changelog check fails
  when it has no default branch to compare with, rather than skipping itself.
- **The built-in checks** are in `tools/workflow_checks.py`, which is the same in every
  project that uses this workflow. Change it in the project-workflow plugin, and copy
  it here, so that a fix reaches every project.
- **A tree that passed at a commit isn't tested again at the push.** When the pre-commit
  steps marked `tested_tree` pass and nothing is left unstaged, the tree is recorded. A
  push of the same tree, or of one that differs only outside `code_paths` (a
  documentation commit after a tested one), skips those steps.
- **At a commit, the file checks see what is staged.** A step with a `fix` command, such
  as formatting, first fixes the staged files whose working copy is what is staged, and
  stages the result: a new file needn't be formatted by hand first. A file with unstaged
  changes isn't fixed, since that would commit them. The step checks it through its
  `stdin` command, given the staged content; a step without one fails for such a file and
  says so: stage it, or set the rest aside with `git stash --keep-index`.
- **Builds and tests see the working tree.** Unstaged changes are part of what they
  check; the hook says when there are any. Stashing them for the hook instead would risk
  losing work when the stash fails to apply.
- **Every step has a timeout,** 600 s unless `step_timeout` or the step's `timeout` says
  otherwise. A step that runs over fails, and is ended with everything it started, as it
  is on Ctrl-C; so is anything a step leaves running when it finishes.
- **Skip the hooks once** with `git commit --no-verify` or `git push --no-verify`, for
  a work-in-progress commit on your own branch. CI runs the checks anyway.
- **Vouching, when `checks.toml` has a `[vouch]` table.** A push whose checks pass, on
  the platform the table names, posts a commit status to GitHub (`context`, such as
  `macos-local`) for each pushed commit whose tree is the one checked, with nothing left
  uncommitted. Branch protection can then require that status in place of a hosted
  runner that is slow to come. A process in the background posts it once GitHub has the
  commit, through `gh`, signed in with write access; `python3 tools/check.py vouch-log`
  shows how it went. After a push with `--no-verify`, `python3 tools/check.py vouch`
  checks and posts for `HEAD`. Your machine vouches, not a clean one: keep a hosted run
  on the default branch to catch what only your machine has.

  **Only commits pushed from your machine get the status.** A commit GitHub makes itself
  has none, and branch protection then blocks the pull request, with nothing failed to
  show why: "Update branch" on a pull request, a merge made in its conflict editor, and
  a suggestion committed from a review. To bring a pull request's branch up to date,
  merge the default branch into it on your machine and push: the hook checks the merge
  and vouches for it. If GitHub made the commit already, run `python3 tools/check.py
  vouch` on your machine with the branch checked out at that commit.

Run one step with `python3 tools/check.py run NAME`, such as `run "fix format"`. It
runs on the files git tracks, and names the untracked ones it leaves out; `run NAME
--untracked` takes them too.

### The fields of checks.toml

```toml
[project]
default_branch = "{{default_branch}}"  # the branch nobody commits on directly
code_paths = ["src/"]           # prefixes whose changes need the build, tests and a changelog entry
design_dir = "docs/design"      # the numbered design documents
changelog = "CHANGELOG.md"
cache_key_files = []            # files whose change makes earlier results stale
step_timeout = 600              # seconds a step may run

[builtin]                       # the stages of the built-in checks; [] runs one only by hand
branch = ["pre-commit"]
links = ["pre-commit", "pre-push"]
design = ["pre-commit", "pre-push"]
roadmap = ["pre-push"]         # not at a commit: a design is accepted before its code
changelog = ["pre-push"]

[[step]]
name = "format"                 # its name in the output and in `check.py run`
run = "formatter --check {files}"   # a shell command; {files} becomes the files it applies to
stdin = "formatter --check --stdin-name {file} -"  # the same, on one file's staged content
fix = "formatter {files}"       # at a commit, fixes the wholly staged files first, and stages them
files = ["*.ext"]               # at a commit, the step runs only if a staged file matches
stages = ["pre-commit", "pre-push"] # or [] for a step run only by hand
when_code = false               # at a commit, run only if a file under code_paths is staged
tested_tree = false             # skip at the push when it passed at a commit of this tree
keep_going = true               # a failure doesn't stop the steps after it
env = {}                        # environment variables for the step
keep_git_env = false            # keep git's hook variables, for a step that reads the index
timeout = 600                   # seconds, instead of step_timeout
```

Keep pre-commit under a minute. A check that is slow, or needs something not everyone
has (a container, a sanitizer build), goes in pre-push, or in a step run by hand and
named in [reviewing.md](reviewing.md#step-1-run-the-checks) for the changes that need it.

### Adding a check

When a rule can be checked by a program, add it as a step rather than relying on review,
and say so after the rule in [AGENTS.md](../../AGENTS.md#rules). A check that fails says
what is wrong and how to fix it.

## Branches and pull requests

- Work on a branch; `{{default_branch}}` is protected, and changes reach it only through a
  pull request whose checks pass.
- Open the pull request at the branch's first push, so CI and reviews see it.
- Merge with "Rebase and merge", or "Squash and merge" when the branch has merge commits
  in it.
- {{ci_note}}

## Making a release

Releases are made from `{{default_branch}}`, once its CI passes.

1. **Choose the version** from the changelog's "Unreleased" section: only fixes make a
   patch release; new features a minor one; anything that breaks
   [the stability rule](../../AGENTS.md#rules) a major one.
2. **Review every change since the last minor release,** for a minor or major release:
   bugs, races, lifetimes, not style. Fix what it finds, or list it under "Known issues".
3. **Make the release commit,** "Release X.Y.Z", on a branch: the version wherever it is
   kept, and the changelog's "Unreleased" heading changed to "X.Y.Z (date)" with a new,
   empty "Unreleased" above it.
4. **Merge it, then tag it.** Merge its pull request once its checks pass, then tag the
   commit it made on `{{default_branch}}` `vX.Y.Z`, annotated, and push only the tag.
5. **Publish the release** on the forge, with the changelog's section as its notes.

{{release_steps}}
