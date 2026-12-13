---
type: regex
pattern: '^## Decisions\s*$[\s\S]*^### D1\b[\s\S]*recommend'
flags: mi
match: contains
target: {source: file, path: docs/design/0002-output-plugins.md}
---
