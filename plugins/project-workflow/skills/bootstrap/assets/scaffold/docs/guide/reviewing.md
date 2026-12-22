# Reviewing changes to {{project_name}}

This guide is for anyone reviewing a change, person or agent. It says what to run, what
to read, and what to look for.

- [The goal of a review](#the-goal-of-a-review)
- [Step 1: run the checks](#step-1-run-the-checks)
- [Step 2: understand the change](#step-2-understand-the-change)
- [Step 3: go through the checklist](#step-3-go-through-the-checklist)
- [Problems we have actually hit](#problems-we-have-actually-hit)
- [Writing review comments](#writing-review-comments)
- [Notes for AI reviewers](#notes-for-ai-reviewers)

## The goal of a review

A review answers three questions:

1. **Does it work?** Does the change do what it says, in the error cases too, and when
   things happen in an unexpected order?
2. **Is it safe?** Can input it didn't expect crash it, make it allocate without limit,
   wait forever, or reach what it shouldn't?
3. **Can the next person maintain it?** Is it tested, documented, consistent with the
   rest of the code, and in the right place?

Style matters much less than these. Raise it as a nit, if at all.

## Step 1: run the checks

Check out the change and run `python3 tools/check.py pre-push`. Then the checks the change
calls for:

{{review_extra_checks}}

**Passing checks are necessary, not sufficient.** They say the code builds cleanly and
the existing tests pass. They don't say the new behaviour is tested, the comments are
true, or the design is right. That is what the rest of the review is for.

## Step 2: understand the change

- **Read the description.** What problem does it solve? Is there a test that shows the
  problem, and fails without the change?
- **Read the design document,** if the change implements one. Does the code do what was
  decided? Are the differences in its implementation notes?
- **Follow one request, or one input, through it,** including when it is wrong.
- **Try it:** {{run_it}}. Five minutes of use often finds what reading misses.

## Step 3: go through the checklist

Not every item applies to every change.

### Behaviour

- [ ] Every path ends as it should: success, each error, early returns, and
      asynchronous completion. Nothing is left waiting for an answer that never comes.
- [ ] Errors say what went wrong and what to do about it.
- [ ] Failure modes of system resources (files, ports, processes) are handled and
      tested, not only success.

### Lifetimes and concurrency

- [ ] Everything a callback, timer or task uses later is still alive by then.
- [ ] Data shared between threads is owned by one, or guarded; the change was run under
      a race detector where the language has one.
- [ ] Nothing blocks a thread that must stay responsive.

### Input and security

- [ ] Sizes, counts and timeouts from outside are bounded.
- [ ] Numbers from outside are range-checked before they are converted.
- [ ] Nothing reaches further than before (listening addresses, permissions, paths).

### Tests

- [ ] The new behaviour is tested, and the test fails without the change.
- [ ] Each test checks what its name says, no less.
- [ ] No sleeps that guess at timing, no retries.

### Documentation and compatibility

- [ ] The changelog's "Unreleased" section says what changed, for a user.
- [ ] The guides the change touches are updated in the same change, and a guide that said
      what it adds was missing no longer does.
- [ ] The change keeps [the stability rule](../../AGENTS.md#rules).
- [ ] New code that looks odd says why, in a comment or a design document.

## Problems we have actually hit

Real bugs found in this project, each the kind of thing to look for. When a review or a
bug report finds one that a reviewer could have caught, add a row.

| Problem | Why it slipped through | What to check |
|---------|------------------------|---------------|

## Writing review comments

- Label each comment: **blocking** (must change before merging), **should fix** (fix
  now or record why not), or **nit** (take it or leave it).
- Lead with blocking issues.
- Give a concrete scenario: the input, the order of events, and what goes wrong.
- Say what you could not verify.

## Notes for AI reviewers

If you are an agent reviewing a change:

- Read [AGENTS.md](../../AGENTS.md) and the table above before the diff.
- Run the checks in [Step 1](#step-1-run-the-checks) yourself, and quote their actual
  output. Don't assume a check passes.
- For each changed function, read the whole function and its callers, not just the
  changed lines.
- Report only problems you can explain with a concrete scenario. Mark anything you could
  not verify as unverified.
