#!/usr/bin/env python3
"""Report the selftest size and verify no doc pins it by hand.

The README used to advertise an exact test count and a guard test
forced every PR to update that shared line, so every merge
conflicted with every other open PR. The count is now generated
here on demand and pinned nowhere.

Usage:
    python3 scripts/check_counts.py   # print count, exit 1 if pinned
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    with open(os.path.join(ROOT, "tests", "selftest.py"),
              encoding="utf-8") as fh:
        source = fh.read()
    count = len(re.findall(r"^    def test_", source, re.MULTILINE))
    with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as fh:
        readme = fh.read()
    block = readme[readme.index("## Development"):
                   readme.index("### Continuous integration")]
    if re.search(r"# \d+ tests", block):
        print("README pins a selftest count; remove the number "
              "(see CONTRIBUTING.md)")
        return 1
    print("selftest count (generated, pinned nowhere): %d tests" % count)
    return 0


if __name__ == "__main__":
    sys.exit(main())
