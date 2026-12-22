# Working on {{project_name}}: notes for coding agents

{{project_summary}}

This file is for an agent changing {{project_name}}. People read
[CONTRIBUTING.md](CONTRIBUTING.md) and [docs/guide/developing.md](docs/guide/developing.md);
this is the short version, with what an agent most often gets wrong. The rules below are
stated here and only here: other documents link to them.

## Where things are

| Path | What |
|---|---|
{{layout_rows}}
| `docs/guide/` | The guides: [developing.md](docs/guide/developing.md), [reviewing.md](docs/guide/reviewing.md) |
| `docs/design/` | Numbered design documents: why things are as they are ([0001](docs/design/0001-design-documents.md) says how they work) |
| `docs/roadmap.md` | What is being worked on, what comes next, and what is waiting |
| `tools/check.py`, `tools/checks.toml` | The checks the hooks and CI run |

## Build and check

```bash
{{build_commands}}
python3 tools/check.py pre-push     # everything the pre-push hook runs: run it before saying you're done
```

`tools/check.py list` shows every step. Warnings are errors, in every tool.

## Rules

Each rule ends with how it is enforced: by a check that fails, or by review.

- **A design document comes first** for a change to the architecture, {{design_triggers}},
  and for anything a reviewer would otherwise ask "why this way?" about. It lists its
  decisions, each with the options and your recommendation first, and the maintainer
  goes through them one at a time; code waits until it is accepted. Use the
  `design-doc` skill. *Review; `check.py design` checks the documents' form.*
- **Look for prior art first.** Before designing a feature, or changing one, look for
  something that already does it: {{prior_art}}. Use what fits rather than inventing.
  Record what you checked, with a link and a verdict for each, in the design document's
  "Prior art" section, or in the pull request when there is no design document.
  *Review.*
- **{{stability_rule}}** *Review.*
- **A flaky test is a timing bug.** Find what it races with, and fix that: in the code if
  users could hit the race, in the test otherwise. Never add a retry, a longer sleep or a
  looser check, and never make a test check less than its name says. *Review.*
- **Check a change by using it,** not only through unit tests: {{run_it}}. Say what you
  ran and what it showed. *Review.*
{{#rough_edges}}- **Use {{project_name}} on {{project_name}}.** {{dogfood}} When it is awkward, missing
  something or wrong along the way, say so and propose a fix rather than working around
  it, and record it with the `rough-edge` skill in [docs/rough-edges.md](docs/rough-edges.md).
  *Review.*
{{/rough_edges}}- **Output in the documentation is real.** Examples and walkthroughs show the output of
  an actual run. When the output changes, run them again; don't edit it by hand.
  *Review.*
- **Say what changed:** an entry in [CHANGELOG.md](CHANGELOG.md)'s "Unreleased"
  section, the guides the change touches, and a design document's "Implementation
  notes" when you implement one. *`check.py changelog`: a branch that changes code
  changes the changelog, unless each commit that changes code has the trailer
  `Changelog: none`; review for the rest.*
- **Project state lives in the repository,** not in an agent's memory: plans and their
  status in [docs/roadmap.md](docs/roadmap.md), decisions in design documents, what
  shipped in the changelog. A rule learnt the hard way goes in this file, or in
  [reviewing.md](docs/guide/reviewing.md#problems-we-have-actually-hit); memory is only
  for one person's preferences. Nobody else can read or review an agent's memory.
  *`check.py roadmap`: each Accepted design is linked from the roadmap; review for the
  rest.*
- **Commit and push only when asked,** on a branch, never on `{{default_branch}}`.
  Every branch that is pushed gets a pull request, merged on the forge once its checks
  pass. {{ci_note}} *`check.py branch` refuses commits on `{{default_branch}}`; branch
  protection refuses pushes to it.*

## Writing

{{writing_style}} A design document names a commit by its subject and date, in quotes:
"Add the first thing" ({{today}}).
