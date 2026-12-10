#!/usr/bin/env python3
"""A minimal MCP server used only by the selftest.

Tools: echo_upper, die (exits immediately, no reply), die_once (exits
the first time it is called, then answers normally — the marker file
named by FAKE_MCP_DIE_ONCE_MARKER survives the restart), hang (sleeps
10s before answering, so a short timeout fires), grumble (writes a
line to stderr, then answers), add_resource / add_prompt (publish a
new resource / prompt after connect and send the list_changed
notification, so the client can prove its listings refresh).

Resources: one text resource (fake://docs/guide). Prompts: greet
(one required argument, name). Both are extended by add_resource /
add_prompt (issue #65).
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
    {"name": "add_resource", "description": "Publish a new resource",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "add_prompt", "description": "Publish a new prompt",
     "inputSchema": {"type": "object", "properties": {}}},
]

RESOURCES = [
    {"uri": "fake://docs/guide", "name": "guide",
     "description": "A fake guide document", "mimeType": "text/plain"},
]
RESOURCE_TEXT = {"fake://docs/guide": "FAKE GUIDE CONTENT"}
EXTRA_RESOURCE = {"uri": "fake://docs/extra", "name": "extra",
                  "description": "Published after connect",
                  "mimeType": "text/plain"}

PROMPTS = [
    {"name": "greet", "description": "Greet someone warmly",
     "arguments": [{"name": "name", "description": "Who to greet",
                    "required": True}]},
]
PROMPT_TEXT = {"greet": "Say hello to {name} warmly.",
               "farewell": "Say goodbye to {name}."}
EXTRA_PROMPT = {"name": "farewell", "description": "Say goodbye",
                "arguments": [{"name": "name", "description": "Who to leave",
                               "required": True}]}


def notify(method):
    send({"jsonrpc": "2.0", "method": method})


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
    elif method == "resources/list":
        send({"jsonrpc": "2.0", "id": rid, "result": {"resources": RESOURCES}})
    elif method == "resources/read":
        uri = (msg.get("params") or {}).get("uri", "")
        if uri in RESOURCE_TEXT:
            send({"jsonrpc": "2.0", "id": rid, "result": {"contents": [
                {"uri": uri, "mimeType": "text/plain",
                 "text": RESOURCE_TEXT[uri]}]}})
        else:
            send({"jsonrpc": "2.0", "id": rid, "error": {
                "code": -32002, "message": "unknown resource %s" % uri}})
    elif method == "prompts/list":
        send({"jsonrpc": "2.0", "id": rid, "result": {"prompts": PROMPTS}})
    elif method == "prompts/get":
        params = msg.get("params") or {}
        name = params.get("name", "")
        args = params.get("arguments") or {}
        template = PROMPT_TEXT.get(name)
        if template is None:
            send({"jsonrpc": "2.0", "id": rid, "error": {
                "code": -32602, "message": "unknown prompt %s" % name}})
        else:
            # A missing argument renders empty rather than crashing
            # the stub (the client enforces required arguments).
            from collections import defaultdict
            safe_args = defaultdict(
                str, {k: str(v) for k, v in args.items()})
            text = template.format_map(safe_args)
            send({"jsonrpc": "2.0", "id": rid, "result": {"messages": [
                {"role": "user", "content": {"type": "text",
                                             "text": text}}]}})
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
        elif name == "add_resource":
            if EXTRA_RESOURCE not in RESOURCES:
                RESOURCES.append(EXTRA_RESOURCE)
                RESOURCE_TEXT[EXTRA_RESOURCE["uri"]] = "EXTRA CONTENT"
            # The notification goes out before the reply, on the same
            # stream — the client records it while waiting for the call.
            notify("notifications/resources/list_changed")
            text = "resource published"
        elif name == "add_prompt":
            if EXTRA_PROMPT not in PROMPTS:
                PROMPTS.append(EXTRA_PROMPT)
            notify("notifications/prompts/list_changed")
            text = "prompt published"
        else:
            text = str(args.get("text", "")).upper()
        send({"jsonrpc": "2.0", "id": rid, "result": {
            "content": [{"type": "text", "text": text}]}})
    elif rid is not None:
        send({"jsonrpc": "2.0", "id": rid,
              "error": {"code": -32601, "message": "unknown method"}})
