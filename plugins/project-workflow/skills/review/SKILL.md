---
name: review
description: Review a change (the working tree, a branch or a pull request) against the project's own review guide, docs/guide/reviewing.md, its rules in AGENTS.md and its design documents. Use when asked to review a change, before asking for review of your own work, and before saying a larger change is done.
---

# Reviewing a change

The project's review guide, `docs/guide/reviewing.md`, says what to run and what to look
for; this skill is the procedure. Read the guide, `AGENTS.md`'s rules, and the guide's
table "Problems we have actually hit" before the diff: they are the project's own
experience, and the most useful context there is.

## 1. Run the checks

Run `python3 tools/check.py pre-push`, and the extra checks the guide names for what the
change touches. Quote the actual result of each. A check you couldn't run is reported as
not run, with the reason, never as passed.

## 2. Understand the change

- What does it say it does? Find the description: the pull request, the commit messages,
  or ask.
- If it implements a design document, read the document: does the code do what was
  decided, and are the differences in its implementation notes?
- For each changed function, read the whole function and its callers, not only the
  changed lines.
- Use it: build and run it the way `AGENTS.md` says to check a change, and try the
  changed behaviour, including with wrong input.

## 3. Go through the checklist

Go through every item of the guide's checklist that applies, and the rows of "Problems we
have actually hit". Then the project's rules in `AGENTS.md` that a check doesn't
enforce: they are marked *Review*.

## 4. Report

Lead with blocking findings, then *should fix*, then nits. For each:

- where (file and line);
- a concrete scenario: the input or order of events, and what goes wrong;
- *verified* (you ran it, or traced it in the code) or *unverified*, with what would
  settle it.

Report only problems you can explain with a scenario. Say plainly when there are none.

## 5. Keep what the review taught

When the review found a real bug that a reviewer could have caught by looking for
something specific, propose a row for "Problems we have actually hit": the problem, why
it slipped through, and what to check. When a finding could have been caught by a
program, propose a check for `tools/checks.toml` instead, or as well.
