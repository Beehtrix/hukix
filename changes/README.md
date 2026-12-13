# Changelog fragments

Every PR adds **one file here** instead of editing `CHANGELOG.md`:
name it after the feature or PR (for example
`changes/read-pdf-tool.md`) and start it with a single bullet:

```markdown
- New `example` tool (fixes #123). What it does, and the selftest
  coverage added. Do not state a running test total.
```

Two PRs adding two different files can never conflict, which is the
point: editing the shared `CHANGELOG.md` — and pinning the README
selftest count — is what made every merge conflict with every other
open PR.

At release time the maintainer collects these fragments into
`CHANGELOG.md` with `scripts/collect_changelog.py`.
