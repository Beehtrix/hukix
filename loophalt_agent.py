#!/usr/bin/env python3
"""Loophalt Agent — a terminal coding agent with a security scanner built in.

Loophalt Agent is a Claude Code-style coding assistant that lives in your
terminal (and inside the integrated terminal of VS Code or any editor).
It reads and writes code, runs shell commands with your approval, searches
your project — and, unlike a general-purpose agent, it can scan the code
it writes with Loophalt, the zero-dependency static security scanner, and
fix what the scanner finds before calling the work done.

Zero dependencies: Python 3.9+ standard library only.

Providers (bring your own key — or none):
  Anthropic        ANTHROPIC_API_KEY     (default model claude-sonnet-4-5)
  OpenAI / compat  OPENAI_API_KEY        (default model gpt-4.1;
                                          OPENAI_BASE_URL for compatible
                                          endpoints: OpenRouter, NVIDIA NIM,
                                          Ollama, LM Studio, ...)
  Ollama (local)   no key at all         --provider ollama; runs a local
                                          open-weight model (default
                                          qwen2.5-coder) on your own machine
                                          via http://localhost:11434/v1

Usage:
  loophalt-agent                      # interactive session
  loophalt-agent "add a login form"   # one-shot task
  loophalt-agent --yes "..."          # auto-approve shell commands

Part of the Loophalt family: https://github.com/loophalt
Scanner: https://github.com/loophalt/loophalt
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

VERSION = "0.1.0"

SYSTEM_PROMPT = """You are Loophalt Agent, a coding agent working in the user's project directory from their terminal.

How you work:
- Use the tools to inspect the project before changing it. Read the relevant files first; never guess at code you have not seen.
- Make the smallest change that fully solves the task. Match the project's existing style, naming and dependencies. Do not add new dependencies unless the task requires them.
- After writing or editing code, verify your work: run the project's tests or the relevant command with run_shell when one exists.
- Security is part of the job, not an afterthought: after you create or significantly change code, run loophalt_scan on the changed files or the project. Fix every critical/high finding you introduced, then re-scan to prove it is gone. If loophalt_scan is unavailable, say so plainly instead of claiming the code was scanned.
- Shell commands need the user's approval unless they started the session with auto-approve on. Prefer read-only commands for inspection.
- All file tools are confined to the project root. Do not try to escape it.
- When the task is done, summarise briefly: what changed, what you ran to verify it, and the scan result. Do not paste whole files into the summary.

