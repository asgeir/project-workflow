---
name: rough-edge
description: Record something awkward, missing or wrong in the project's own product, found while using it in the project's own work, in docs/rough-edges.md, and propose a fix. Use as soon as you hit one, instead of quietly working around it, and when one is fixed.
---

# Recording a rough edge

A project that uses its own product in its own work (to check changes, investigate
failures, write tests) hits its rough edges before its users do, but only if each one is
written down when it is hit. A workaround that isn't recorded is a rough edge a user
will hit next. This applies to the project's product, not to third-party tools.

## When you hit one

1. **Stop working around it silently.** Tell the user what happened, in a line or two.
2. **Add an entry at the top of "Open"** in `docs/rough-edges.md`:

   ```markdown
   - **YYYY-MM-DD: <what is wrong, as a short sentence>.** What you were doing, what
     happened, and the exact command or call that showed it. A fix, if one is clear:
     what to change, and where.
   ```

   Keep what showed it exact, so the entry can be reproduced. If more evidence turns up
   later (a second case, a measurement), add it to the same entry.
3. **Propose a fix** to the user. A small one may be fixed in the change at hand, if the
   user agrees. One that needs a design goes in a design document (the `design-doc`
   skill), and the entry links to it.
4. Carry on with the task, by a workaround if you must, and say which.

## When one is fixed

Move the entry from "Open" to the top of "Fixed", and add the fixing commit's subject
and date, in quotes. If the fix only helps, without settling it, leave it open and add
what changed and what is left.
