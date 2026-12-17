"""Windows-side API used by the Phase 4 Airflow master DAG."""
from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from enterprise_pipeline import (
    DEFAULT_EET_DB, DEFAULT_IER_DB, DEFAULT_SDI_DB, build_mart,
    export_tables, simulate_batch, validate_mart,
)


class Handler(BaseHTTPRequestHandler):
    sdi_db = DEFAULT_SDI_DB
    ier_db = DEFAULT_IER_DB
    eet_db = DEFAULT_EET_DB

    def respond(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/health":
            missing = [str(path) for path in (self.sdi_db, self.ier_db, self.eet_db) if not path.exists()]
            self.respond(200 if not missing else 503, {
                "status": "ready" if not missing else "source marts missing",
                "missing": missing,
            })
        else:
            self.respond(404, {"error": "Unknown endpoint."})

    def do_POST(self) -> None:
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size < 0 or size > 8192:
                raise ValueError("Request body is too large.")
            body = json.loads(self.rfile.read(size) or b"{}")
            args = (self.sdi_db, self.ier_db, self.eet_db)
            if self.path == "/enterprise/simulate":
                result = simulate_batch(
                    int(body.get("events_per_stream", 1)), body.get("seed"),
                    sdi_db=self.sdi_db, ier_db=self.ier_db, eet_db=self.eet_db,
                )
            elif self.path == "/enterprise/build":
                result = build_mart(*args, run_id=body.get("run_id"))
            elif self.path == "/enterprise/validate":
                result = validate_mart(*args)
            elif self.path == "/enterprise/export":
                result = export_tables(*args)
            else:
                self.respond(404, {"error": "Unknown endpoint."})
                return
            self.respond(200, result)
        except Exception as error:
            self.respond(400, {"error": str(error)})

    def log_message(self, fmt: str, *args) -> None:
        print("Enterprise API: " + fmt % args, flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="MediSync enterprise pipeline API")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8878)
    parser.add_argument("--sdi-db", type=Path, default=DEFAULT_SDI_DB)
    parser.add_argument("--ier-db", type=Path, default=DEFAULT_IER_DB)
    parser.add_argument("--eet-db", type=Path, default=DEFAULT_EET_DB)
    args = parser.parse_args()
    Handler.sdi_db, Handler.ier_db, Handler.eet_db = args.sdi_db, args.ier_db, args.eet_db
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Enterprise API ready at http://{args.host}:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
