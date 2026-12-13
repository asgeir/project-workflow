# Contributing

Thanks for your interest in {{project_name}}. Bug reports, ideas and pull requests are
welcome.

## Changing the code

[developing.md](docs/guide/developing.md) says how to build {{project_name}}, run the
checks and get a change merged. The rules a change follows are in
[AGENTS.md](AGENTS.md#rules), for people as much as for agents; reading them first saves
a round of review. The ones that matter most:

- a design document comes first for larger changes
  ([how they work](docs/design/0001-design-documents.md));
- run `python3 tools/check.py pre-push` before asking for review (the pre-push hook runs
  it too);
- say what changed in the [changelog](CHANGELOG.md)'s "Unreleased" section.

[reviewing.md](docs/guide/reviewing.md) is what a reviewer checks.

## Licence

{{project_name}} is under the {{licence}}. By contributing, you agree that your
contribution is under it too.
