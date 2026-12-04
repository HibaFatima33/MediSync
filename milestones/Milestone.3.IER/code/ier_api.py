"""Small Windows-side API called by the WSL Airflow DAG."""
from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ier_pipeline import DEFAULT_RUNTIME, DEFAULT_SOURCE, build_mart, export_bi_data, prepare_snapshot, validate_mart


class Handler(BaseHTTPRequestHandler):
    source_dir = DEFAULT_SOURCE
    runtime_dir = DEFAULT_RUNTIME
    export_dir = Path(__file__).resolve().parents[1] / "data" / "exports"

    def respond(self, status: int, body: dict) -> None:
        payload = json.dumps(body, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:
        if self.path == "/health":
            self.respond(200, {"status": "ok", "service": "IER pipeline API"})
        else:
            self.respond(404, {"error": "Unknown endpoint."})

    def do_POST(self) -> None:
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size < 0 or size > 8192:
                raise ValueError("Request body is too large.")
            body = json.loads(self.rfile.read(size) or b"{}")
            if self.path == "/ier/prepare":
                if body.get("demo_carry_forward", False):
                    result = prepare_snapshot(self.source_dir, self.runtime_dir, body.get("snapshot_date"))
                else:
                    result = {"status": "using source snapshots", "demo_snapshot_created": False}
                self.respond(200, result)
            elif self.path == "/ier/build":
                self.respond(200, build_mart(self.source_dir, self.runtime_dir))
            elif self.path == "/ier/validate":
                self.respond(200, validate_mart(self.runtime_dir))
            elif self.path == "/ier/export":
                self.respond(200, export_bi_data(self.runtime_dir, self.export_dir))
            else:
                self.respond(404, {"error": "Unknown endpoint."})
        except Exception as error:
            self.respond(400, {"error": str(error)})

    def log_message(self, fmt: str, *args) -> None:
        print(f"IER API: {fmt % args}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8876)
    parser.add_argument("--source-dir", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--runtime-dir", type=Path, default=DEFAULT_RUNTIME)
    parser.add_argument("--export-dir", type=Path, default=Path(__file__).resolve().parents[1] / "data" / "exports")
    args = parser.parse_args()
    Handler.source_dir = args.source_dir
    Handler.runtime_dir = args.runtime_dir
    Handler.export_dir = args.export_dir
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"IER API ready at http://{args.host}:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
