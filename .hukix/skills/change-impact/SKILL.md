---
name: change-impact
description: Use when a Hukix change may affect multiple code, data, interface, test or doc areas, or asks about blast radius
---

# Change Impact Analysis

Read-only by default. Prove the impact surface from real evidence:
repository files, configuration, test output and git history. Mark
unknowns explicitly as unverified.

1. Establish the request and the evidence base: read the issue, the
   repo docs (README.md, docs/), and gather executable dependency
   evidence with read_file, grep, list_files and git grep / git diff
   via run_shell, from the repo root.
2. Before the change, answer in order: Code (entry points, direct
   callers, downstream consumers), Data (schemas, migrations,
   historical data, caches, idempotency), Interfaces (APIs, CLIs,
   file formats), Tests (which selftests or regression commands prove
   the change), Documentation (MAP, STATUS, LOG, CONTEXT artifacts),
   and Release (deployment order, compatibility window, rollback
   command, irreversible effects). Do not infer dependencies from
   directory names.
3. Map the blast radius: for each affected file, find its callers
   and consumers, the tests that cover it (tests/selftest.py cases),
   and route durable decisions to the existing specialized skills
   (test-writing, release-notes).
4. After implementation, compare the completed diff (git diff)
   with the planned impact: the implementation solves the original
   problem, the diff matches the planned scope, the tests prove the
   success criteria, and CONTEXT, STATUS and LOG artifacts are in
   sync with the change.
5. Report the impact analysis and the alignment result in the
   response: affected objects, evidence, required verification,
   documentation updates and unknowns.
