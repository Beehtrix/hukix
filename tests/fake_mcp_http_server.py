#!/usr/bin/env python3
"""A minimal HTTP MCP server used only by the selftest (issue #63).

Speaks both remote transports over one port:
- Streamable HTTP on POST /: a JSON-RPC request gets a plain JSON
  reply; POST /sse-mode answers the same request as a single SSE
  `message` frame instead. Notifications (no id) get a 202 with an
  empty body.
- Legacy SSE on GET /sse: the stream first sends an `endpoint`
  event naming /messages?session_id=<id>, then streams `message`
  frames; POST /messages?session_id=<id> dispatches and enqueues the
  reply on that session's stream (202).

Tools: echo_upper only. Unknown methods get a JSON-RPC error object.
Resources: one text resource (fake://docs/guide). Prompts: greet
(one required argument, name). add_resource / add_prompt publish a
new resource / prompt after connect (issue #65): the notification
rides along with the call's reply — as an SSE frame before the
response on /sse-mode, and as a queued message frame on the legacy
SSE stream. A plain-JSON streamable reply carries no notification
(the transport has nowhere to put one); the client's next list call
still returns the fresh listing.

Use from the selftest in-process:
    server = start()          # returns (httpd, port)
    ... connect with {"url": "http://127.0.0.1:<port>"} ...
    stop(server)
"""
import json
import queue
import threading
import uuid
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

TOOLS = [
    {"name": "echo_upper", "description": "Uppercase the given text",
     "inputSchema": {"type": "object",
                     "properties": {"text": {"type": "string"}},
                     "required": ["text"]}},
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


def dispatch(msg):
    """Answer one JSON-RPC request dict; None for a notification.

    Returns (reply, notifications): reply is None for a notification,
    and notifications lists the list_changed methods this call
    published, for the handler to deliver on transports that can
    carry them.
    """
    method = msg.get("method", "")
    rid = msg.get("id")
    if rid is None:
        return None, []  # notification: accepted, no reply
    if method == "initialize":
        result = {"protocolVersion": "2024-11-05", "capabilities": {},
                  "serverInfo": {"name": "fake-http", "version": "0"}}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "resources/list":
        result = {"resources": RESOURCES}
    elif method == "resources/read":
        uri = (msg.get("params") or {}).get("uri", "")
        if uri in RESOURCE_TEXT:
            result = {"contents": [{"uri": uri, "mimeType": "text/plain",
                                    "text": RESOURCE_TEXT[uri]}]}
        else:
            return {"jsonrpc": "2.0", "id": rid, "error": {
                "code": -32002,
                "message": "unknown resource %s" % uri}}, []
    elif method == "prompts/list":
        result = {"prompts": PROMPTS}
    elif method == "prompts/get":
        params = msg.get("params") or {}
        name = params.get("name", "")
        args = params.get("arguments") or {}
        template = PROMPT_TEXT.get(name)
        if template is None:
            return {"jsonrpc": "2.0", "id": rid, "error": {
                "code": -32602,
                "message": "unknown prompt %s" % name}}, []
        safe_args = defaultdict(str, {k: str(v) for k, v in args.items()})
        result = {"messages": [{"role": "user", "content": {
            "type": "text", "text": template.format_map(safe_args)}}]}
    elif method == "tools/call":
        args = (msg.get("params") or {}).get("arguments") or {}
        name = (msg.get("params") or {}).get("name", "")
        notifications = []
        if name == "add_resource":
            if EXTRA_RESOURCE not in RESOURCES:
                RESOURCES.append(EXTRA_RESOURCE)
                RESOURCE_TEXT[EXTRA_RESOURCE["uri"]] = "EXTRA CONTENT"
            notifications = ["notifications/resources/list_changed"]
            text = "resource published"
        elif name == "add_prompt":
            if EXTRA_PROMPT not in PROMPTS:
                PROMPTS.append(EXTRA_PROMPT)
            notifications = ["notifications/prompts/list_changed"]
            text = "prompt published"
        elif name == "echo_upper":
            text = str(args.get("text", "")).upper()
        else:
            text = "unknown tool %s" % name
        result = {"content": [{"type": "text", "text": text}]}
        return ({"jsonrpc": "2.0", "id": rid, "result": result},
                notifications)
    else:
        return {"jsonrpc": "2.0", "id": rid,
                "error": {"code": -32601, "message": "unknown method"}}, []
    return {"jsonrpc": "2.0", "id": rid, "result": result}, []


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):  # keep the selftest output clean
        pass

    def _read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        return json.loads(raw.decode("utf-8")) if raw else {}

    def _send_json(self, payload, status=200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_sse_frame(self, event, data):
        frame = ("event: %s\ndata: %s\n\n" % (event, data)).encode("utf-8")
        self.wfile.write(frame)
        self.wfile.flush()

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/messages":
            sid = (parse_qs(parsed.query).get("session_id") or [None])[0]
            session = self.server.sessions.get(sid) if sid else None
            if session is None:
                self._send_json({"error": "unknown session"}, status=404)
                return
            try:
                msg = self._read_json()
            except json.JSONDecodeError:
                self._send_json({"error": "bad json"}, status=400)
                return
            reply, notifications = dispatch(msg)
            if reply is not None:
                session.put(reply)
            for method in notifications:
                session.put({"jsonrpc": "2.0", "method": method})
            self.send_response(202)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if parsed.path not in ("/", "/sse-mode"):
            self._send_json({"error": "not found"}, status=404)
            return
        try:
            msg = self._read_json()
        except json.JSONDecodeError:
            self._send_json({"error": "bad json"}, status=400)
            return
        reply, notifications = dispatch(msg)
        if reply is None:
            self.send_response(202)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if parsed.path == "/sse-mode":
            # Notifications ride before the response in the same stream.
            frames = "".join(
                "event: message\ndata: %s\n\n" % json.dumps(
                    {"jsonrpc": "2.0", "method": method})
                for method in notifications)
            frames += ("event: message\ndata: %s\n\n" % json.dumps(reply))
            body = frames.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self._send_json(reply)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path != "/sse":
            self._send_json({"error": "not found"}, status=404)
            return
        sid = uuid.uuid4().hex
        session = queue.Queue()
        self.server.sessions[sid] = session
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            self._send_sse_frame("endpoint",
                                 "/messages?session_id=%s" % sid)
            while True:
                try:
                    reply = session.get(timeout=0.5)
                except queue.Empty:
                    if self.server.stopping.is_set():
                        break
                    continue
                self._send_sse_frame("message", json.dumps(reply))
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            self.server.sessions.pop(sid, None)


def start():
    """Start the stub on an ephemeral localhost port; return (httpd, port)."""
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    httpd.daemon_threads = True
    httpd.sessions = {}
    httpd.stopping = threading.Event()
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, httpd.server_address[1]


def stop(httpd):
    httpd.stopping.set()
    httpd.shutdown()
    httpd.server_close()
