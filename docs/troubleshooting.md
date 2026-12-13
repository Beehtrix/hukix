# Troubleshooting an install

The errors below are the ones a fresh install hits. Each entry names the
message you see and the fix.

## `pip install .` refuses the Python version

`pyproject.toml` asks for Python 3.10 or newer (`requires-python = ">=3.10"`).
On an older interpreter pip stops with `requires-python` in the message.

```bash
python3 --version          # 3.10 or newer
pip install .
```

When several Pythons are installed, `python3 -m pip install .` uses the same
interpreter as `python3 --version`.

## `hukix: command not found` after the install

The console script is `hukix` (`[project.scripts]` in `pyproject.toml`), so pip
must put it on your `PATH`. A user install (`pip install --user .`) writes it to
`~/.local/bin` on Linux and macOS, and `~/.local/bin` is not always on `PATH`.

```bash
python3 -m site --user-base     # the prefix; the script is in <prefix>/bin
export PATH="$HOME/.local/bin:$PATH"
hukix --version
```

A virtual environment or `pipx install .` avoids the question, because the
script lands inside the environment's `bin`.

## `git is not installed (or not on PATH)`

Hukix calls `git` for diffs, checkpoints and worktrees. Install git for your
system and check that `git --version` works in the same shell that starts
`hukix`.

## `no provider available`

No model key was found and no local provider was named. Pick one:

```bash
export ANTHROPIC_API_KEY=...                  # Anthropic
export OPENAI_API_KEY=...                     # OpenAI, or with OPENAI_BASE_URL
export DEEPSEEK_API_KEY=...                   # any hosted preset, see docs/providers.md
hukix                                          # a local model needs no key
```

A local model needs its runtime running and the preset named, for example
`hukix --provider ollama` with `ollama serve` up. `--provider fireworks`,
`--provider cerebras` and the other hosted presets are never auto-detected; name
them with `--provider` or set `HUKIX_PROVIDER`.

`unknown provider 'x'` lists every accepted name. The full list is in
[docs/cli-reference.md](cli-reference.md).

## `Loophalt scanner not found`

The built-in scan calls the Loophalt scanner, which is a separate install:

```bash
pip install loophalt
# or point at a checkout of the single-file scanner:
export LOOPHALT_SCANNER=/path/to/loophalt.py
```

The message says `The code was NOT scanned`; the rest of the run is unaffected.

## A local model answers nothing

Check the runtime first, then the base URL. Ollama on the default port answers
`curl http://localhost:11434/api/tags`; LM Studio, llama.cpp and vLLM use their
own ports. A preset reads its own base-URL variable (for example
`OLLAMA_API_BASE`), and `OPENAI_BASE_URL` overrides the default for every local
preset. Model names differ per runtime, so pass `--model` when the preset's
default is not the model you pulled.

## The run stops before a key error

`hukix --help` prints every flag. `hukix` with no arguments starts the REPL; a
missing TTY (for example inside `cron` or a bare CI step) means the REPL has
nothing to read, so use the one-shot form with your prompt.
