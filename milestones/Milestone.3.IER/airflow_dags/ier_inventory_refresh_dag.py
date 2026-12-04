"""Daily IER snapshot and warehouse refresh orchestrated by Airflow."""
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

from airflow.sdk import Param, dag, get_current_context, task


def call_api(endpoint, body):
    base_url = os.environ.get("IER_API_URL", "http://172.17.128.1:8876")
    request = urllib.request.Request(
        base_url.rstrip("/") + endpoint,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=1800) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"IER API {endpoint} failed: {detail}") from error


@dag(
    dag_id="ier_inventory_refresh",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    schedule="@daily",
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=1)},
    params={
        "demo_carry_forward": Param(
            False, type="boolean", title="Create a demo snapshot",
            description="Turn on only for a demo when no new warehouse extract is available. The copied stock is labeled simulated.",
        )
    },
    tags=["IER", "Inventory", "Expiry", "Replenishment"],
)
def ier_inventory_refresh():
    @task
    def prepare_daily_snapshot():
        context = get_current_context()
        return call_api("/ier/prepare", {
            "demo_carry_forward": bool(context["params"]["demo_carry_forward"]),
            "run_id": context["run_id"],
        })

    @task
    def build_inventory_mart(preparation):
        return call_api("/ier/build", {})

    @task
    def validate_snapshot_and_metrics(build_summary):
        return call_api("/ier/validate", {})

    @task
    def export_bi_tables(validation):
        return call_api("/ier/export", {})

    prepared = prepare_daily_snapshot()
    built = build_inventory_mart(prepared)
    checked = validate_snapshot_and_metrics(built)
    export_bi_tables(checked)


ier_inventory_refresh()
