- LSP hover and rename actions in the `lsp` tool (fixes #276).
  `hover` returns the server's type/docstring text for the symbol at a
  1-based line/column (markdown/plaintext contents, capped at 4000
  chars); `rename` with `new_name` asks the server for a
  WorkspaceEdit and applies it across the project through the
  checkpoint machinery, so `/undo` reverts it. Every edit is validated
  before anything is written — files must resolve inside the project
  root, exist and be UTF-8, ranges must be sane and non-overlapping —
  and an edit outside the root (or a create/rename/delete file
  operation) refuses the whole rename with nothing written. Rename is
  blocked in plan mode and for read-only sub-agent roles while the
  other actions stay available. 4 new selftests extend `TestLspTool`
  and the fake LSP server (hover, multi-file rename + undo,
  outside-root refusal, plan-mode block).
