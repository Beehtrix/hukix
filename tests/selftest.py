#!/usr/bin/env python3
"""Selftest for Loophalt Agent — no network, no API key needed.

A scripted mock provider drives the real agent loop and the real tools:
it writes an insecure file, scans it with a fake Loophalt scanner, fixes
the finding with edit_file, re-scans clean, and finishes. Unit checks
cover the path-escape guard, edit_file uniqueness, grep and shell
approval.

Run: python3 -m unittest tests.selftest   (from the repo root)
  or: python3 tests/selftest.py
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import loophalt_agent as la


class ScriptedProvider:
    """Returns a fixed script of responses, one per chat() call."""

    name = "mock"

    def __init__(self, script):
        self.script = list(script)
        self.calls = 0

    def chat(self, system, messages):
        self.calls += 1
        if not self.script:
            return {"text": "(script exhausted)", "tool_calls": []}
        return self.script.pop(0)


def call(cid, name, args):
    return {"id": cid, "name": name, "args": args}


FAKE_SCANNER = '''#!/usr/bin/env python3
import json, sys
# argv: scan <target> --json <outfile>
target, outfile = sys.argv[2], sys.argv[4]
findings = []
p = Path = None
import pathlib
for f in pathlib.Path(target).rglob("*.py"):
    for i, line in enumerate(f.read_text().splitlines(), 1):
        if "eval(" in line:
            findings.append({"rule_id": "EVAL001", "severity": "critical",
                             "title": "eval() on dynamic input",
                             "path": str(f), "line": i, "snippet": line.strip()})
json.dump({"findings": findings}, open(outfile, "w"))
'''


class AgentLoopTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        # the fake scanner lives OUTSIDE the project root — its own source
        # contains the literal text it scans for, so it must not be scanned
        self.scan_tmp = tempfile.TemporaryDirectory()
        self.scanner = Path(self.scan_tmp.name) / "fake_loophalt.py"
        self.scanner.write_text(FAKE_SCANNER)
        self.printed = []
        self.ctx = la.Context(self.root, auto_yes=True, scanner=str(self.scanner),
                              print_fn=self.printed.append)

    def tearDown(self):
        self.tmp.cleanup()
        self.scan_tmp.cleanup()

    def test_full_loop_write_scan_fix_rescan(self):
        script = [
            {"text": "Writing the file.", "tool_calls": [
                call("1", "write_file", {"path": "app.py",
                                         "content": "x = eval(input())\n"})]},
            {"text": "Scanning it.", "tool_calls": [
                call("2", "loophalt_scan", {"path": "."})]},
            {"text": "Fixing the finding.", "tool_calls": [
                call("3", "edit_file", {"path": "app.py",
                                        "old_text": "x = eval(input())",
                                        "new_text": "x = int(input())"})]},
            {"text": "Re-scanning.", "tool_calls": [
                call("4", "loophalt_scan", {"path": "."})]},
            {"text": "Done — eval removed, scan clean.", "tool_calls": []},
        ]
        provider = ScriptedProvider(script)
        messages = []
        final = la.agent_turn(provider, self.ctx, messages, "write app.py that reads a number")
        self.assertEqual(final, "Done — eval removed, scan clean.")
        self.assertEqual((self.root / "app.py").read_text(), "x = int(input())\n")
        tool_results = [m["content"] for m in messages if m["role"] == "tool"]
        self.assertTrue(any("EVAL001" in r for r in tool_results),
                        "first scan must report EVAL001: %r" % tool_results)
        self.assertTrue(any("0 findings" in r for r in tool_results),
                        "second scan must be clean: %r" % tool_results)
        self.assertEqual(provider.calls, 5)

    def test_scan_unavailable_is_honest(self):
        ctx = la.Context(self.root, auto_yes=True, scanner=None,
                         print_fn=self.printed.append)
        # point the finder at nothing: no env, no sibling, no PATH entry
        old = os.environ.pop("LOOPHALT_SCANNER", None)
        try:
            result = la.run_tool(ctx, "loophalt_scan", {"path": "."})
        finally:
            if old is not None:
                os.environ["LOOPHALT_SCANNER"] = old
        if "not found" in result:
            self.assertIn("NOT scanned", result)


class ToolTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.ctx = la.Context(self.root, auto_yes=True, print_fn=lambda s: None)

    def tearDown(self):
        self.tmp.cleanup()

    def test_path_escape_blocked(self):
        result = la.run_tool(self.ctx, "read_file", {"path": "../secret.txt"})
        self.assertIn("escapes the project root", result)

    def test_write_and_read_roundtrip(self):
        la.run_tool(self.ctx, "write_file", {"path": "a/b.py", "content": "one\ntwo\n"})
        out = la.run_tool(self.ctx, "read_file", {"path": "a/b.py"})
        self.assertIn("1\tone", out)
        self.assertIn("2\ttwo", out)

    def test_edit_requires_unique_match(self):
        la.run_tool(self.ctx, "write_file", {"path": "x.py", "content": "dup\ndup\n"})
        result = la.run_tool(self.ctx, "edit_file",
                             {"path": "x.py", "old_text": "dup", "new_text": "y"})
        self.assertIn("appears 2 times", result)

    def test_grep_finds_lines(self):
        la.run_tool(self.ctx, "write_file", {"path": "m.py", "content": "alpha\nbeta needle\n"})
        out = la.run_tool(self.ctx, "grep", {"pattern": "needle"})
        self.assertIn("m.py:2", out)

    def test_list_files_skips_noise(self):
        la.run_tool(self.ctx, "write_file", {"path": "keep.py", "content": ""})
        (self.root / "node_modules").mkdir()
        (self.root / "node_modules" / "junk.js").write_text("")
        out = la.run_tool(self.ctx, "list_files", {})
        self.assertIn("keep.py", out)
        self.assertNotIn("junk.js", out)

    def test_shell_declined_without_approval(self):
        answers = iter(["n"])
        ctx = la.Context(self.root, auto_yes=False,
                         input_fn=lambda prompt: next(answers),
                         print_fn=lambda s: None)
        out = la.run_tool(ctx, "run_shell", {"command": "echo should-not-run"})
        self.assertEqual(out, "user declined to run this command")

    def test_shell_runs_with_approval(self):
        ctx = la.Context(self.root, auto_yes=True, print_fn=lambda s: None)
        out = la.run_tool(ctx, "run_shell", {"command": "echo hello-agent"})
        self.assertIn("exit code 0", out)
        self.assertIn("hello-agent", out)

    def test_unknown_tool(self):
        self.assertIn("unknown tool", la.run_tool(self.ctx, "nope", {}))


class ProviderConvertTest(unittest.TestCase):
    MSGS = [
        {"role": "user", "content": "hi"},
        {"role": "assistant", "content": "working",
         "tool_calls": [{"id": "t1", "name": "read_file", "args": {"path": "a.py"}}]},
        {"role": "tool", "tool_call_id": "t1", "name": "read_file", "content": "body"},
    ]

    def test_anthropic_shape(self):
        p = la.AnthropicProvider("k", "m")
        out = p._convert(self.MSGS)
        self.assertEqual(out[0], {"role": "user", "content": "hi"})
        blocks = out[1]["content"]
        self.assertEqual(blocks[1]["type"], "tool_use")
        self.assertEqual(blocks[1]["input"], {"path": "a.py"})
        self.assertEqual(out[2]["content"][0]["type"], "tool_result")
        self.assertEqual(out[2]["content"][0]["tool_use_id"], "t1")

    def test_openai_shape(self):
        p = la.OpenAIProvider("k", "m")
        out = p._convert("sys", self.MSGS)
        self.assertEqual(out[0]["role"], "system")
        self.assertEqual(out[2]["tool_calls"][0]["function"]["name"], "read_file")
        self.assertEqual(json.loads(out[2]["tool_calls"][0]["function"]["arguments"]),
                         {"path": "a.py"})
        self.assertEqual(out[3]["role"], "tool")
        self.assertEqual(out[3]["tool_call_id"], "t1")

    def test_no_key_is_a_clean_error(self):
        old = {k: os.environ.pop(k, None) for k in
               ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "LOOPHALT_AGENT_PROVIDER")}
        try:
            with self.assertRaises(la.ToolError):
                la.make_provider()
        finally:
            for k, v in old.items():
                if v is not None:
                    os.environ[k] = v

    def test_ollama_needs_no_key(self):
        old = {k: os.environ.pop(k, None) for k in
               ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "LOOPHALT_AGENT_MODEL", "OLLAMA_BASE_URL")}
        try:
            p = la.make_provider("ollama")
            self.assertEqual(p.base_url, "http://localhost:11434/v1")
            self.assertEqual(p.model, "qwen2.5-coder")
            self.assertEqual(p.api_key, "ollama")
        finally:
            for k, v in old.items():
                if v is not None:
                    os.environ[k] = v


if __name__ == "__main__":
    unittest.main(verbosity=2)
