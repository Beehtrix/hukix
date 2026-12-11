# Hooks

Hooks let you run your own commands at agent lifecycle points — validate
a shell command before it runs, format a file after an edit, scan a file
after a write. They are configured in `.nexvora.json` under `hooks`, a
mapping from hook name to a command string:

```json
{
  "hooks": {
    "PreToolUse": "python3 examples/hooks/dangerous-command-validator.py",
    "PostToolUse": "python3 examples/hooks/scan-on-write.py"
  }
}
```

Run `nexvora config validate` to check the mapping without starting a
session; unknown hook names warn, and a non-empty command string is
required for each entry.

## Folder trust

Hooks run project-supplied commands, so they only load in a trusted
folder (issue #86) — that includes hooks shipped in a project plugin
bundle; user-level plugin hooks still load. On the first run in a
project with hooks, Hukix lists the hooks (with their commands) plus
anything else the project wants to load — MCP servers, memory files,
commands, skills, agents, plugins — and asks whether to trust the
folder. A yes is remembered per
directory in `~/.nexvora/trusted-folders.json`; anything else runs the
session with built-in tools only and the hooks never fire.

- `nexvora trust` shows the folder's trust status and what it would load.
- `nexvora trust allow` trusts the folder; `nexvora trust revoke` removes trust.
- `--yes` trusts the folder for that session only and never remembers it.
- A run that cannot ask (stdin is not a terminal, machine-readable
  output, or `CI` set) stays untrusted unless the folder is already
  remembered — see `docs/cli-reference.md` (Folder trust).
Plugin bundles can ship hooks too: a plugin's `hooks/hooks.json` uses
the same mapping (see Plugin bundles in
[cli-reference.md](cli-reference.md)). Plugin hooks run after the
configured command for the same event — several plugins may hook one
event, and none replaces the configured hook — their JSON event
carries a `plugin` field naming the plugin, and a blocking
`PreToolUse` plugin hook names its plugin in the reason shown to the
model. `nexvora plugins validate <folder>` checks the file.

## The event contract

Every hook receives **one JSON event on stdin** and runs in the project
root with a **60-second timeout**. The environment is the scrubbed child
environment: secret-looking variables are removed unless you allowlist
them by name in `shell_env_allowlist` (see `docs/cli-reference.md`).
`PreToolUse` also receives the call before it runs; the other events
fire after the fact.

| Event | Payload | Can block? |
| --- | --- | --- |
| `PreToolUse` | `{"hook_event_name", "tool_name", "tool_input"}` | **Yes — exit 2** |
| `PostToolUse` | `{"hook_event_name", "tool_name", "tool_input", "tool_response"}` | No (observe-only) |
| `UserPromptSubmit` | `{"hook_event_name", "prompt"}` | No (observe-only) |
| `Stop` | `{"hook_event_name", "stop_reason"}` | No (observe-only) |
| `SessionStart` | `{"hook_event_name", "cwd"}` | No (observe-only) |
| `after_write` | no stdin event; stdout+stderr are appended to the tool result | No (observe-only) |

## Exit codes

- **0** — the hook ran fine. For `PreToolUse`, the tool call proceeds.
- **2, `PreToolUse` only** — the tool call is **blocked**. The hook's
  stderr is shown to the model as the reason, so write a short reason
  there (`blocked: rm -rf / is not allowed`). Exit 2 from any other
  event is treated like any other non-zero exit.
- **Any other non-zero exit, a timeout, or a spawn failure** — the hook
  is warned about once per session and the agent carries on; the loop
  never crashes on a hook. For `PostToolUse`, a non-zero exit is also
  noted on the tool result. A hook that cannot parse its event should
  exit 0 rather than block — a broken validator must not brick the
  session.

Only `PreToolUse` can block, and only a tool call. `UserPromptSubmit`
cannot stop a prompt reaching the model, and `Stop` fires only after a
turn has finished.

## Recipes

Three complete, tested recipes ship in `examples/hooks/` — copy one
into your project and adapt it; each is a real file the selftest
exercises, not a snippet.

- [`dangerous-command-validator.py`](../examples/hooks/dangerous-command-validator.py)
  (`PreToolUse`) — blocks destructive shell commands: `rm -rf /` or
  `$HOME`, `mkfs`, `dd` to a device, piping a download into a shell,
  fork bombs. Anything else is allowed. Malformed input never blocks.
- [`auto-format-on-edit.py`](../examples/hooks/auto-format-on-edit.py)
  (`PostToolUse`) — runs a formatter on `write_file`/`edit_file`
  results. The formatter command comes from `HOOK_FORMATTER`
  (default `black -q`); set it to e.g. `ruff format`. Missing
  formatter or formatter failure is reported, never fatal.
- [`scan-on-write.py`](../examples/hooks/scan-on-write.py)
  (`PostToolUse`) — runs the Loophalt scanner on `write_file`/
  `edit_file` results (`LOOPHALT_SCANNER`, `loophalt.py` in the
  project root, or a `loophalt` executable on PATH) and prints a
  one-line summary plus critical/high findings. Missing scanner or
  scan failure is reported, never fatal.

## Testing a hook by hand

Feed it an event exactly as the agent would:

```bash
echo '{"hook_event_name": "PreToolUse", "tool_name": "run_shell",
       "tool_input": {"command": "rm -rf /"}}' \
  | python3 examples/hooks/dangerous-command-validator.py; echo "exit $?"
# blocked by dangerous-command-validator: rm -rf on / or $HOME ...; exit 2
```
