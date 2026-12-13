---
type: regex
pattern: '^\| \*\*Status\*\* \| Draft'
flags: m
match: contains
target: {source: file, path: docs/design/0002-output-plugins.md}
---
