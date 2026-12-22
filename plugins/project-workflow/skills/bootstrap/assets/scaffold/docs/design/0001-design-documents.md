# 0001: Design documents

| | |
|---|---|
| **Status** | Active |
| **Created** | {{today}} |
| **Updated** | {{today}} |
| **Related** | Every document in [this directory](README.md) |

## Summary

{{project_name}} records its designs as numbered documents in `docs/design/`, in the
style of RFCs:
- each one has a permanent number, a status and links to the documents it updates or
  replaces;
- it says what was decided, the options that were rejected, and why;
- once it is implemented, it also says what changed while it was being implemented.

This document says how they work.

## Why

The guides describe how {{project_name}} works *now*, and they change with the code. That
loses the *why*: the alternatives that were rejected, the bugs that shaped a design, the
reason odd-looking code is the way it is. Design documents keep that, permanently and in
one place, so a contributor, a reviewer or an agent can find out why before changing
something.

## When to write one

- **Before** building a feature that changes the architecture, {{design_triggers}}, or
  that a reviewer would otherwise ask "why this way?" about.
- **After the fact,** for something already built without one, when a future contributor
  would need its reasoning.
- **Not** for bug fixes, small changes that follow an existing pattern, or documentation.
  Those are recorded in the commit message and, when they teach something, in
  [reviewing.md, "Problems we have actually hit"](../guide/reviewing.md#problems-we-have-actually-hit).

## The file

- **Name:** `NNNN-short-name.md`, in lower case. The number is the next free one. It is
  never reused, and the file is never renumbered or deleted.
- **Header:** a table with these rows. Leave out link rows that would be empty.

  | Row | Meaning |
  |-----|---------|
  | Status | One of the statuses below |
  | Created | Date the document was first written (YYYY-MM-DD) |
  | Updated | Date of the last change |
  | Implemented in | The commits that implemented it, by subject and date |
  | Updates | Earlier documents this one changes in part |
  | Updated by | Later documents that change this one in part |
  | Supersedes | Earlier documents this one replaces |
  | Superseded by | Later documents that replace this one |
  | Related | Other documents worth reading alongside |

- **Sections**, in this order. Leave out the ones that don't apply.
  1. **Summary:** a paragraph.
  2. **Motivation:** the problem, the goals and the non-goals.
  3. **Prior art:** what already exists for this, and what {{project_name}} takes from
     it (see [below](#prior-art)).
  4. **Decisions:** numbered, D1, D2 and on. Each gives the question, the options, and
     the recommendation first, with its reason. When a decision is settled, it says
     how, and on what date (see [below](#decisions)).
  5. **Design:** what was decided, as one whole. Concrete: APIs, data, rules.
  6. **Alternatives considered:** whole approaches that were rejected, and why.
  7. **Implementation notes:** what changed while it was being implemented, and after
     (review findings, test discoveries), each with its commit. This is the part RFCs
     usually lack, and the most useful one later.
  8. **Open questions.**
  9. **References:** the code, tests and guides involved.

## Decisions

Each choice the design has to make is a decision of its own, numbered D1, D2 and on, so
that "D3" can be named in a review or a commit without ambiguity:

```markdown
### D3. Where the cache lives

- **A (recommended): in the build directory.** Why, briefly.
- B: in the user's cache directory. What it gives, and what it costs.

*Decided (YYYY-MM-DD):* A, as recommended.
```

The recommended option comes first and says so. The *Decided* line is added when the
decision is settled, with the answer as it was given: the option, a variant of it (A′),
or what the discussion changed, and why.

## Discussing a document

The maintainer goes through the decisions one at a time, in order, recommendation first.
For each one, they accept the recommendation, pick another option, or ask for more. Record
the answer in the decision as it is given. When every decision is settled, the status
becomes Accepted, and the code can start. A decision that changes during the
implementation is recorded in the implementation notes, not by editing the decision.

## Prior art

Before designing a feature, or changing one, look for something that already does it:
{{prior_art}}. Use what fits, rather than inventing a shape of {{project_name}}'s own.

The section lists what was checked, each with a link and a verdict: *used*; *not
suitable*, and why; or *watched*, for a draft that may change. A change too small for a
design document says the same in its pull request.

## Statuses

| Status | Meaning |
|--------|---------|
| Draft | Being written or discussed; not agreed |
| Accepted | Agreed; not (fully) implemented. Say which parts are done, and in [the roadmap](../roadmap.md) what is left; with nothing left, it is Implemented |
| Implemented | Built as described, or with the changes in its implementation notes |
| Superseded | Replaced by a later document (see "Superseded by") |
| Withdrawn | Abandoned; kept for the record, with the reason |
| Active | For process documents like this one |

## Naming commits

Name a commit by its **subject and date**, in quotes: "Add the first thing" ({{today}}).
Not by its hash:
- A hash only exists once the commit does, so a document can't name the commit it is
  part of.
- A hash changes when a commit is rebased, amended or squashed. The subject usually
  survives; a squash merge may add the pull request's number, as in "Add the first
  thing (#12)", and `git log --grep` still finds it.

So write the subject you are about to commit with, in the same commit. To find it:
`git log --grep="<subject>"`, or `git log -- <document>` for the document's history.

## Changing a document

- **Before it is accepted:** edit freely, and update the date.
- **Once accepted and while implemented:** change the status, the "Implemented in" row
  and the implementation notes. Fix mistakes and add clarifications. Don't rewrite the
  design to match what was built; record the difference in the implementation notes.
  The design as decided is part of the record.
- **A real change of design:** write a new document. It "updates" the old one (a change
  to one part) or "supersedes" it (a replacement). Add the reverse link ("Updated by" or
  "Superseded by") to the old one.
- **Links** go both ways, and are relative (`0002-something.md`).

`python3 tools/check.py design` checks the names, that no number is used twice, the
statuses and dates, that links go both ways, and that [README.md](README.md) has every
document's row as the document says. `python3 tools/check.py roster --fix` writes the
rows: edit a status in its document, never in the roster. It allows gaps in the numbers: a document drafted on one branch
may take its number while another branch holds the one before it.

## Implementation notes

- [README.md](README.md) in this directory lists every document. Add yours in the same
  change, with `python3 tools/check.py roster --fix`.
