# Nexvora for VS Code

A thin launcher that runs the [Nexvora](../README.md) terminal coding agent
inside VS Code's integrated terminal — where its approvals, streaming and
REPL already work exactly as designed.

## Commands

- **Nexvora: Open Agent in Terminal** — starts an interactive Nexvora
  session rooted at the workspace folder.
- **Nexvora: Review Current Diff** — runs `nexvora --review`: a read-only,
  structured review of your uncommitted changes, with a Loophalt scan of
  the changed files.
- **Nexvora: Build From a Prompt…** — asks for one prompt and starts a
  one-shot build session with it.

## Settings

- `nexvora.command` — how to launch the agent (default `nexvora`; point it
  at a full path if the CLI is not on your PATH).
- `nexvora.provider` — one of `anthropic`, `openai`, `openai-compatible`,
  `compatible`, `ollama`, `lmstudio`, `llamacpp`, `vllm`, `gemini`, `moonshot`,
  `groq`, `openrouter` or `mistral` (empty = agent default / auto-detect from
  API keys).
- `nexvora.model` — model override (empty = provider default).

## Install (from source)

Copy this folder into your VS Code extensions directory
(`~/.vscode/extensions/loophalt.nexvora-0.1.0/`) and reload the window,
or package it with `vsce package` and install the `.vsix`.

## Tests

The extension's quoting and launch-argument helpers use Node's built-in test runner and need no
dependencies:

```console
$ npm test
```
