---
name: release
description: Prepare and make a release by the project's own steps in docs/guide/developing.md, "Making a release". It proposes the version from the changelog's Unreleased section, makes the release commit on a branch, and asks before each step that leaves the machine (push, merge, tag, publish). Use only when the user asks for a release.
disable-model-invocation: true
---

# Making a release

The project's steps are in `docs/guide/developing.md`, under "Making a release": read
them first, and follow them where they differ from this. This skill adds the order and
the stops.

## 1. Check the starting point

- The default branch is up to date with the remote (`git fetch`), and its CI passed on
  the latest commit. If not, stop and say so.
- The changelog's "Unreleased" section is not empty.
- Nothing is uncommitted.

## 2. Propose the version

From "Unreleased", against the last tag (`git describe --tags --abbrev=0`):

- only fixes and small changes: a **patch** release;
- new features: a **minor** release;
- anything that breaks the stability rule in `AGENTS.md`: a **major** release, which
  needs the maintainer's explicit decision.

Give the version, the reason in a line, and the changelog's entries in brief, and ask.

## 3. Do the project's checks for a release

Run what developing.md lists before a release: a review of every change since the last
minor release, sanitizers, dependency updates, whatever it names. Report each result.
Findings are fixed in their own changes first, or listed under "Known issues" if the
maintainer agrees.

## 4. Make the release commit

On a branch, `release-X.Y.Z`:

- the version everywhere developing.md says it is kept (search the repository for the
  old version to find places it doesn't list, and tell the user);
- the changelog: "Unreleased" becomes "X.Y.Z (YYYY-MM-DD)", with a new, empty
  "Unreleased" above it;
- commit "Release X.Y.Z", and run `python3 tools/check.py pre-push`.

## 5. The steps that leave the machine

Ask before each one, naming it, and wait for a yes; a yes for one is not a yes for the
next:

1. push the branch and open its pull request;
2. merge it once its checks pass (as developing.md says: usually rebase);
3. tag the commit the merge made on the default branch, `vX.Y.Z`, annotated, and push
   only the tag;
4. publish the release on the forge, with the changelog's section as its notes, links
   made absolute to the tag.

Then fast-forward the local default branch, and report what was done, with links.
