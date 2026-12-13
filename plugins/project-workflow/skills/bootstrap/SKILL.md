---
name: bootstrap
description: Set up the project workflow in a new or existing repository. It writes AGENTS.md with the rules and how each is enforced, numbered design documents, a roadmap, a changelog, guides for developing and reviewing, and one check script for the git hooks and CI. Use only when the user asks to set up or apply the workflow.
disable-model-invocation: true
---

# Setting up the workflow in a repository

This writes the workflow's files into the current repository and fits them to the
project. The files are templates in [assets/scaffold](assets/scaffold); the script
[scripts/scaffold.py](scripts/scaffold.py) fills them in from a JSON file of answers and
never overwrites a file. Do the steps in order, and don't commit: the user decides when.

## 1. Look at the repository

Find out before asking anything:

- Is it new (few or no commits) or existing? Is it a git repository at all? If not, ask
  whether to run `git init`.
- The language, build system and test runner: build files, lockfiles, CI configuration.
- The default branch (`git symbolic-ref refs/remotes/origin/HEAD`, or the current one)
  and the forge (`git remote -v`).
- Files the scaffold would write that already exist: `AGENTS.md`, `CLAUDE.md`,
  `CONTRIBUTING.md`, `CHANGELOG.md`, `docs/design/`, `docs/guide/`, `tools/check.py`. A project with a check script of its
  own may keep it, and call the built-in checks in `tools/workflow_checks.py` from it
  (each takes the root and its settings, and returns its problems); ask the user.
- Hook managers already in use: `git config core.hooksPath`, `.husky/`,
  `.pre-commit-config.yaml`, `lefthook.yml`, scripts in `.git/hooks/`. Installing this
  workflow's hooks sets `core.hooksPath`, which turns the others off.
- Rules and plans the project keeps elsewhere: an existing `CLAUDE.md` or `AGENTS.md`,
  `.cursorrules`, and the agent's memory directory for this project. They are what the
  new `AGENTS.md` and `docs/roadmap.md` should hold.

## 2. Agree the answers

[references/parameters.md](references/parameters.md) lists every key, with an example.
Propose a value for each from what you found, in one table, and ask the user to correct
it in one round. Ask outright only for what you couldn't infer: usually the prior art to
check before designing, the stability promise, and whether to keep a rough-edges log
(only for a product the project can use on itself).

Also ask which profile fits (`cpp-cmake`, `python`, `rust`, `go`, `node`, or `generic`),
if the language doesn't settle it.

The template's text is in plain English with British spelling. If the project writes
American English or another style, say so, and convert the files after writing them.

## 3. Write the files

Put the answers in a file in your scratch directory, not in the repository, then:

```bash
python3 <this skill's directory>/scripts/scaffold.py --answers <answers.json> --profile <profile> --target <repository root>
```

It prints JSON: `written` (new files), `pending` (files that already existed: the filled-in
template is under `pending_dir`, in `.git/workflow-pending/`), or an `error` naming the
missing answers. Fix the answers and run it again; it never overwrites, so a second run
is safe. Then re-wrap the paragraphs where a filled-in value made a line long.

## 4. Merge what already existed

For each pending file, compare the repository's file with the filled-in template, and
propose a merge to the user before writing it:

- **AGENTS.md / CLAUDE.md:** the project's own facts win (layout, commands, conventions).
  Add the template's rules that are missing, each ending with how it is enforced. A rule
  stated in both keeps the project's wording. If `CLAUDE.md` has content, move what is
  for every agent into `AGENTS.md` and leave `CLAUDE.md` with `@AGENTS.md` and anything
  that is only for Claude.
- **CHANGELOG.md:** keep the project's format; make sure there is an "Unreleased"
  section at the top.
- **CONTRIBUTING.md:** keep the project's text; replace any rules it restates with a
  link to `AGENTS.md#rules`, so each rule is stated once.
- **docs/design/:** if the project already numbers design documents or ADRs, keep its
  numbering and add 0001 only if no document explains the process. Make `check.py
  design` pass on the existing documents, or set `design = []` in `[builtin]` and tell
  the user why.

Delete `.git/workflow-pending/` when everything is merged.

## 5. Fit the checks to the project

`tools/checks.toml` comes from the profile. Make it the project's own:

- Set `code_paths` to the directories and files whose changes need the build and tests.
- Replace each step's command with the project's real one. Check that each tool exists
  (`command -v`, the scripts in package.json, the CMake presets) rather than assuming it.
- Make warnings errors in every step.
- Put what is fast in pre-commit (under a minute), the rest in pre-push. Mark
  `tested_tree` only on steps whose result depends on nothing but the tree.
- If CI already runs checks, make the pre-push steps the same, so a push that passes its
  hook passes CI.
- Keep the two secrets steps. They need gitleaks: if `command -v gitleaks` finds
  nothing, ask the user to install it (their package manager, or `mise use gitleaks`)
  rather than installing it yourself. If the project already scans for secrets
  (gitleaks, trufflehog, detect-secrets in another hook or in CI), use that instead and
  say so. The first run of "secrets (history)" may find old secrets: report them to the
  user, who decides whether to rotate them or list them in `.gitleaksignore`.

Then run them:

```bash
python3 tools/check.py list
python3 tools/check.py pre-push
```

A failure in the project's own code is not for this skill to fix: report it, and offer to
mark the step `stages = []` until it is fixed, saying what that leaves unchecked.

## 6. Hooks, CI and branch protection

- **Hooks:** if no other hook manager is in use, run `python3 tools/check.py hooks`. If
  one is, ask the user: replace it, or call `tools/check.py pre-commit` and `pre-push`
  from it.
- **CI:** if the project has CI, offer to add a job that runs
  `python3 tools/check.py pre-push`. On GitHub Actions:

  ```yaml
  - uses: actions/checkout@v4
    with:
      fetch-depth: 0   # the changelog check compares with the default branch; with
                       # CI=true, as GitHub sets it, it fails without one
  - uses: actions/setup-python@v5
    with:
      python-version: "3.12"
  - run: python3 tools/check.py pre-push
  ```

  (Plus whatever the steps need installed.) Write it only on the user's yes.
- **Branch protection** is a setting on the forge, and the user's to change. Tell them
  what the rules assume: changes reach the default branch only through a pull request,
  the CI job is a required check, and history is linear (rebase or squash merges).

## 7. Move project state into the repository

If step 1 found plans, status or project rules in the agent's memory or another private
place, list them for the user and propose where each goes: plans in `docs/roadmap.md`,
rules in `AGENTS.md`, problems hit in `docs/guide/reviewing.md`. Move them only on the
user's yes, and leave personal preferences in memory.

## 8. Report

Say what was written, what was merged and how, which checks pass, what is left to the
user (branch protection, CI, anything that failed), and propose committing on a branch,
such as "Set up the project workflow". Don't commit until asked.
