"""Master DAG for the Phase 4 enterprise fact constellation.

It can refresh the three existing marts, creates a small concurrent demo batch,
then builds, validates and exports the unified mart. The schedule is manual so
demo data is never generated in the background by accident.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

from airflow.sdk import Param, dag, get_current_context, task


def api_request(base_url: str, path: str, body: dict | None = None, method: str = "POST") -> dict:
    payload = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(
        base_url.rstrip("/") + path, data=payload,
        headers={"Content-Type": "application/json"}, method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=1800) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"{path} failed with HTTP {error.code}: {detail}") from error


def wait_for_api(url: str, name: str, timeout_seconds: int = 300) -> dict:
    deadline = time.monotonic() + timeout_seconds
    last_error = "not contacted yet"
    while time.monotonic() < deadline:
        try:
            status = api_request(url, "/health", method="GET")
            if status.get("status") in ("ok", "ready"):
                return {"service": name, "ready": True}
            last_error = str(status)
        except Exception as error:  # transient service startup is expected while the sensor waits
            last_error = str(error)
        time.sleep(5)
    raise TimeoutError(f"Timed out waiting for {name}: {last_error}")


@dag(
    dag_id="enterprise_fact_constellation_refresh",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=1), "execution_timeout": timedelta(minutes=45)},
    params={
        "refresh_sdi": Param(False, type="boolean", title="Rebuild Phase 1 SDI", description="Re-run SDI from its configured source files."),
        "refresh_ier": Param(False, type="boolean", title="Rebuild Phase 2 IER", description="Rebuild IER from its source files."),
        "demo_ier_snapshot": Param(False, type="boolean", title="Add simulated IER snapshot", description="Carry stock forward one day and label it simulated."),
        "refresh_eet": Param(False, type="boolean", title="Rebuild Phase 3 EET", description="Rebuild EET from its current inputs."),
        "demo_iot_batch": Param(False, type="boolean", title="Add simulated IoT batch", description="Add a clearly labeled telemetry batch before rebuilding EET."),
        "simulate_enterprise_operations": Param(True, type="boolean", title="Generate enterprise demo events", description="Create one simulated event for each of five operating streams."),
        "events_per_stream": Param(1, type="integer", minimum=1, maximum=100, title="Events per stream"),
    },
    tags=["MediSync", "Phase4Bonus", "Enterprise", "FactConstellation"],
)
def enterprise_fact_constellation_refresh():
    @task
    def wait_for_source_services() -> dict:
        services = [
            (os.environ.get("PHARMA_API_URL", "http://172.17.128.1:8765"), "SDI"),
            (os.environ.get("IER_API_URL", "http://172.17.128.1:8876"), "IER"),
            (os.environ.get("TRACEABILITY_API_URL", "http://172.17.128.1:8877"), "EET"),
            (os.environ.get("ENTERPRISE_API_URL", "http://172.17.128.1:8878"), "Enterprise"),
        ]
        return {"services": [wait_for_api(url, name) for url, name in services]}

    @task
    def refresh_sdi(services_ready) -> dict:
        ctx = get_current_context()
        if not ctx["params"]["refresh_sdi"]:
            return {"status": "using current SDI mart"}
        url = os.environ.get("PHARMA_API_URL", "http://172.17.128.1:8765")
        return api_request(url, "/run", {"require_postgres": False})

    @task
    def refresh_ier(sdi_result) -> dict:
        ctx = get_current_context()
        if not ctx["params"]["refresh_ier"]:
            return {"status": "using current IER mart"}
        url = os.environ.get("IER_API_URL", "http://172.17.128.1:8876")
        api_request(url, "/ier/prepare", {"demo_carry_forward": bool(ctx["params"]["demo_ier_snapshot"])})
        api_request(url, "/ier/build", {})
        api_request(url, "/ier/validate", {})
        return api_request(url, "/ier/export", {})

    @task
    def refresh_eet(ier_result) -> dict:
        ctx = get_current_context()
        if not ctx["params"]["refresh_eet"]:
            return {"status": "using current EET mart"}
        url = os.environ.get("TRACEABILITY_API_URL", "http://172.17.128.1:8877")
        if ctx["params"]["demo_iot_batch"]:
            api_request(url, "/telemetry/batch", {"rows": 100})
        api_request(url, "/mart/build", {})
        api_request(url, "/mart/validate", {})
        return api_request(url, "/mart/export", {})

    @task
    def simulate_enterprise_events(eet_result) -> dict:
        ctx = get_current_context()
        if not ctx["params"]["simulate_enterprise_operations"]:
            return {"status": "simulation skipped"}
        url = os.environ.get("ENTERPRISE_API_URL", "http://172.17.128.1:8878")
        return api_request(url, "/enterprise/simulate", {"events_per_stream": ctx["params"]["events_per_stream"]})

    @task
    def build_enterprise_mart(simulation) -> dict:
        url = os.environ.get("ENTERPRISE_API_URL", "http://172.17.128.1:8878")
        ctx = get_current_context()
        return api_request(url, "/enterprise/build", {"run_id": ctx["run_id"]})

    @task
    def validate_enterprise_mart(build_summary) -> dict:
        url = os.environ.get("ENTERPRISE_API_URL", "http://172.17.128.1:8878")
        return api_request(url, "/enterprise/validate", {})

    @task
    def export_enterprise_bi(validation) -> dict:
        url = os.environ.get("ENTERPRISE_API_URL", "http://172.17.128.1:8878")
        return api_request(url, "/enterprise/export", {})

    ready = wait_for_source_services()
    sdi = refresh_sdi(ready)
    ier = refresh_ier(sdi)
    eet = refresh_eet(ier)
    simulated = simulate_enterprise_events(eet)
    built = build_enterprise_mart(simulated)
    checked = validate_enterprise_mart(built)
    export_enterprise_bi(checked)


enterprise_fact_constellation_refresh()
