---
name: design-doc
description: Write a numbered design document in docs/design/, discuss it with the maintainer one decision at a time with a recommendation first, and record its implementation. Use before changing the architecture, a public API, threads or processes, or anything a reviewer would ask "why this way?" about; when asked for a design, a proposal or an RFC; and when implementing an accepted design document.
---

# Design documents

The project's `docs/design/0001-design-documents.md` says how its design documents work:
read it first, since a project may have changed the rules below. This skill is the
procedure.

## Writing one

1. **Read what exists.** The roster (`docs/design/README.md`), and every document the
   change touches: it may update or supersede one. Read the code involved too; a design
   that misdescribes the current code is the commonest failure.
2. **Look for prior art,** where `AGENTS.md` says to look: standards, specifications and
   their drafts, the libraries and tools the project already uses, how similar projects
   solved it. Actually open each source; don't rely on memory, which may be out of date.
   Record each with a link and a verdict: *used*, *not suitable* and why, or *watched*
   (a draft that may change).
3. **Take the next free number** (the highest in the roster plus one), and a short name
   in lower case: `NNNN-short-name.md`.
4. **Write it** with the header table (Status `Draft`, Created and Updated today) and
   the sections 0001 lists. Most of the work is in **Decisions**:

   ```markdown
   ### D1. Where the cache lives

   - **A (recommended): in the session.** Why, briefly.
   - B: per process. What it gives, and what it costs.
   - C: ...
   ```

   One question per decision, the options concrete enough to compare, the
   recommendation first with its reason, and what each option costs. A decision gets
   its *Decided* line only when the maintainer answers. Put the decisions in the order
   they depend on each other. Keep the "Design" section as the whole
   picture, assuming the recommendations; update it as decisions settle.
5. **Add its row to the roster** (`python3 tools/check.py roster --fix` writes it from the
   document; never edit a row by hand), and the reverse links ("Updated by", "Superseded by") to
   any document it updates or supersedes. Run `python3 tools/check.py design`.

Don't write code for it yet, beyond a spike that answers a question in a decision; say
so in the decision, and keep the spike off the main branch.

## Discussing it

Go through the decisions **one at a time,** in order. For each, give the question, your
recommendation and its reason in a few lines, and the alternatives in a line each; then
ask. Don't present the next one until this one is answered.

- Record each answer in its decision as it is given: `*Decided (YYYY-MM-DD):* A, as
  recommended`, a variant of it (A′), or what was chosen instead, and why if the
  maintainer said.
- If an answer changes later decisions, say which, and revise them before asking.
- If the maintainer pushes back, change your recommendation only for a new argument or
  evidence.

When every decision is settled, set Status to `Accepted`, update the date and the roster
(`roster --fix`), link it from `docs/roadmap.md`, and offer to commit the document on its own, "Design NNNN: <title>".

## Implementing it

- Keep the document current in the same commits as the code: the status (`Accepted`
  with which parts are done, then `Implemented`), the "Implemented in" row and the
  roster (`roster --fix`).
- After each part, ask what is left. If nothing is, the status is `Implemented` and its
  entry leaves the roadmap; a remaining phase that turned out to have nothing to do
  counts as nothing. Otherwise the roadmap says what is left, and what it waits for.
- Write **implementation notes** for whatever went differently: a decision that turned
  out wrong, a problem found in review or testing, a shortcut. Each names its commit by
  subject and date, in quotes. Don't edit the decisions or the design to match what was
  built: the design as decided is part of the record.
- A real change of design is a new document that updates or supersedes this one.
- Name commits by the subject you are about to commit with, in the same commit; not by
  hash, which doesn't exist yet and changes on rebase.

