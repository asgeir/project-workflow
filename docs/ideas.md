# The ideas behind project-workflow

This page says why the workflow is the way it is. What it sets up is in the
[README](../README.md); the rules themselves are in the files bootstrap writes into a
project, chiefly `AGENTS.md` and `docs/design/0001-design-documents.md`.

The workflow comes from [Sonde](https://github.com/asgeir/sonde), a C++ library built
mostly by coding agents with one maintainer, where each part was added after something
went wrong without it. Sonde's own account is
[How Sonde is made](https://github.com/asgeir/sonde/blob/master/docs/guide/how-sonde-is-made.md).

## What agents don't do on their own

A coding agent writes working code quickly. Left to itself, it doesn't:

- **remember why.** Each session starts fresh. A decision made last week, and the
  reasons for it, is gone unless it was written where the next session reads it.
- **stop before building.** Asked for a feature, it builds one, in the first shape that
  works. Whether that shape is right is a question it rarely asks first.
- **notice what it didn't touch.** A guide, a status, a table of contents or a link that
  the change made wrong stays wrong.
- **complain.** When a tool is awkward, it works around it and says nothing, so the
  same problem costs the next session the same time.

People have these failings too, and projects have long answered them with design
reviews, checklists and CI. What changes with agents is the volume of work and the
lack of memory. Each idea below is an old answer, adjusted for that.

## Write it where every session reads it

An agent's memory, a chat transcript or a maintainer's head can't be read by the next
session, a reviewer or a contributor. So everything the project needs to remember is a
file in the repository:

- **the rules** in `AGENTS.md`, which agents load in every session;
- **the decisions** in numbered design documents;
- **the plan** in `docs/roadmap.md`;
- **what changed** in `CHANGELOG.md`;
- **what went wrong** in the review guide's "Problems we have actually hit", and
  optionally `docs/rough-edges.md`.

Each fact is written once and linked from elsewhere, because a copy drifts.

## Decide first, one decision at a time

A change that a reviewer would ask "why this way?" about starts as a design document.
Its decisions are numbered, D1, D2 and on, each with the options and a recommendation
first. They are discussed one at a time, and each answer is written into the document
as it is given. Code waits until every decision is settled.

- **A recommendation first,** because the agent has just read the code and the prior
  art, and a reasoned default is quicker to judge than an open question. The maintainer
  changes it often enough to make asking worth it.
- **One at a time,** because a list of ten questions gets ten quick answers, and the one
  that changes three others is missed.
- **Prior art first:** every document says which standards, specifications and
  libraries were checked, with a verdict on each. An agent invents readily, and
  inventing what a standard already has is a cost the project then carries.

Implementing a document adds notes on what changed along the way. The design isn't
rewritten to match the code, so the reasons survive.

## Say how each rule is enforced

Every rule in `AGENTS.md` ends with how it is enforced: a named check, or *Review*. A
rule enforced only by review is one an agent can miss without anyone noticing, so
writing *Review* next to it is an admission, and an invitation to write a check.

The checks are one script, `tools/check.py`, run by the git hooks, by CI and by hand,
so a push that passes its hook passes CI. The project's own steps (format, build, test,
lint) are configured in `tools/checks.toml`. The script adds checks that don't depend
on the language, in `tools/workflow_checks.py`:

- **The design documents agree with each other:** links in both directions, a status
  from the list, implemented documents that name their commits, an index that matches.
  Documents drift quietly: the first run of this check on Sonde found 49 problems in 102
  documents.
- **A change to what ships changes the changelog,** or each commit that doesn't need
  an entry says so with a trailer.
- **No commits on the default branch.**
- **No secrets** in what is staged or in the history (gitleaks). Agents paste tokens and
  `.env` contents into files more readily than people do.
- **The links resolve.**

A tree that passed its tests at a commit isn't tested again at the push, so the hooks
stay quick enough that nobody wants to skip them.

## Use the product on itself, and write down what hurts

Where a project makes something its own developers can use, such as a tool, a library
or a service, they use it in their own work. When it is awkward, missing something or
wrong, the agent writes it down at once in `docs/rough-edges.md`, fixed or not, and
proposes a fix. An agent works around problems tirelessly; the log turns that into a
list of things to fix, found before a user finds them.

## Skills help; the files do the work

The plugin's skills (`design-doc`, `review`, `rough-edge`, `release`) carry the
procedures. But a skill is loaded only when its description matches the task, and that
isn't reliable. So the rules that must always hold are in `AGENTS.md`, and `AGENTS.md`
names the skill to use at each point.

The plugin's evals bear this out. In a project bootstrap had set up, agents wrote a
proper design document, reviewed a change and logged a rough edge just as well without
the plugin as with it: the project's own `AGENTS.md` and guides were enough. The skills
were used when they should have been, and not for a typo, but they added nothing the
files didn't already give. The workflow's value is in what bootstrap writes, and that
belongs to the project.

## What it costs

- **Ceremony.** A design document for a small change is slower than just making the
  change. The rule is for changes a reviewer would ask "why?" about. Use judgement, and
  say so in `AGENTS.md` when the project draws the line elsewhere.
- **The maintainer's time.** Discussing decisions one at a time needs someone to answer
  them. A project without a person who decides gets less from design documents.
- **Hooks that do real work.** A pre-push hook that builds and tests takes minutes. That
  is the point, but it has to stay fast enough that nobody skips it.
- **Evidence is thin.** The parts that are checks have caught real problems. Whether
  the whole makes agents produce better software is plausible, and supported by one
  project's experience, but it hasn't been measured.
