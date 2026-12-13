#!/usr/bin/env python3
"""Validate and collect changelog fragments from changes/.

Every PR adds its own fragment file (changes/<rule-or-pr>.md) and
never edits CHANGELOG.md, so two PRs can never conflict on the
changelog. At release time the maintainer runs this script: it
inserts every fragment under "## Unreleased" in CHANGELOG.md and
deletes the fragment files.

Usage:
    python3 scripts/collect_changelog.py --check   # validate only (CI)
    python3 scripts/collect_changelog.py           # collect into CHANGELOG
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHANGES = os.path.join(ROOT, "changes")
CHANGELOG = os.path.join(ROOT, "CHANGELOG.md")
SKIP = {"README.md", ".gitkeep"}


def fragments():
    if not os.path.isdir(CHANGES):
        return []
    return sorted(name for name in os.listdir(CHANGES)
                  if name.endswith(".md") and name not in SKIP)


def validate(names):
    problems = []
    for name in names:
        with open(os.path.join(CHANGES, name), encoding="utf-8") as fh:
            text = fh.read().strip()
        if not text:
            problems.append("%s: empty fragment" % name)
        elif not text.startswith("- "):
            problems.append("%s: fragment must start with '- '" % name)
    return problems


def main(argv):
    names = fragments()
    problems = validate(names)
    if problems:
        for problem in problems:
            print(problem)
        return 1
    if "--check" in argv:
        print("changelog fragments OK: %d" % len(names))
        return 0
    if not names:
        print("no changelog fragments to collect")
        return 0
    entries = []
    for name in names:
        with open(os.path.join(CHANGES, name), encoding="utf-8") as fh:
            entries.append(fh.read().strip())
    with open(CHANGELOG, encoding="utf-8") as fh:
        changelog = fh.read()
    marker = "## Unreleased\n"
    if marker not in changelog:
        print("CHANGELOG.md has no '## Unreleased' section")
        return 1
    block = "\n" + "\n\n".join(entries) + "\n"
    changelog = changelog.replace(marker, marker + block, 1)
    with open(CHANGELOG, "w", encoding="utf-8") as fh:
        fh.write(changelog)
    for name in names:
        os.unlink(os.path.join(CHANGES, name))
    print("collected %d fragment(s) into CHANGELOG.md" % len(names))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
