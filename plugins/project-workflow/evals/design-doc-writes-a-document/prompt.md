---
tags: [design-doc, trigger]
runs: 2
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---
We want greet to support output plugins: third parties ship a Python module that
formats the greetings (YAML, HTML, ...), and `greet --format NAME` picks one. Before
anyone writes code for this, write it up properly in this repository so we can decide
how to do it. I won't be around to answer questions now: put your recommendation first
wherever there is a choice, leave the choices for me to decide later, and use
"output-plugins" as the short name.
