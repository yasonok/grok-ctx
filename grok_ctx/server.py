"""Small HTTP interface for the local context service.

The server binds to 127.0.0.1 only. Every endpoint accepts GET with query
parameters and POST with a JSON body.
"""
from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import answering, context, store

HOST = "127.0.0.1"
DEFAULT_PORT = 8080
MAX_PORT = 65535

UTF8 = "application/json; charset=utf-8"


class Handler(BaseHTTPRequestHandler):
    server_version = "grok-ctx"
    corpus = None  # set by create_server, keeps the demo data in one place

    def log_message(self, fmt, *args):  # keep the console quiet
        return

    # ---------------------------------------------------------- helpers --
    def _send(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", UTF8)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _params(self) -> dict:
        parsed = urlparse(self.path)
        raw = parse_qs(parsed.query)
        params = {key: values[0] for key, values in raw.items()}
        if self.command == "POST":
            length = int(self.headers.get("Content-Length") or 0)
            if length:
                try:
                    body = json.loads(self.rfile.read(length).decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    body = {}
                if isinstance(body, dict):
                    params.update({k: v for k, v in body.items()
                                   if v is not None})
        return params

    @staticmethod
    def _int(params: dict, key: str, default: int) -> int:
        try:
            return int(params.get(key, default))
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _filters(params: dict) -> dict:
        value = params.get("filters")
        if isinstance(value, dict):
            return value
        if isinstance(value, str) and value.strip():
            try:
                parsed = json.loads(value)
            except ValueError:
                return {}
            return parsed if isinstance(parsed, dict) else {}
        return {}

    # ------------------------------------------------------------ routes --
    def do_GET(self):
        self._dispatch()

    def do_POST(self):
        self._dispatch()

    def _dispatch(self):
        route = urlparse(self.path).path.rstrip("/") or "/"
        params = self._params()
        corpus = self.corpus

        if route == "/health":
            self._send({"status": "ok", "host": HOST, "port": DEFAULT_PORT,
                        "features": ["search", "ctx", "expand", "ask"]})
            return

        if route == "/ctx":
            query = str(params.get("query") or "")
            budget = self._int(params, "budget", context.DEFAULT_BUDGET)
            text = context.ctx(query, budget, corpus=corpus)
            self._send({"query": query, "budget": budget,
                        "chars": len(text), "text": text})
            return

        if route == "/expand":
            ref = str(params.get("ref") or "")
            text = context.expand(ref, corpus=corpus)
            self._send({"ref": ref, "chars": len(text), "text": text})
            return

        if route == "/search":
            query = str(params.get("query") or "")
            k = self._int(params, "k", 5)
            filters = self._filters(params)
            include_code = str(params.get("include_code", "")).lower() in \
                ("1", "true", "yes")
            include_fiction = str(params.get("include_fiction", "")).lower() in \
                ("1", "true", "yes")
            hits = store.search(query, k=k, filters=filters,
                                include_code=include_code,
                                include_fiction=include_fiction, corpus=corpus)
            self._send({"query": query, "k": k, "filters": filters,
                        "count": len(hits), "results": hits})
            return

        if route == "/ask":
            query = str(params.get("query") or "")
            budget = self._int(params, "budget", context.DEFAULT_BUDGET)
            try:
                result = answering.answer(query, budget, corpus=corpus)
            except Exception as exc:  # missing key or API failure
                self._send({"error": str(exc), "type": type(exc).__name__},
                           status=400)
                return
            self._send(result)
            return

        self._send({"error": "unknown endpoint", "path": route}, status=404)


def create_server(host: str = HOST, port: int = DEFAULT_PORT,
                  corpus: dict | None = None) -> ThreadingHTTPServer:
    """Create the HTTP server. Only 127.0.0.1 is allowed."""
    if host != HOST:
        raise ValueError("this service only binds to %s" % HOST)
    handler = type("BoundHandler", (Handler,), {"corpus": corpus})
    return ThreadingHTTPServer((host, int(port)), handler)


def main() -> None:
    parser = argparse.ArgumentParser(description="grok-ctx local service")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--host", default=HOST)
    args = parser.parse_args()
    if not (0 < args.port <= MAX_PORT):
        parser.error("port must be between 1 and %d" % MAX_PORT)
    server = create_server(args.host, args.port)
    print("grok-ctx listening on http://%s:%d" % (args.host, args.port))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
