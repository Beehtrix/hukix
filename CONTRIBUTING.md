# Contributing to Hukix

Thanks for helping build Hukix. The agent is a single Python file
(`hukix.py`) with zero dependencies — contributions should keep it
that way: standard library only.

## Getting started

```bash
git clone https://github.com/loophalt/hukix
cd hukix
python3 -m unittest tests.selftest   # must pass before you open a PR
```

## Pull requests

- One feature or one fix per PR; small PRs get reviewed the same day.
- Add selftest coverage for what you change, in `tests/selftest.py`.
- Add a changelog fragment: one new file `changes/<name>.md`
  starting with a single `- ` bullet (see `changes/README.md`).
  Do **not** edit `CHANGELOG.md` — fragments are collected into it
  at release time with `scripts/collect_changelog.py`.
- Do **not** pin or update test counts in the README or changelog
  ("N tests", "N total"). The suite size is generated on demand by
  `scripts/check_counts.py` and pinned nowhere. Shared count lines
  are what used to make every merge conflict with every other
  open PR.
- If you add a tool, add its row to the README Tools table (a
  selftest checks the table against the tool specs in code).

By contributing you agree that your contribution is licensed under
the project's MIT license.
