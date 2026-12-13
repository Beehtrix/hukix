- **Session export to Markdown** (fixes #395). `hukix sessions
  export` and the REPL `/export` command now render a saved todo
  plan as a task list, structured content blocks as readable text,
  and image payloads as `[image: <media-type>]` placeholders
  instead of dropping them or embedding base64 data. `--output`
  creates missing parent directories and fails with a clean exit 2
  (no traceback) when the path cannot be written; selftest
  coverage added for the todo list, placeholders, output handling,
  and live REPL todos.