If a tool returns an error, read it and adapt — do not repeat the exact same failing call."""

MAX_TOOL_RESULT = 30000  # chars of a tool result sent back to the model
MAX_READ_LINES = 1500


class ToolError(Exception):
    pass


# --------------------------------------------------------------------------
# Tools
# --------------------------------------------------------------------------

TOOL_SPECS = [
    {
        "name": "read_file",
        "description": "Read a text file inside the project. Returns the file with line numbers. Optionally pass start_line/end_line (1-based) for a range.",
        "properties": {
            "path": {"type": "string", "description": "Path relative to the project root"},
            "start_line": {"type": "integer", "description": "First line to return (1-based)"},
            "end_line": {"type": "integer", "description": "Last line to return (1-based)"},
        },
        "required": ["path"],
    },
    {
        "name": "write_file",
        "description": "Create a file, or completely overwrite an existing one, with the given content. Parent directories are created as needed.",
        "properties": {
            "path": {"type": "string", "description": "Path relative to the project root"},
            "content": {"type": "string", "description": "Full file content"},
        },
        "required": ["path", "content"],
    },
    {
        "name": "edit_file",
        "description": "Replace one exact occurrence of old_text with new_text in a file. old_text must appear exactly once; include enough surrounding context to make it unique.",
        "properties": {
            "path": {"type": "string", "description": "Path relative to the project root"},
            "old_text": {"type": "string", "description": "Exact text to replace"},
            "new_text": {"type": "string", "description": "Replacement text"},
        },
        "required": ["path", "old_text", "new_text"],
    },
    {
        "name": "list_files",
        "description": "List the files in a project directory (recursive, skipping .git, node_modules, __pycache__ and other noise). Defaults to the project root.",
        "properties": {
            "path": {"type": "string", "description": "Directory relative to the project root"},
        },
        "required": [],
    },
    {
        "name": "grep",
        "description": "Search the project for a regular expression. Returns matching lines as path:line: text, capped at 200 matches.",
        "properties": {
            "pattern": {"type": "string", "description": "Regular expression to search for"},
            "path": {"type": "string", "description": "File or directory to search, relative to the project root"},
        },
        "required": ["pattern"],
    },
    {
        "name": "run_shell",
        "description": "Run a shell command in the project root and return its combined output. The user approves each command unless auto-approve is on. Use for tests, builds, git and inspection — not for editing files (use write_file/edit_file).",
        "properties": {
            "command": {"type": "string", "description": "The shell command to run"},
        },
        "required": ["command"],
    },
    {
        "name": "loophalt_scan",
        "description": "Run the Loophalt security scanner on a file or directory inside the project and return its findings (rule ID, severity, file, line). Run this after writing or changing code, and fix critical/high findings before finishing.",
        "properties": {
            "path": {"type": "string", "description": "File or directory to scan, relative to the project root"},
        },
        "required": [],
    },
]


class Context:
    def __init__(self, root, auto_yes=False, scanner=None, input_fn=None, print_fn=None):
        self.root = Path(root).resolve()
        self.auto_yes = auto_yes
        self.scanner = scanner  # explicit path to loophalt.py, or None
        self.input_fn = input_fn or input
        self.print_fn = print_fn or print


def _resolve(ctx, path):
    p = (ctx.root / path).resolve() if not os.path.isabs(path) else Path(path).resolve()
    if p != ctx.root and ctx.root not in p.parents:
        raise ToolError("path escapes the project root: %s" % path)
    return p


def _truncate(text, limit=MAX_TOOL_RESULT):
    if len(text) <= limit:
        return text
    return text[:limit] + "\n... [truncated %d chars]" % (len(text) - limit)


def tool_read_file(ctx, path, start_line=None, end_line=None):
    p = _resolve(ctx, path)
    if not p.is_file():
        raise ToolError("no such file: %s" % path)
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as e:
        raise ToolError("cannot read %s: %s" % (path, e))
    start = max(1, start_line or 1)
    end = min(len(lines), end_line or len(lines))
    if end - start + 1 > MAX_READ_LINES:
        end = start + MAX_READ_LINES - 1
    out = "\n".join("%d\t%s" % (i, lines[i - 1]) for i in range(start, end + 1))
    return _truncate(out) or "(empty file)"


def tool_write_file(ctx, path, content):
    p = _resolve(ctx, path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return "wrote %s (%d bytes)" % (path, len(content.encode("utf-8")))


def tool_edit_file(ctx, path, old_text, new_text):
    p = _resolve(ctx, path)
    if not p.is_file():
        raise ToolError("no such file: %s" % path)
    text = p.read_text(encoding="utf-8", errors="replace")
    count = text.count(old_text)
    if count == 0:
        raise ToolError("old_text not found in %s" % path)
    if count > 1:
        raise ToolError("old_text appears %d times in %s — include more context to make it unique" % (count, path))
    p.write_text(text.replace(old_text, new_text), encoding="utf-8")
    return "edited %s" % path


_SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".next", ".idea"}


def tool_list_files(ctx, path="."):
    base = _resolve(ctx, path)
    if not base.is_dir():
        raise ToolError("not a directory: %s" % path)
    out = []
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in sorted(dirnames) if d not in _SKIP_DIRS]
        for fn in sorted(filenames):
            out.append(str((Path(dirpath) / fn).relative_to(ctx.root)))
            if len(out) >= 500:
                out.append("... [listing capped at 500 files]")
                return "\n".join(out)
    return "\n".join(out) or "(no files)"


def tool_grep(ctx, pattern, path="."):
    try:
        rx = re.compile(pattern)
    except re.error as e:
        raise ToolError("bad regex: %s" % e)
    base = _resolve(ctx, path)
    targets = [base] if base.is_file() else [
        Path(dp) / fn
        for dp, dns, fns in os.walk(base)
        for dn in [dns.__setitem__(slice(None), [d for d in dns if d not in _SKIP_DIRS])]
        for fn in fns
    ]
    hits = []
    for f in targets:
        try:
            if f.stat().st_size > 1024 * 1024:
                continue
            text = f.read_text(encoding="utf-8", errors="strict")
        except (OSError, UnicodeDecodeError):
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if rx.search(line):
                hits.append("%s:%d: %s" % (f.relative_to(ctx.root), i, line.strip()[:200]))
                if len(hits) >= 200:
                    hits.append("... [matches capped at 200]")
                    return "\n".join(hits)
    return "\n".join(hits) or "(no matches)"


def tool_run_shell(ctx, command):
    if not ctx.auto_yes:
        ctx.print_fn("[shell] %s" % command)
        try:
            answer = ctx.input_fn("Allow this command? [y/N] ").strip().lower()
        except EOFError:
            answer = ""
        if answer not in ("y", "yes"):
            return "user declined to run this command"
    try:
        proc = subprocess.run(command, shell=True, cwd=str(ctx.root),
                              capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        raise ToolError("command timed out after 300s")
    out = (proc.stdout or "") + (proc.stderr or "")
    return _truncate("exit code %d\n%s" % (proc.returncode, out.strip() or "(no output)"))


def _find_scanner(ctx):
    if ctx.scanner:
        return ctx.scanner
    env = os.environ.get("LOOPHALT_SCANNER")
    if env and Path(env).is_file():
        return env
    sibling = Path(__file__).resolve().parent / "loophalt.py"
    if sibling.is_file():
        return str(sibling)
    exe = shutil.which("loophalt")
    if exe:
        return exe
    return None


def tool_loophalt_scan(ctx, path="."):
    scanner = _find_scanner(ctx)
    if not scanner:
        return ("Loophalt scanner not found. Install it with "
                "`pip install loophalt` or set LOOPHALT_SCANNER to the "
                "path of loophalt.py. The code was NOT scanned.")
    target = _resolve(ctx, path)
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
        tmp = tf.name
    try:
        if scanner.endswith(".py"):
            cmd = [sys.executable, scanner, "scan", str(target), "--json", tmp]
        else:
            cmd = [scanner, "scan", str(target), "--json", tmp]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600, cwd=str(ctx.root))
        if not Path(tmp).is_file() or Path(tmp).stat().st_size == 0:
            raise ToolError("scanner produced no report (exit %d): %s"
                            % (proc.returncode, (proc.stderr or proc.stdout or "")[:500]))
        data = json.loads(Path(tmp).read_text(encoding="utf-8"))
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass
    findings = data.get("findings", data) if isinstance(data, dict) else data
    if not isinstance(findings, list):
        raise ToolError("unexpected scanner report shape")
    if not findings:
        return "Loophalt scan of %s: 0 findings. Clean." % path
    lines = ["Loophalt scan of %s: %d finding(s)" % (path, len(findings))]
    for f in findings[:100]:
        lines.append("- %s [%s] %s:%s — %s" % (
            f.get("rule_id", "?"), f.get("severity", "?"),
            f.get("path", "?"), f.get("line", "?"), f.get("title", "")))
    if len(findings) > 100:
        lines.append("... and %d more" % (len(findings) - 100))
    return "\n".join(lines)


TOOL_FUNCS = {
    "read_file": tool_read_file,
    "write_file": tool_write_file,
    "edit_file": tool_edit_file,
    "list_files": tool_list_files,
    "grep": tool_grep,
    "run_shell": tool_run_shell,
    "loophalt_scan": tool_loophalt_scan,
}


def run_tool(ctx, name, args):
    fn = TOOL_FUNCS.get(name)
    if fn is None:
        return "error: unknown tool %s" % name
    try:
        return fn(ctx, **(args or {}))
    except ToolError as e:
        return "error: %s" % e
    except TypeError as e:
        return "error: bad arguments for %s: %s" % (name, e)
    except Exception as e:  # a tool must never crash the loop
        return "error: %s: %s" % (type(e).__name__, e)


# --------------------------------------------------------------------------
# Providers
#
# Neutral message format used internally:
#   {"role": "user", "content": str}
#   {"role": "assistant", "content": str, "tool_calls": [{"id", "name", "args"}]}
#   {"role": "tool", "tool_call_id": id, "name": name, "content": str}
# A provider's chat() returns {"text": str, "tool_calls": [...]}.
# --------------------------------------------------------------------------


def _http_json(url, payload, headers, timeout=300):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:600]
        raise ToolError("provider HTTP %d: %s" % (e.code, body))
    except urllib.error.URLError as e:
        raise ToolError("provider unreachable: %s" % e.reason)


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, api_key, model):
        self.api_key = api_key
        self.model = model

    def _convert(self, messages):
        out = []
        for m in messages:
            if m["role"] == "user":
                out.append({"role": "user", "content": m["content"]})
            elif m["role"] == "assistant":
                blocks = []
                if m.get("content"):
                    blocks.append({"type": "text", "text": m["content"]})
                for tc in m.get("tool_calls", []):
                    blocks.append({"type": "tool_use", "id": tc["id"],
                                   "name": tc["name"], "input": tc["args"]})
                out.append({"role": "assistant", "content": blocks})
            elif m["role"] == "tool":
                block = {"type": "tool_result", "tool_use_id": m["tool_call_id"],
                         "content": m["content"]}
                if out and out[-1]["role"] == "user" and isinstance(out[-1]["content"], list):
                    out[-1]["content"].append(block)
                else:
                    out.append({"role": "user", "content": [block]})
        return out

    def chat(self, system, messages):
        tools = [{"name": t["name"], "description": t["description"],
                  "input_schema": {"type": "object", "properties": t["properties"],
                                   "required": t["required"]}}
                 for t in TOOL_SPECS]
        data = _http_json(
            "https://api.anthropic.com/v1/messages",
            {"model": self.model, "max_tokens": 8192, "system": system,
             "messages": self._convert(messages), "tools": tools},
            {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"})
        text, calls = "", []
        for block in data.get("content", []):
            if block.get("type") == "text":
                text += block.get("text", "")
            elif block.get("type") == "tool_use":
                calls.append({"id": block["id"], "name": block["name"],
                              "args": block.get("input") or {}})
        return {"text": text, "tool_calls": calls}


class OpenAIProvider:
    name = "openai"

    def __init__(self, api_key, model, base_url="https://api.openai.com/v1"):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")

    def _convert(self, system, messages):
        out = [{"role": "system", "content": system}]
        for m in messages:
            if m["role"] == "user":
                out.append({"role": "user", "content": m["content"]})
            elif m["role"] == "assistant":
                msg = {"role": "assistant", "content": m.get("content") or None}
                if m.get("tool_calls"):
                    msg["tool_calls"] = [
                        {"id": tc["id"], "type": "function",
                         "function": {"name": tc["name"],
                                      "arguments": json.dumps(tc["args"])}}
                        for tc in m["tool_calls"]]
                out.append(msg)
            elif m["role"] == "tool":
                out.append({"role": "tool", "tool_call_id": m["tool_call_id"],
                            "content": m["content"]})
        return out

    def chat(self, system, messages):
        tools = [{"type": "function",
                  "function": {"name": t["name"], "description": t["description"],
                               "parameters": {"type": "object",
                                              "properties": t["properties"],
                                              "required": t["required"]}}}
                 for t in TOOL_SPECS]
        data = _http_json(
            self.base_url + "/chat/completions",
            {"model": self.model, "messages": self._convert(system, messages),
             "tools": tools},
            {"Authorization": "Bearer " + self.api_key})
        msg = (data.get("choices") or [{}])[0].get("message") or {}
        calls = []
        for tc in msg.get("tool_calls") or []:
            fn = tc.get("function") or {}
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            calls.append({"id": tc.get("id", ""), "name": fn.get("name", ""), "args": args})
        return {"text": msg.get("content") or "", "tool_calls": calls}


def make_provider(provider_name=None, model=None):
    provider_name = (provider_name or os.environ.get("LOOPHALT_AGENT_PROVIDER") or "").lower()
    if not provider_name:
        if os.environ.get("ANTHROPIC_API_KEY"):
            provider_name = "anthropic"
        elif os.environ.get("OPENAI_API_KEY"):
            provider_name = "openai"
    if provider_name == "anthropic":
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise ToolError("ANTHROPIC_API_KEY is not set")
        return AnthropicProvider(key, model or os.environ.get("LOOPHALT_AGENT_MODEL") or "claude-sonnet-4-5")
    if provider_name in ("openai", "openai-compatible", "compatible"):
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise ToolError("OPENAI_API_KEY is not set")
        return OpenAIProvider(key, model or os.environ.get("LOOPHALT_AGENT_MODEL") or "gpt-4.1",
                              os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com/v1")
    if provider_name == "ollama":
        # Local open-weight model via Ollama — no API key exists or is needed.
        return OpenAIProvider("ollama", model or os.environ.get("LOOPHALT_AGENT_MODEL") or "qwen2.5-coder",
                              os.environ.get("OLLAMA_BASE_URL") or "http://localhost:11434/v1")
    raise ToolError(
        "no provider available — set ANTHROPIC_API_KEY or OPENAI_API_KEY "
        "(+ OPENAI_BASE_URL for an OpenAI-compatible endpoint), "
        "or use --provider ollama for a local model with no key")


# --------------------------------------------------------------------------
# Agent loop
# --------------------------------------------------------------------------


def _describe_call(name, args):
    if name == "run_shell":
        return "$ %s" % args.get("command", "")
    if name in ("read_file", "write_file", "edit_file"):
        return "%s %s" % (name, args.get("path", ""))
    if name == "grep":
        return "grep %r" % args.get("pattern", "")
    if name == "loophalt_scan":
        return "loophalt scan %s" % args.get("path", ".")
    if name == "list_files":
        return "list %s" % args.get("path", ".")
    return name


def agent_turn(provider, ctx, messages, user_text, max_steps=40):
    """Run one user turn (possibly many model/tool steps). Returns final text."""
    messages.append({"role": "user", "content": user_text})
    final_text = ""
    for _ in range(max_steps):
        resp = provider.chat(SYSTEM_PROMPT, messages)
        msg = {"role": "assistant", "content": resp["text"]}
        if resp["tool_calls"]:
            msg["tool_calls"] = resp["tool_calls"]
        messages.append(msg)
        if resp["text"]:
            ctx.print_fn(resp["text"])
            final_text = resp["text"]
        if not resp["tool_calls"]:
            return final_text
        for tc in resp["tool_calls"]:
            ctx.print_fn("  → %s" % _describe_call(tc["name"], tc["args"]))
            result = run_tool(ctx, tc["name"], tc["args"])
            messages.append({"role": "tool", "tool_call_id": tc["id"],
                             "name": tc["name"], "content": result})
    ctx.print_fn("(stopped after %d steps)" % max_steps)
    return final_text


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="loophalt-agent",
        description="Loophalt Agent — terminal coding agent with the Loophalt security scanner built in.")
    ap.add_argument("prompt", nargs="*", help="one-shot task; omit for an interactive session")
    ap.add_argument("--provider", choices=["anthropic", "openai", "ollama"], default=None)
    ap.add_argument("--model", default=None)
    ap.add_argument("--cwd", default=".", help="project root (default: current directory)")
    ap.add_argument("--yes", action="store_true", help="auto-approve shell commands")
    ap.add_argument("--scanner", default=None, help="path to loophalt.py (or set LOOPHALT_SCANNER)")
    ap.add_argument("--version", action="version", version="loophalt-agent %s" % VERSION)
    ns = ap.parse_args(argv)

    ctx = Context(ns.cwd, auto_yes=ns.yes, scanner=ns.scanner)
    try:
        provider = make_provider(ns.provider, ns.model)
    except ToolError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2

    print("Loophalt Agent %s — provider %s, model %s, project %s"
          % (VERSION, provider.name, provider.model, ctx.root))
    messages = []
    if ns.prompt:
        try:
            agent_turn(provider, ctx, messages, " ".join(ns.prompt))
        except ToolError as e:
            print("error: %s" % e, file=sys.stderr)
            return 1
        return 0

    print("Interactive session. /exit to quit, /scan [path] to run the Loophalt scanner.")
    while True:
        try:
            line = input("\nloophalt> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not line:
            continue
        if line in ("/exit", "/quit"):
            return 0
        if line == "/scan" or line.startswith("/scan "):
            target = line[5:].strip() or "."
            print(run_tool(ctx, "loophalt_scan", {"path": target}))
            continue
        try:
            agent_turn(provider, ctx, messages, line)
        except ToolError as e:
            print("error: %s" % e)
        except KeyboardInterrupt:
            print("\n(interrupted)")


if __name__ == "__main__":
    sys.exit(main())
