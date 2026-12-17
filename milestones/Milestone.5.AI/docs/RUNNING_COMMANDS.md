# Run the Phase 4 Bonus enterprise workflow

The commands use the project root `D:\IDA'26\Project Phase 1`. Build each of the three phase marts at least once so its local DuckDB file exists. Then start the four Windows APIs. The master DAG does not alter the source database files unless you turn on their refresh options.

## Terminal 1 — Windows PowerShell: SDI API

Find the WSL gateway IP:

```powershell
wsl -d Ubuntu --exec sh -lc "ip route show default"
```

Use the address shown after `via` as `172.17.128.1` below (replace it if yours differs):

```powershell
cd "D:\IDA'26\Project Phase 1"
.\.venv\Scripts\python.exe .\milestones\Milestone.1.SDI.DWH\code\start_query_layer_api.py --host 0.0.0.0 --port 8765
```

## Terminal 2 — Windows PowerShell: IER API

```powershell
cd "D:\IDA'26\Project Phase 1"
.\.venv\Scripts\python.exe .\milestones\Milestone.3.IER\code\ier_api.py --host 0.0.0.0 --port 8876
```

## Terminal 3 — Windows PowerShell: EET API

```powershell
cd "D:\IDA'26\Project Phase 1"
.\.venv\Scripts\python.exe .\milestones\Milestone.4.EET\code\traceability_api.py --host 0.0.0.0 --port 8877
```

## Terminal 4 — Windows PowerShell: enterprise API

```powershell
cd "D:\IDA'26\Project Phase 1"
.\.venv\Scripts\python.exe .\milestones\Phase.4.Bonus.Enterprise\code\enterprise_api.py --host 0.0.0.0 --port 8878
```

Keep all four API windows open. They listen for Airflow requests from WSL.

## Terminal 5 — WSL: copy the master DAG

In PowerShell:

```powershell
wsl -d Ubuntu
```

At the Ubuntu prompt:

```bash
mkdir -p /home/p/airflow/dags
cp "/mnt/d/IDA'26/Project Phase 1/milestones/Phase.4.Bonus.Enterprise/airflow_dags/enterprise_master_refresh_dag.py" /home/p/airflow/dags/
exit
```

If Airflow is already running, do not start another copy.

## Terminal 6 — WSL: start Airflow only if it is not already running

In PowerShell, open Ubuntu:

```powershell
wsl -d Ubuntu
```

At the Ubuntu prompt, use the same WSL gateway IP found at the start:

```bash
source /home/p/pharma-airflow/.venv/bin/activate
export AIRFLOW_HOME=/home/p/airflow
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export PHARMA_API_URL=http://172.17.128.1:8765
export IER_API_URL=http://172.17.128.1:8876
export TRACEABILITY_API_URL=http://172.17.128.1:8877
export ENTERPRISE_API_URL=http://172.17.128.1:8878
airflow standalone
```

Open `http://localhost:8080`, find `enterprise_fact_constellation_refresh`, and trigger it. Leave the three source-refresh options off for the first run; the DAG will use the current marts. Leave **Generate enterprise demo events** on. Each run then adds five demo events: one each for a production release, shipment receipt, warehouse snapshot, sale and sensor reading. Set **Events per stream** to `1` for the quick demo. Every generated event is labeled `Y` for simulated.

For a second refresh, trigger the DAG again. The event count increases by five and `FactEnterpriseRun` gets one more successful run. After the DAG succeeds, open Power BI Desktop and use **Home → Refresh** to reload the exported CSVs.

## Rebuild the Excel files and report after a refresh

The DAG rebuilds and exports the mart. To update the companion Excel files and PDF with the latest counts too, run this in PowerShell after the DAG finishes:

```powershell
cd "D:\IDA'26\Project Phase 1"
.\.venv\Scripts\python.exe .\milestones\Phase.4.Bonus.Enterprise\code\build_deliverables.py
```

This reads the enterprise DuckDB database and regenerates both Excel workbooks, the constellation image and the report. It does not add another simulation batch. In Power BI, use **Home → Refresh** separately.

## Terminal 7 — Windows PowerShell: inspect the result

```powershell
cd "D:\IDA'26\Project Phase 1"
.\.venv\Scripts\python.exe -c "import duckdb; c=duckdb.connect(r'milestones\Phase.4.Bonus.Enterprise\data\runtime\enterprise_mart.duckdb', read_only=True); print('Sales:',c.execute('SELECT count(*) FROM FactPharmacySales').fetchone()[0]); print('Hospital demand:',c.execute('SELECT count(*) FROM FactHospitalDemand').fetchone()[0]); print('Latest inventory date:',c.execute('SELECT max(BaselineSnapshotDate) FROM FactEnterpriseStockPosition').fetchone()[0]); print('Simulation events:',c.execute('SELECT count(*) FROM FactEnterpriseSimulationEvent').fetchone()[0]); print('Enterprise runs:',c.execute('SELECT count(*) FROM FactEnterpriseRun').fetchone()[0]); print('Latest SLA:',c.execute('SELECT SLAStatus FROM FactEnterpriseRun ORDER BY FinishedAtUTC DESC LIMIT 1').fetchone()[0]); c.close()"
```

The expected row counts depend on which source refresh options you select and the current local phase databases. Use the values printed by your run rather than quoting fixed totals.

## Optional: run a continuous five-stream simulation from PowerShell

```powershell
cd "D:\IDA'26\Project Phase 1"
.\.venv\Scripts\python.exe .\milestones\Phase.4.Bonus.Enterprise\code\enterprise_pipeline.py simulate --continuous --interval-seconds 5 --duration-seconds 120 --events-per-stream 1
```

This runs for two minutes. Omit `--duration-seconds 120` to keep it running until `Ctrl+C`. Rebuild the enterprise mart afterward to refresh the dashboard CSVs.

## Stop

The master DAG has no schedule; trigger it manually for each demo refresh. Press **Ctrl+C** in the Airflow window, then in each API window when finished.
