# Milestone 3 IER: run steps

Use three VS Code terminals from the project root: `D:\IDA'26\Project Phase 1`.
The M3 folder is `milestones\Milestone.3.IER`.

## First-time setup only

If you do not have the project environment yet, create it and install the packages once:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\milestones\Milestone.3.IER\requirements.txt
```

The business dashboard is made in Power BI Desktop. Airflow exports the CSVs; it does not create an HTML dashboard.

## Terminal 1 — Windows API

In PowerShell, find the current WSL gateway address:

```powershell
wsl -d Ubuntu --exec sh -lc "ip route show default"
```

Use the number after `via` in the next command instead of `172.17.128.1`. Start the API and leave this terminal open:

```powershell
cd "D:\IDA'26\Project Phase 1"
.\.venv\Scripts\python.exe .\milestones\Milestone.3.IER\code\ier_api.py --host 172.17.128.1 --port 8876
```

## Terminal 2 — copy the DAG to WSL

In a second PowerShell terminal, enter Ubuntu:

```powershell
wsl -d Ubuntu
```

At the Ubuntu prompt, run:

```bash
mkdir -p /home/p/airflow/dags
cp "/mnt/d/IDA'26/Project Phase 1/milestones/Milestone.3.IER/airflow_dags/ier_inventory_refresh_dag.py" /home/p/airflow/dags/
exit
```

## Terminal 3 — start Airflow in WSL

In a third PowerShell terminal:

```powershell
wsl -d Ubuntu
```

At the Ubuntu prompt, start the existing Airflow environment. Use the same gateway address that you used for the API:

```bash
source /home/p/pharma-airflow/.venv/bin/activate
export AIRFLOW_HOME=/home/p/airflow
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export IER_API_URL=http://172.17.128.1:8876
airflow standalone
```

Leave Airflow running. Open `http://localhost:8080`, find and enable `ier_inventory_refresh`, then trigger it.

## Run the two refreshes

Set **Create a demo snapshot** to `True` in the Airflow trigger form for each of two runs. Wait until all four tasks turn green before starting the next run:

1. `prepare_daily_snapshot` — uses the source snapshot, or makes a clearly labelled demo copy for the next date.
2. `build_inventory_mart` — builds the dimensions and facts in DuckDB.
3. `validate_snapshot_and_metrics` — checks the latest snapshot and calculates stock and expiry measures.
4. `export_bi_tables` — writes the CSV files Power BI reads, plus the summary for the Excel files and PDF report.

The demo copy carries stock forward and advances the date. It does not pretend that real receipts, shipments or stock movement happened.

## Check that dates and row counts changed

After each successful Airflow run, use another PowerShell terminal:

```powershell
cd "D:\IDA'26\Project Phase 1"
.\.venv\Scripts\python.exe -c "import duckdb; c=duckdb.connect(r'milestones\Milestone.3.IER\data\runtime\ier_mart.duckdb', read_only=True); print('Inventory:', c.execute('SELECT count(*), count(DISTINCT SnapshotDate), max(SnapshotDate) FROM FactInventorySnapshot').fetchone()); print('Expiry lots:', c.execute('SELECT count(*), count(DISTINCT SnapshotDate), max(SnapshotDate) FROM FactBatchExpirySnapshot').fetchone()); c.close()"
```

Each line shows total rows, number of snapshot dates, and latest date. Use your actual before-and-after values in the video; extra demo runs change the totals.

## Refresh Power BI

After each successful Airflow run, open the IER PBIX in Power BI Desktop and select **Home → Refresh**. The pipeline updates the same CSV export files; Power BI reads their new contents. Show the new snapshot date and changed values. The Power BI page-building guide is in `PowerBI.Build.Guide.md`.

## Rebuild the required submission files

After the two refreshes and the dashboard work, rebuild the required Excel files and five-page PDF from the latest summary. Close a file first if it is open in Excel or a PDF viewer.

```powershell
.\.venv\Scripts\python.exe .\milestones\Milestone.3.IER\code\build_excel_deliverables.py
.\.venv\Scripts\python.exe .\milestones\Milestone.3.IER\code\build_milestone_report.py
```

The DWH Excel uses the original M1 seven-tab template. Keep the M1 workbook at `milestones\Milestone.1.SDI.DWH\Milestone.1.SDI.DWH.Excel.xlsx` so the builder can reuse its colors and layout. The BI Excel is a required Excel deliverable, separate from the Power BI dashboard.

The BI Excel builder imports the latest exported inventory and expiry CSV rows into hidden data tabs. Its visible KPI cards and summaries are Excel formulas. Rerun the builder after the Airflow refreshes, then open the workbook in Excel Desktop to recalculate and show the updated snapshot.

## Stop services

Wait for tasks to finish. Press **Ctrl+C** in the API and Airflow terminals.

