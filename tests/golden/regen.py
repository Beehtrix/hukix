#!/usr/bin/env python3
"""Regenerate the provider golden payloads (issue #73).

The provider layer converts one internal message format into three
dialects (Anthropic, OpenAI-compatible, Gemini) and parses three
streaming dialects back. tests/selftest.py (TestProviderGolden)
compares the live conversions against the committed goldens in
expected.json, so a dialect regression — a thoughtSignature moved
inside functionCall, tool results ungrouped, a usage field renamed —
fails the suite instead of reaching a provider as an HTTP 400.

Fixtures (hand-written, reviewed like code):
  conversations.json  internal-format conversations -> _convert goldens
  streams.json        recorded SSE event lists     -> _parse_stream goldens
  responses.json      recorded non-stream replies  -> chat() goldens

Regenerate after an intentional dialect change:

    python3 tests/golden/regen.py

then review the expected.json diff before committing it — the diff
is the record of what the wire format change actually was.
"""

import json
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import nexvora as la

GOLDEN_DIR = Path(__file__).resolve().parent


def _load(name):
    return json.loads((GOLDEN_DIR / name).read_text(encoding="utf-8"))


def build_goldens():
    """Run every fixture through the live provider layer.

    Returns the full expected.json structure. TestProviderGolden
    compares this against the committed file; regen.py writes it.
    """
    conv = _load("conversations.json")
    streams = _load("streams.json")
    responses = _load("responses.json")
    system = conv["system"]

    anthropic = la.AnthropicProvider("k", "m")
    openai = la.OpenAIProvider("k", "m")
    gemini = la.GeminiProvider("k", "m")

    convert = {}
    for name in sorted(conv["fixtures"]):
        messages = conv["fixtures"][name]
        convert[name] = {
            "anthropic": anthropic._convert(messages),
            "openai": openai._convert(system, messages),
            "gemini": gemini._convert(messages),
        }

    stream = {}
    parsers = {
        "anthropic_text_and_tool": anthropic,
        "anthropic_truncated_tool": anthropic,
        "openai_tool_chunks": openai,
        "gemini_stream": gemini,
    }
    for name in sorted(streams):
        chunks = []
        result = parsers[name]._parse_stream(streams[name], chunks.append)
        stream[name] = {"result": result, "chunks": chunks}

    chat = {}
    providers = {
        "anthropic_text_and_tool": anthropic,
        "anthropic_malformed_input": anthropic,
        "openai_text_and_tool": openai,
        "openai_bad_arguments": openai,
        "gemini_text_and_tool": gemini,
    }
    for name in sorted(responses):
        with patch.object(la, "_http_json",
                          return_value=responses[name]):
            chat[name] = providers[name].chat(system, [])

    return {"convert": convert, "stream": stream, "chat": chat}


def main():
    goldens = build_goldens()
    out = GOLDEN_DIR / "expected.json"
    out.write_text(
        json.dumps(goldens, indent=2, sort_keys=True,
                   ensure_ascii=False) + "\n",
        encoding="utf-8")
    print("wrote %s" % out)


if __name__ == "__main__":
    main()
