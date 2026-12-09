#!/usr/bin/env python3
"""PostToolUse hook recipe: scan a file with Loophalt after an edit (issue #72).

Wire it in .nexvora.json::

    {"hooks": {"PostToolUse": "python3 examples/hooks/scan-on-write.py"}}

The agent sends one JSON event on stdin, e.g.::

    {"hook_event_name": "PostToolUse", "tool_name": "edit_file",
     "tool_input": {"path": "app.py"}, "tool_response": "..."}

The scanner is found the same way the built-in loophalt_scan tool finds
it: LOOPHALT_SCANNER, then ``loophalt.py`` in the project root, then a
``loophalt`` executable on PATH. The scan runs as ``<scanner> scan <path>
--json <tmpfile>`` with a 45s timeout (inside the 60s hook budget) and
prints a one-line summary plus critical/high findings. This hook is
observe-only: it never blocks a tool call, so a missing scanner or a
scan failure is reported on stdout and the hook exits 0.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

FILE_TOOLS = ("write_file", "edit_file")


def _find_scanner():
    env = os.environ.get("LOOPHALT_SCANNER")
    if env and Path(env).is_file():
        return env
    sibling = Path.cwd() / "loophalt.py"
    if sibling.is_file():
        return str(sibling)
    return shutil.which("loophalt")


def main():
    try:
        event = json.load(sys.stdin)
    except Exception as exc:  # noqa: BLE001 - observe-only, never fail
        print("scan-on-write: unreadable event (%s), skipping" % exc)
        return 0
    if not isinstance(event, dict):
        return 0
    if event.get("tool_name") not in FILE_TOOLS:
        return 0
    path = (event.get("tool_input") or {}).get("path") or ""
    if not path:
        return 0
    scanner = _find_scanner()
    if not scanner:
        print("scan-on-write: no Loophalt scanner found "
              "(set LOOPHALT_SCANNER), skipped %s" % path)
        return 0
    cmd = ([sys.executable, scanner] if scanner.endswith(".py")
           else [scanner])
    tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
    tmp.close()
    try:
        proc = subprocess.run(
            cmd + ["scan", path, "--json", tmp.name],
            capture_output=True, text=True, timeout=45)
    except (OSError, subprocess.TimeoutExpired) as exc:
        print("scan-on-write: scanner failed on %s (%s)" % (path, exc))
        return 0
    try:
        data = json.loads(Path(tmp.name).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        print("scan-on-write: scanner produced no report for %s "
              "(exit %d)" % (path, proc.returncode))
        return 0
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass
    findings = data.get("findings", data) if isinstance(data, dict) else data
    if not isinstance(findings, list):
        print("scan-on-write: unexpected scanner report shape for %s"
              % path)
        return 0
    print("scan-on-write: %s: %d finding(s)" % (path, len(findings)))
    for f in findings:
        if f.get("severity") in ("critical", "high"):
            print("- %s [%s] %s:%s — %s"
                  % (f.get("rule_id", "?"), f.get("severity", "?"),
                     f.get("path", "?"), f.get("line", "?"),
                     f.get("title", "")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
