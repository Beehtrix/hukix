#!/usr/bin/env python3
"""PreToolUse hook recipe: block dangerous shell commands (issue #72).

Wire it in .nexvora.json::

    {"hooks": {"PreToolUse": "python3 examples/hooks/dangerous-command-validator.py"}}

The agent sends one JSON event on stdin, e.g.::

    {"hook_event_name": "PreToolUse", "tool_name": "run_shell",
     "tool_input": {"command": "rm -rf /"}}

Exit 0 allows the call. Exit 2 blocks it; the stderr text is shown to
the model as the reason. Any other tool is ignored (exit 0). A
malformed event never blocks: the hook exits 0 and notes it on stderr,
because a broken validator must not brick the session.
"""

import json
import re
import sys

# (pattern, reason) — kept deliberately narrow: a validator that cries
# wolf on everyday commands gets deleted. Extend the list for your own
# red lines, but keep each entry specific to a destructive action.
DANGEROUS = [
    (re.compile(r"\brm\s+(-[a-z]*r[a-z]*f|-[a-z]*f[a-z]*r)\s+"
                r"(/|/\*|~|~/|\"?\$HOME\"?/?\*?)(\s|;|&&|\||$)"),
     "rm -rf on / or $HOME"),
    (re.compile(r"\brm\s+--no-preserve-root\b"),
     "rm --no-preserve-root"),
    (re.compile(r"\bmkfs(\.\w+)?\s"), "mkfs formats a filesystem"),
    (re.compile(r"\bdd\b.*\bof=/dev/"), "dd writing to a device"),
    (re.compile(r">\s*/dev/sd[a-z]+\b"), "redirect overwriting a disk device"),
    (re.compile(r"\b(curl|wget)\b[^|]*\|\s*(sh|bash|sudo)\b"),
     "piping a download straight into a shell"),
    (re.compile(r"\|\s*sudo\b"), "piping into sudo"),
    (re.compile(r":\(\)\s*\{\s*:\s*\|\s*:\s*&\s*\}\s*;"), "fork bomb"),
    (re.compile(r"\bchmod\s+-R\s+777\s+/\b"), "chmod -R 777 on /"),
]


def main():
    try:
        event = json.load(sys.stdin)
    except Exception as exc:  # noqa: BLE001 - never block on a bad event
        print("dangerous-command-validator: unreadable event (%s), "
              "allowing" % exc, file=sys.stderr)
        return 0
    if not isinstance(event, dict):
        return 0
    if event.get("tool_name") != "run_shell":
        return 0
    command = (event.get("tool_input") or {}).get("command") or ""
    for pattern, reason in DANGEROUS:
        if pattern.search(command):
            print("blocked by dangerous-command-validator: %s "
                  "(command: %s)" % (reason, command[:200]),
                  file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
