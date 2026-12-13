# Phase 3 — run the pipeline and refresh Power BI

Use the project root `D:\IDA'26\Project Phase 1`. You need Windows PowerShell, Ubuntu/WSL with the existing Airflow environment, and Power BI Desktop. The Phase 3 DAG runs every minute and can also be triggered manually.

## One-time setup

Run in PowerShell only if dependencies are not installed in the project `.venv` yet:

```powershell
cd "D:\IDA'26\Project Phase 1"
.\.venv\Scripts\python.exe -m pip install -r .\milestones\Milestone.4.EET\requirements.txt
```

The available package does not contain the official `07_iot_streaming_data.csv`. If you have it, place it here before running the mart:

```text
milestones\Milestone.4.EET\data\source\07_iot_streaming_data.csv
```

Without that file, keep **Create demo IoT batch** on. Airflow will add 100 simulated sensor readings per run, marked `SimulationFlag=Y`.

## Terminal 1 — Windows PowerShell: find WSL gateway and start API

First find the address WSL uses to reach Windows:

```powershell
wsl -d Ubuntu --exec sh -lc "ip route show default"
```

Use the number after `via` as the host address below. The example uses `172.17.128.1`:

```powershell
cd "D:\IDA'26\Project Phase 1"
.\.venv\Scripts\python.exe .\milestones\Milestone.4.EET\code\traceability_api.py --host 172.17.128.1 --port 8877
```

Leave this terminal open. If your gateway differs, replace `172.17.128.1` with your address in both the API command and Airflow's `TRACEABILITY_API_URL` below.

## Terminal 2 — PowerShell: copy the DAG into Airflow's WSL folder

```powershell
wsl -d Ubuntu
```

At the Ubuntu prompt, run:

```bash
mkdir -p /home/p/airflow/dags
cp "/mnt/d/IDA'26/Project Phase 1/milestones/Milestone.4.EET/airflow_dags/traceability_streaming_refresh_dag.py" /home/p/airflow/dags/
exit
```

If Airflow is already running, its scheduler should detect the new DAG. Do not start a second Airflow instance on port 8080.

## Terminal 3 — PowerShell, then Ubuntu/WSL: start Airflow if it is not already running

In PowerShell:

```powershell
wsl -d Ubuntu
```

At the Ubuntu prompt:

```bash
source /home/p/pharma-airflow/.venv/bin/activate
export AIRFLOW_HOME=/home/p/airflow
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export TRACEABILITY_API_URL=http://172.17.128.1:8877
airflow standalone
```

Use the same gateway number in the URL that you used for the API. Leave Airflow running and open `http://localhost:8080` in your browser.

## Run the two refreshes in Airflow

1. Find and enable `traceability_streaming_refresh`.
2. Trigger it once. Keep **Create demo IoT batch** enabled and **Rows per micro-batch** at `100`.
3. Wait until all four tasks are green: `ingest_iot_microbatch`, `build_traceability_mart`, `validate_excursions_and_otif`, and `export_dashboard_tables`.
4. Trigger it a second time and again wait for all four green tasks.
5. Pause the DAG after the second run so its one-minute schedule does not add extra demo batches.

## Terminal 4 — PowerShell: check the counts after each run

Run this from the project root after the Airflow run succeeds:

```powershell
cd "D:\IDA'26\Project Phase 1"
.\.venv\Scripts\python.exe -c "import duckdb; c=duckdb.connect(r'milestones\Milestone.4.EET\data\runtime\traceability_mart.duckdb', read_only=True); print('Telemetry rows:', c.execute('SELECT count(*) FROM FactTelemetryReading').fetchone()[0]); print('Micro-batches:', c.execute('SELECT count(DISTINCT MicroBatchID) FROM FactTelemetryReading').fetchone()[0]); print('Latest event:', c.execute('SELECT max(EventTimestampUTC) FROM FactTelemetryReading').fetchone()[0]); print('Temperature excursions:', c.execute('SELECT count(*) FROM FactTelemetryReading WHERE TemperatureExcursionFlag').fetchone()[0]); print('Humidity excursions:', c.execute('SELECT count(*) FROM FactTelemetryReading WHERE HumidityExcursionFlag').fetchone()[0]); c.close()"
```

The included starting mart has 100 simulated readings. If you run exactly two Airflow refreshes with 100 rows each and no scheduled run occurs between them, expect 200 readings after run one and 300 after run two. Use the values printed on your computer in the demo.

## Power BI: load once, then refresh after each Airflow run

The initial mart CSVs are in `milestones\Milestone.4.EET\data\exports\`. In Power BI Desktop, use **Get data → Text/CSV** to load:

- `DimMedicine.csv`, `DimWarehouse.csv`, `DimVehicle.csv`, `DimDevice.csv`
- `FactTelemetryReading.csv`, `FactHourlyThermalExposure.csv`, `FactDeliveryPerformance.csv`

Build the pages using `PowerBI.Build.Guide.md`, then save the report as `Milestone.4.Traceability.pbix` in the Phase 3 folder. After each successful Airflow run, select **Home → Refresh** in Power BI and show the newer event time and row count. Keep the `SimulationFlag` visible or explain that demo sensor rows are simulated.

## Stop services

Pause the DAG. Press **Ctrl+C** in the Airflow terminal, then **Ctrl+C** in the API terminal when you are done.
