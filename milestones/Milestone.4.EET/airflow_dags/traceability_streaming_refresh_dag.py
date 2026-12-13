"""One-minute IoT micro-batch ingestion and traceability mart refresh."""
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

from airflow.sdk import Param, dag, task


def call_api(path, body):
    base = os.environ.get("TRACEABILITY_API_URL", "http://172.17.128.1:8877")
    req = urllib.request.Request(base.rstrip("/") + path,
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=1800) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"API {path} failed: {exc.read().decode(errors='replace')}") from exc


@dag(
    dag_id="traceability_streaming_refresh",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    schedule="*/5 * * * *", catchup=False, max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(seconds=20)},
    params={
        "create_demo_batch": Param(True, type="boolean", title="Create demo IoT batch",
            description="Use only when the official IoT source file is unavailable. Generated rows are labeled simulated."),
        "rows_per_batch": Param(100, type="integer", minimum=1, maximum=10000, title="Rows per micro-batch"),
    },
    tags=["Phase3", "Traceability", "ColdChain", "IoT"],
)
def traceability_streaming_refresh():
    @task
    def ingest_iot_microbatch():
        from airflow.sdk import get_current_context
        ctx = get_current_context()
        if not ctx["params"]["create_demo_batch"]:
            return {"status": "using available source file", "simulation": False}
        return call_api("/telemetry/batch", {"rows": ctx["params"]["rows_per_batch"]})

    @task
    def build_traceability_mart(batch):
        return call_api("/mart/build", {})

    @task
    def validate_excursions_and_otif(build_result):
        return call_api("/mart/validate", {})

    @task
    def export_dashboard_tables(validation):
        return call_api("/mart/export", {})

    batch = ingest_iot_microbatch()
    built = build_traceability_mart(batch)
    checked = validate_excursions_and_otif(built)
    export_dashboard_tables(checked)


traceability_streaming_refresh()
