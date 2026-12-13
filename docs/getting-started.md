# Getting started: one prompt to a working site

This walkthrough takes a model key (or a local model) and one prompt to a
built, scanned website. Every command here is one this README already
documents; the page just puts them in the order a first run needs.

## 1. Check the setup before the first prompt

```bash
hukix doctor
```

`doctor` runs the same checkup as `/doctor` inside a session: the config
file, the provider credential, the endpoint, the MCP servers and the
scanner. A red line names the fix. The two you are most likely to see on
a fresh install are a missing key and a missing scanner; both are covered
in [troubleshooting.md](troubleshooting.md).

## 2. Pick a model

Any one of these is enough:

```bash
export ANTHROPIC_API_KEY=...      # Anthropic, default model claude-sonnet-4-5
export OPENAI_API_KEY=...         # OpenAI, default model gpt-4.1
ollama pull qwen2.5-coder         # or no key at all
```

With a local runtime, name the preset: `hukix --provider ollama`
(`lmstudio`, `llamacpp`, `vllm` work the same way, each with its own
port). The full list, with keys and default models, is in
[providers.md](providers.md).

## 3. Give the first prompt

Work in an empty directory, or in a project that already has a
`package.json` and a framework; Hukix reads the scaffold instead of
replacing it.

```bash
mkdir bakery-site && cd bakery-site
hukix "build a landing page for a bakery with the hours and a contact form"
```

A one-shot run plans, picks a scaffold, writes files, runs the build,
fixes its own errors, then scans the result. The transcript prints each
step as it happens. The exit code says how the run ended: `0` completed,
`1` provider error, `2` usage or config error, `3` a cap was reached,
`130` interrupted.

## 4. Read the plan before the files

To see what it would do without writing anything, use plan mode:

```bash
hukix --plan "redesign the checkout flow"
```

Plan mode is read-only. For a run that only reads and explains code, name
the tools instead: `hukix --allowed-tools read_file,grep,list_files "explain the auth flow"`.

## 5. Check the build and the scan

A one-shot run already does both. To repeat them on your own:

```bash
npm run build          # or the scaffold's own build command
hukix doctor           # scanner state, endpoint, credential
```

Inside a session, `/scan` runs the Loophalt scan on the current tree, and
`/undo` rolls back the last file change from the checkpoint Hukix took
before it wrote.

## 6. Keep the session

```bash
hukix --resume my-session     # continue a saved session
hukix --output-format json "..."   # one JSON object at exit, for a script
```

Inside a session `/sessions` lists what is saved and `/save` names the
current one. `--output-format stream-json` prints NDJSON events as they
happen, which is what a wrapper around a headless run wants. The shapes
are in [cli-reference.md](cli-reference.md).

## 7. When the result is wrong

- The page builds but looks wrong: ask for the change in the same
  session, so the earlier plan stays in context: `hukix --resume <name>`.
- The model answers nothing: the runtime is not running or the base URL
  is wrong. See [troubleshooting.md](troubleshooting.md).
- Hukix writes outside the project: run with `--plan` first, and check
  the diff before you continue. The session transcript names every file
  it writes.
