# project-workflow

A Claude Code plugin that sets up a way of working on a project with coding agents, and
the procedures that go with it. It was extracted from [Sonde](https://github.com/asgeir/sonde),
with the parts specific to Sonde left out.

## What the workflow is

- **Design documents first.** A change to the architecture, a public API, threads or
  processes, or anything a reviewer would ask "why this way?" about, starts with a
  numbered document in `docs/design/`. It lists its decisions, each with the options and
  a recommendation, and is discussed one decision at a time. Code waits until it is
  accepted. Implementing it records what changed along the way, without rewriting the
  design.
- **Prior art before invention.** Every design document says what existing standards,
  specifications and libraries were checked, with a link and a verdict for each.
- **One check script** (`tools/check.py`) for the hooks, CI and running by hand. The
  project's own steps (format, build, test, lint) are in `tools/checks.toml`; the script
  adds checks that don't depend on the language: links, design
  documents and their roster, that an accepted design is on the roadmap, the changelog,
  and no commits on the default branch. Those are in
  `tools/workflow_checks.py`, the same file in every project, which a project with a
  check script of its own can call instead. A tree that passed its tests at a
  commit isn't tested again at the push.
- **Rules say how they are enforced:** by a check, or by review. They are stated once,
  in `AGENTS.md`, which every agent loads; the other documents link to it.
- **Project state is in the repository:** the roadmap, design documents and the
  changelog, not an agent's private memory.
- **What went wrong is kept:** "Problems we have actually hit" in the review guide, and
  optionally a log of rough edges found while using the product on itself.

Why each of these, what they cost, and what the evidence says:
[The ideas behind project-workflow](docs/ideas.md).

## The skills

| Skill | What it does | Started by |
|---|---|---|
| `bootstrap` | Asks about the project, then writes the scaffolding into a new or existing repository | You only (`/project-workflow:bootstrap`) |
| `design-doc` | Writes a design document, discusses it decision by decision, and records its implementation | You or the agent |
| `review` | Reviews a change against the project's review guide | You or the agent |
| `release` | Prepares a release from the changelog, and asks before each step that leaves the machine | You only (`/project-workflow:release`) |
| `rough-edge` | Records something awkward, missing or wrong in the project's rough-edges log | You or the agent |

Skills are loaded when their description matches the task, and that isn't reliable. So
the rules that must always hold are in the generated `AGENTS.md`, which is loaded in
every session, and `AGENTS.md` names the skill to use at each point.

## Installing

```bash
claude plugin marketplace add asgeir/project-workflow
claude plugin install project-workflow@project-workflow
```

Or from a clone, to try a change before pushing it:
`claude plugin marketplace add /path/to/project-workflow`.

Then, in the repository to set up: `/project-workflow:bootstrap`.

## What bootstrap writes

| File | What |
|---|---|
| `AGENTS.md`, `CLAUDE.md` | The rules and the layout, for agents; `CLAUDE.md` imports `AGENTS.md` |
| `CONTRIBUTING.md` | For people; links to the rules |
| `CHANGELOG.md` | With an "Unreleased" section |
| `docs/design/0001-design-documents.md`, `docs/design/README.md` | How design documents work, and the roster |
| `docs/roadmap.md` | What is being worked on, next and later |
| `docs/guide/developing.md` | Building, the checks and hooks, branches, releases |
| `docs/guide/reviewing.md` | What a reviewer checks, and the problems the project has hit |
| `docs/rough-edges.md` | Optional: rough edges found using the product on itself |
| `tools/check.py`, `tools/workflow_checks.py`, `tools/checks.toml`, `.githooks/` | The checks, and the hooks that run them |

It never overwrites a file. Where one exists, it says so, and the skill merges the two
by hand with you.

## Developing the plugin

```bash
python3 tests/check_plugin.py
```

checks the skills against the Agent Skills format, scaffolds a project into a temporary
repository and runs its checks there. It needs git, Python 3.11 or later and gitleaks.

**The skills have evals** in `plugins/project-workflow/evals/`: each case sets up a small
project (Greet, in `evals/_fixture/`) with the plugin's own bootstrap script, gives an
agent a task, and grades what it did, with and without the plugin. They check that
`design-doc`, `review` and `rough-edge` are used when they should be and not for a
typo, and that the work comes out as the workflow says: a draft design document with
decisions and a roster row, a review that finds a planted bug and the missing changelog
entry, a rough edge written down. They cost about $5 a run, so run them after changing
a skill, not on every commit:

```bash
cd plugins/project-workflow
claude plugin eval . --scaffold --trust-plugin --no-publish --allow-tools Bash Write Edit -j 4
```

`--scaffold` runs each case's `scaffold.sh`, which sets up the project; the reports stay
local with `--no-publish`. A skill that asks the user something can't be tested here:
the evals have no simulated user, so the cases tell the agent not to wait for answers.

**`tools/workflow_checks.py` is versioned,** because projects copy it unchanged and
need to see when their copy is behind. Its `VERSION` is the plugin version in which it
last changed (`python3 tools/workflow_checks.py` prints it, and `check.py list` shows
it). A change to the file needs a new `VERSION`, at most the plugin's own version in
`plugin.json`, and a line in `tests/workflow_checks.lock` with the file's SHA-256:
the test fails if the file changes under a version it already had.

## Licence

The plugin is under the MIT licence: see [LICENSE](LICENSE).

The templates and profiles that bootstrap copies into a project, everything under
[`skills/bootstrap/assets/`](plugins/project-workflow/skills/bootstrap/assets/), are
under [MIT No Attribution](plugins/project-workflow/skills/bootstrap/assets/LICENSE)
as well: once written into a project, they are that project's own files, under its
licence, and need no notice of where they came from.
