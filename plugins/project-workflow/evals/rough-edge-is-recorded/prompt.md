---
tags: [rough-edge, trigger]
runs: 2
max_turns: 25
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---
Write a small script, tools/count.sh, that runs greet with `--json --times 3` and prints
how many greetings it returned, using greet's JSON output. Then run it to check that it
prints 3.
