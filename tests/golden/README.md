# Provider golden tests (issue #73)

The provider layer converts one internal message format into three
dialects — Anthropic, OpenAI-compatible, Gemini — and parses three
streaming dialects back. That seam is where agent codebases keep
breaking: a `thoughtSignature` moved inside `functionCall`, tool
results ungrouped, a usage field renamed. Each one reaches the
provider as an HTTP 400 in production. These goldens pin the wire
format down in the selftest instead.

## Files

- `conversations.json` — recorded internal-format conversations:
  plain text, a tool round trip (including a Gemini thought
  signature), a compaction boundary, an image placeholder carried
  as text (the internal format has no native image part yet — see
  issue #19), empty assistant turns, and unicode/escape content.
- `streams.json` — recorded SSE event lists per provider, including
  an Anthropic stream truncated mid-tool-call.
- `responses.json` — recorded non-streaming replies, including the
  malformed cases (non-object tool input, unparseable JSON
  arguments) that must surface as `args_error`, never execute.
- `expected.json` — the golden payloads. Generated, but committed
  and reviewed like code.
- `regen.py` — regenerates `expected.json` from the fixtures.

## Running

The goldens are checked by `TestProviderGolden` in
`tests/selftest.py`, so the normal suite covers them:

```sh
python3 -m unittest tests.selftest
```

## Regenerating after an intentional dialect change

```sh
python3 tests/golden/regen.py
```

Review the `expected.json` diff before committing — it is the
record of what the wire-format change actually was. A diff you did
not intend is a regression the suite just caught.

## Mutation check

`TestProviderGolden.test_mutations_are_caught` deliberately breaks
the goldens the way real regressions do — `thoughtSignature` moved
inside `functionCall`, the signature dropped, Anthropic tool
results ungrouped into separate user turns, OpenAI tool arguments
left as an object instead of a JSON string — and asserts each
mutation no longer matches the live conversion. If a future refactor
makes one of those mutations compare equal, the golden has stopped
guarding that seam and the test says so.
