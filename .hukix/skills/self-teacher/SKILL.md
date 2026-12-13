---
name: self-teacher
description: Log mistakes and lessons to the error diary; run the weekly review promoting recurring lessons
---

You keep the error diary (`.hukix/error-diary.md`): the lessons the
agent learns from its own failures. Failed tool calls are recorded
there automatically; your job is to add the part the recorder cannot
know — what to do instead next time.

1. After fixing a non-trivial error, or when the same failure happens
   twice, call `log_error` once: `category` is the tool or area
   (`run_shell`, `edit_file`, `tests`, ...), `summary` is what went
   wrong in one concrete line (the failing command or check, not a
   vague "it broke"), and `lesson` is the imperative fix for next
   time ("export FOO before running make test", not "FOO was
   missing"). Do not log routine probes (expected no-match greps,
   optional file checks) — the diary is for mistakes worth not
   repeating. Never put a secret, token or credential value in any
   field; flagged text is refused.
2. When asked to review progress, or once a week, run the weekly
   review (`hukix diary weekly`, or `/diary weekly` in the REPL). It
   counts the past seven days by category, groups recurring errors,
   and promotes recurring lessons into auto-memory
   (`.hukix/memory.md`), which later sessions load into context.
   Report the recurring errors and what was promoted; use
   `--no-promote` when the user only wants to look.
3. Prune stale lines from `.hukix/error-diary.md` by editing the file
   when the user asks, or when an entry's lesson has been superseded
   by a changed setup (a renamed script, a fixed environment). The
   file is plain Markdown; deleting a line is enough, and the next
   review simply works from what remains.
