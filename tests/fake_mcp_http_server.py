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

Use from the selftest in-process:
    server = start()          # returns (httpd, port)
    ... connect with {"url": "http://127.0.0.1:<port>"} ...
    stop(server)
"""
import json
import queue
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

TOOLS = [
    {"name": "echo_upper", "description": "Uppercase the given text",
     "inputSchema": {"type": "object",
                     "properties": {"text": {"type": "string"}},
                     "required": ["text"]}},
]


def dispatch(msg):
    """Answer one JSON-RPC request dict; None for a notification."""
    method = msg.get("method", "")
    rid = msg.get("id")
    if rid is None:
        return None  # notification: accepted, no reply
    if method == "initialize":
        result = {"protocolVersion": "2024-11-05", "capabilities": {},
                  "serverInfo": {"name": "fake-http", "version": "0"}}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        args = (msg.get("params") or {}).get("arguments") or {}
        name = (msg.get("params") or {}).get("name", "")
        if name == "echo_upper":
            text = str(args.get("text", "")).upper()
        else:
            text = "unknown tool %s" % name
        result = {"content": [{"type": "text", "text": text}]}
    else:
        return {"jsonrpc": "2.0", "id": rid,
                "error": {"code": -32601, "message": "unknown method"}}
    return {"jsonrpc": "2.0", "id": rid, "result": result}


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
            reply = dispatch(msg)
            if reply is not None:
                session.put(reply)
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
        reply = dispatch(msg)
        if reply is None:
            self.send_response(202)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if parsed.path == "/sse-mode":
            body = ("event: message\ndata: %s\n\n"
                    % json.dumps(reply)).encode("utf-8")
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
