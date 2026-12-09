#!/usr/bin/env python3
"""PostToolUse hook recipe: auto-format files after an edit (issue #72).

Wire it in .nexvora.json::

    {"hooks": {"PostToolUse": "python3 examples/hooks/auto-format-on-edit.py"}}

The agent sends one JSON event on stdin, e.g.::

    {"hook_event_name": "PostToolUse", "tool_name": "write_file",
     "tool_input": {"path": "app.py"}, "tool_response": "..."}

The formatter command comes from HOOK_FORMATTER (default ``black -q``)
and is run as ``<formatter...> <path>``. Set it to your formatter, e.g.
``HOOK_FORMATTER="ruff format"``. This hook is observe-only: it never
blocks a tool call, so a missing formatter or a formatter failure is
reported on stdout and the hook exits 0.
"""

import json
import os
import shlex
import shutil
import subprocess
import sys

FILE_TOOLS = ("write_file", "edit_file")


def main():
    try:
        event = json.load(sys.stdin)
    except Exception as exc:  # noqa: BLE001 - observe-only, never fail
        print("auto-format: unreadable event (%s), skipping" % exc)
        return 0
    if not isinstance(event, dict):
        return 0
    if event.get("tool_name") not in FILE_TOOLS:
        return 0
    path = (event.get("tool_input") or {}).get("path") or ""
    if not path:
        return 0
    formatter = shlex.split(os.environ.get("HOOK_FORMATTER") or "black -q")
    if not shutil.which(formatter[0]):
        print("auto-format: %s not installed, skipped formatting %s"
              % (formatter[0], path))
        return 0
    try:
        proc = subprocess.run(formatter + [path], capture_output=True,
                              text=True, timeout=45)
    except (OSError, subprocess.TimeoutExpired) as exc:
        print("auto-format: formatter failed on %s (%s)" % (path, exc))
        return 0
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()[:300]
        print("auto-format: formatter exited %d on %s: %s"
              % (proc.returncode, path, detail))
        return 0
    print("auto-format: formatted %s with %s" % (path, formatter[0]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
