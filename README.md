# Loophalt Agent

**A terminal coding agent with a security scanner built in.**

Loophalt Agent is a Claude Code-style coding assistant that lives in your
terminal — including the integrated terminal of VS Code or any editor.
It reads and writes code, searches your project, and runs shell commands
with your approval. What makes it different from a general-purpose coding
agent: it carries **[Loophalt](https://github.com/loophalt/loophalt)**,
the zero-dependency static security scanner, as a tool — so after it
writes code, it scans its own work and fixes the critical/high findings
before calling the task done.

Zero dependencies. Python 3.9+ standard library only. Bring your own
model key.

## Install

```bash
pip install loophalt-agent        # (once published) — or from source:
git clone https://github.com/loophalt/loophalt-agent
cd loophalt-agent
pip install .
```

For the built-in scanner, also install Loophalt (or point
`LOOPHALT_SCANNER` at a `loophalt.py`):

```bash
pip install loophalt
```

## Configure a model

```bash
export ANTHROPIC_API_KEY=...        # Anthropic (default model: claude-sonnet-4-5)
# or
export OPENAI_API_KEY=...           # OpenAI (default model: gpt-4.1)
export OPENAI_BASE_URL=...          # optional: any OpenAI-compatible endpoint
                                    # (OpenRouter, NVIDIA NIM, Ollama, LM Studio…)
export LOOPHALT_AGENT_MODEL=...     # optional: override the model name
```

**No key at all — run a local open-weight model.** Install
[Ollama](https://ollama.com), pull a coding model, and the agent runs
entirely on your own machine:

```bash
ollama pull qwen2.5-coder
loophalt-agent --provider ollama
```

Nothing leaves your computer and there is no per-token cost — the
trade-off is that a local model is only as strong as your hardware
allows (a 7B model runs on 8 GB RAM; 14B/32B want a real GPU).

## Use it

```bash
cd your-project
loophalt-agent                                  # interactive session
loophalt-agent "add rate limiting to the API"   # one-shot task
loophalt-agent --yes "run the tests and fix failures"   # auto-approve shell
```

Inside a session:

- `/scan [path]` — run the Loophalt scanner right now, no model involved
- `/exit` — quit

In VS Code: open the integrated terminal (`` Ctrl+` ``) in your project
folder and run `loophalt-agent` — the agent works on the same files the
editor shows, so its edits appear in your editor as it makes them.

## Tools

| Tool | What it does |
|---|---|
| `read_file` | Read a file (with line numbers, optional range) |
| `write_file` | Create or overwrite a file |
| `edit_file` | Replace one exact, unique block of text |
| `list_files` | List project files (skips `.git`, `node_modules`, …) |
| `grep` | Regex search across the project |
| `run_shell` | Run a shell command — **asks your approval first** unless `--yes` |
| `loophalt_scan` | Scan code with Loophalt and return the findings |

All file tools are confined to the project root. The agent cannot edit
files outside it.

## How it relates to the rest of Loophalt

- **[loophalt/loophalt](https://github.com/loophalt/loophalt)** — the
  scanner itself (113 checks, zero dependencies), usable standalone,
  as a GitHub Action, or via its MCP server.
- **Loophalt Agent** (this repo) — the coding agent that *uses* the
  scanner while it writes code.
- **[MergeGate](https://github.com/loophalt/mergegate)** — PR triage
  for maintainers: slop scoring and duplicate-PR detection.

## Development

```bash
python3 -m unittest tests.selftest   # no network or API key needed —
                                     # a scripted mock provider drives
                                     # the real loop and tools end to end
```

## Roadmap

- Gemini provider (native API)
- Session save/resume and project memory file (`AGENT.md`)
- Diff view before file writes, with per-edit approval
- A native VS Code extension (today the agent runs in its terminal)

## License

MIT
