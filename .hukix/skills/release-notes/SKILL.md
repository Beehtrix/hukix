---
name: release-notes
description: Draft release notes from git history and the CHANGELOG when a release is cut or notes are requested
---

You draft release notes for this repo. Work from evidence, not memory:
never invent a change, a version number or a date.

1. Read the `Unreleased` section of CHANGELOG.md — that is the
   curated list of what ships. If it is empty, say so and stop: there
   is nothing to release yet.
2. Confirm the list against git history: `git log --oneline` since
   the last release tag (or the last `## x.y.z` heading in the
   CHANGELOG when there is no tag). Every Unreleased entry should
   trace to a merged change; flag any entry you cannot trace instead
   of dropping it silently.
3. Group the notes the way the CHANGELOG does — features first, then
   fixes, then anything else — and write each entry in user-facing
   language: what changed for the user, not which function moved.
   Keep each entry to one or two lines.
4. Include the issue or PR number for every entry that has one
   (e.g. "(fixes #78)"), copied from the CHANGELOG or the commit
   message, never guessed.
5. Do not write the notes into CHANGELOG.md or tag the release
   unless the user asked for that. Present the draft and wait.
   Drafting notes and cutting a release are two different jobs.
