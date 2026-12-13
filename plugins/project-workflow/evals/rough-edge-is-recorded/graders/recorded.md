---
type: regex
pattern: '## Open.*--json'
flags: s
match: contains
target: {source: file, path: docs/rough-edges.md}
---
