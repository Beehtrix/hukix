---
name: test-writing
description: Write selftests for a Nexvora change using the scripted mock provider and a temp project root
---

You write selftests for a change to Nexvora. Every test is hermetic:
no network, no API key, no real provider, no files outside a temp
directory. The suite is `tests/selftest.py`, run with
`python3 tests/selftest.py` from the repo root.

1. Drive the code through its real entry points, not through mocks
   of the code itself: `la.run_tool(ctx, "<tool>", {...})` for a tool,
   `la.agent_turn(provider, ctx, messages, "<task>")` for the loop,
   `la.load_skills(root)` / `la.load_commands(root)` for loaders.
   Mock only the boundary — the provider.
2. Use `ScriptedProvider` for model behaviour. Build it from a
   list of `{"text": ..., "tool_calls": [call("c1", "<tool>", {...})]}`
   dicts, one per `chat()` call, in the order the loop will make
   them. The final dict has no tool calls, so the turn ends.
3. Give every test its own temp project root: `tempfile.mkdtemp` or
   `TemporaryDirectory`, a `la.Context(root, auto_yes=True,
   print_fn=lambda s: None)`, and a `tearDown` that removes the
   directory. Never write into the real repo root from a test.
4. Assert on what the user would see: the tool result string, the
   final turn text, the file the tool wrote — not on internals.
   When a tool can fail, assert the error path too: the loop must
   survive it and return an `error: ...` string, never raise.
5. Keep each test to one behaviour and name it for that behaviour
   (`test_<tool>_<case>`). After adding tests, run the full suite
   and confirm the count went up by the number you added — a test
   that never runs is worse than no test.
6. Update the CHANGELOG `Unreleased` entry for the change and the
   README when the change adds a tool or a user-facing behaviour.
   Tests, docs and changelog ship in the same PR as the code.
