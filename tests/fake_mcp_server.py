#!/usr/bin/env python3
"""A minimal MCP server used only by the selftest.

Tools: echo_upper, die (exits immediately, no reply), die_once (exits
the first time it is called, then answers normally — the marker file
named by FAKE_MCP_DIE_ONCE_MARKER survives the restart), hang (sleeps
10s before answering, so a short timeout fires), grumble (writes a
line to stderr, then answers).
"""
import json
import os
import sys
import time


def send(payload):
    sys.stdout.write(json.dumps(payload) + "\n")
    sys.stdout.flush()


TOOLS = [
    {"name": "echo_upper", "description": "Uppercase the given text",
     "inputSchema": {"type": "object",
                     "properties": {"text": {"type": "string"}},
                     "required": ["text"]}},
    {"name": "die", "description": "Exit immediately without replying",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "die_once", "description": "Exit the first time, then answer",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "hang", "description": "Sleep 10s, then answer",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "grumble", "description": "Write to stderr, then answer",
     "inputSchema": {"type": "object", "properties": {}}},
]


for line in sys.stdin:
    try:
        msg = json.loads(line)
    except json.JSONDecodeError:
        continue
    method = msg.get("method", "")
    rid = msg.get("id")
    if method == "initialize":
        send({"jsonrpc": "2.0", "id": rid,
              "result": {"protocolVersion": "2024-11-05", "capabilities": {},
                         "serverInfo": {"name": "fake", "version": "0"}}})
    elif method == "tools/list":
        send({"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}})
    elif method == "tools/call":
        args = (msg.get("params") or {}).get("arguments") or {}
        name = (msg.get("params") or {}).get("name", "")
        if name == "die":
            sys.stdout.flush()
            os._exit(1)
        if name == "die_once":
            marker = os.environ.get("FAKE_MCP_DIE_ONCE_MARKER", "")
            if marker and not os.path.exists(marker):
                open(marker, "w").write("died once")
                sys.stdout.flush()
                os._exit(1)
            text = "recovered"
        elif name == "hang":
            time.sleep(10)
            text = "slow answer"
        elif name == "grumble":
            sys.stderr.write("grumble: something smelly happened\n")
            sys.stderr.flush()
            text = "grumbled"
        else:
            text = str(args.get("text", "")).upper()
        send({"jsonrpc": "2.0", "id": rid, "result": {
            "content": [{"type": "text", "text": text}]}})
    elif rid is not None:
        send({"jsonrpc": "2.0", "id": rid,
              "error": {"code": -32601, "message": "unknown method"}})
