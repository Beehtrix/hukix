- **Changelog fragments + no pinned test count** — PRs now add a
  fragment under `changes/` instead of editing `CHANGELOG.md`, and
  the README no longer pins an exact selftest count (the guard test
  now asserts the opposite). Both shared lines made every merge
  conflict with every other open PR; fragments are collected into
  `CHANGELOG.md` at release time with
  `scripts/collect_changelog.py`, and the suite size is generated
  on demand by `scripts/check_counts.py`.
