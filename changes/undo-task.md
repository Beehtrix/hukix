- Undo last task (fixes #383). `/undo` reverted one file change at a
  time and `/rewind` also rewound the conversation; the new
  `/undo-task` REPL command reverts every file change from the last
  task in one go — creations removed, edits and deletes restored,
  moves moved back — using the per-turn conversation snapshot's
  file-checkpoint marker, while keeping the conversation intact.
  Repeating it steps back one more task, and a task that changed no
  files (or no task yet) reports that instead of touching anything.
  Selftests cover the whole-task revert with step-back, the
  no-change/no-task cases, and the REPL command keeping the
  conversation.
