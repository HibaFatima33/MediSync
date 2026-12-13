"""Small Windows API for the Phase 3 Airflow DAG running under WSL."""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from traceability_pipeline import build_mart, export, generate_microbatch, validate


class Handler(BaseHTTPRequestHandler):
    def respond(self, status: int, payload: dict):
        body = json.dumps(payload, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size > 1_000_000:
                return self.respond(413, {"error": "Request is too large."})
            body = json.loads(self.rfile.read(size) or b"{}")
            if self.path == "/telemetry/batch":
                n = int(body.get("rows", 100))
                if not 1 <= n <= 10000: raise ValueError("rows must be between 1 and 10000")
                return self.respond(200, generate_microbatch(n, body.get("seed")))
            if self.path == "/mart/build": return self.respond(200, build_mart())
            if self.path == "/mart/validate": return self.respond(200, validate())
            if self.path == "/mart/export": return self.respond(200, export())
            return self.respond(404, {"error": "Unknown endpoint."})
        except Exception as exc:
            return self.respond(400, {"error": str(exc)})

    def log_message(self, fmt, *args):
        print("Traceability API:", fmt % args, flush=True)


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8877)
    a = p.parse_args()
    server = HTTPServer((a.host, a.port), Handler)
    print(f"Traceability API ready at http://{a.host}:{a.port}", flush=True)
    server.serve_forever()
