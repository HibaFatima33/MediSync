# MediSync — Sales and Demand Intelligence

MediSync combines medicine sales and hospital demand data for reporting. The project uses Python, PostgreSQL, DuckDB, SQL, Apache Airflow and Power BI.

## Group Members

| Name | ERP |
| --- | --- |
| Hiba Fatima | 29005 |
| Bilqees Nazar | 31638 |

## Phase 1: Sales and Demand Intelligence

### Milestone 1: Data Warehouse and SQL

Milestone 1 builds the reporting warehouse through the SQL query layer.

- PostgreSQL stores incoming records in staging.
- Python validates and prepares the data.
- DuckDB stores seven dimensions and two fact tables.
- Three SQL queries answer sales and hospital-demand questions.
- The `pharma_phase1` Airflow DAG runs ingestion, warehouse loading and the SQL queries.
- A Power BI monitoring report shows pipeline measurements.
- The submission includes the prepared data snapshot and its data dictionary.

See the [Milestone 1 folder](milestones/Milestone.1.SDI.DWH/) for the report, Excel workbook, code, data and evidence.

**Milestone 1 video:** [Watch the recording](milestones/Milestone.1.SDI.DWH/video/Milestone.1.SDI.DWH.Video.mp4).

### Milestone 2: Business Intelligence and Refreshing

Milestone 2 adds a Power BI business dashboard with Sales, Hospital Demand and Sales Vs Demand pages. Filters and detail tables help users investigate changes in sales and hospital demand.

The `sales_demand_visuals` Airflow DAG runs four tasks: optional demo-data generation, PostgreSQL ingestion, validation and DuckDB loading, and the three SQL queries. After the DAG succeeds, refresh the Power BI report separately in Power BI Desktop using **Home → Refresh**.

The two demonstrated refreshes increased the DuckDB totals from 502,000 sales and 28,728 demand rows to 503,000 and 29,484, then to 504,000 and 30,240.

See the [Milestone 2 folder](milestones/Milestone.2.SDI.DWH/) for the report, Power BI file, Airflow code, refresh evidence and video.

**Milestone 2 video:** [Watch the recording](milestones/Milestone.2.SDI.DWH/video/Milestone.2.SDI.DWH.Video.mp4).

# Milestone 3 — Inventory, Expiry and Replenishment (IER)

This package builds an Inventory, Expiry and Replenishment data mart and prepares its data for an interactive Power BI dashboard. It uses the supplied medicine master, manufacturing, manufacturer delivery and daily warehouse snapshot files.

## What is included

- `code/ier_pipeline.py` reads the source CSV files, builds DuckDB dimensions and fact tables, checks the data, stores date-based snapshots and exports tables for Power BI.
- `code/ier_api.py` provides the Windows API called by Airflow running in WSL.
- `airflow_dags/ier_inventory_refresh_dag.py` runs the four refresh stages in order: prepare the daily snapshot, build the data mart, validate the results and export the Power BI tables.
- `code/build_snapshot_summary.py` creates a summary of the latest data for the Excel workbooks and report.
- `code/build_excel_deliverables.py` builds the required DWH and BI Excel workbooks.
- `code/build_m1_style_ier_workbook.py` formats the DWH workbook using the original Phase 1 workbook as a style reference.
- `code/build_milestone_report.py` rebuilds the required report PDF (maximum five pages).
- `sql/ier_dashboard_queries.sql` contains example queries for inventory, expiry and FEFO analysis.
- `docs/PowerBI.Build.Guide.md` and `docs/PowerBI.Measures.dax` help build the Power BI dashboard.
- `docs/File.Purpose.Guide.md`, `docs/RUNNING_COMMANDS.md` and `docs/IER.Problem.Statement.And.Assumptions.md` explain the files, run steps and metric assumptions.
- `data/source/` contains the input CSV files. `data/exports/` contains the tables exported for Power BI.

## Dashboard and Excel workbooks

Power BI Desktop is the interactive business dashboard. The required BI Excel workbook is a separate submission item; it is a simple, formula-based summary of the exported data, not the interactive Power BI report. It has a `Start Here` page and three views: `Inventory`, `Expiry Risk`, and `FEFO & Replenishment`. Supporting data is kept on hidden workbook tabs.

After a pipeline refresh, run `code/build_excel_deliverables.py` to rebuild the Excel workbooks from the latest exports. Open the workbooks in Excel Desktop to recalculate formulas. Refresh the Power BI report separately to load the updated exports.

## Data model

`DimMedicine` and `DimWarehouse` describe medicines and warehouse locations. `DimDate` provides calendar details. `FactInventorySnapshot` stores one row per snapshot date, warehouse and medicine. `FactBatchExpirySnapshot` stores expiry details for individual lots. `FactDeliveryLine` stores delivery lines, and `FactManufacturingOrder` stores manufacturing orders. These tables keep inventory, lot, delivery and manufacturing records at their correct levels of detail.

## Two-refresh demonstration

Run the included Airflow DAG twice and show each run completing successfully. When **Create a demo snapshot** is enabled, the pipeline copies the latest stock quantities to a new snapshot date, marks the new rows as simulated and recalculates days to expiry. This demonstrates the refresh process; the generated snapshot is simulated and does not represent real stock movement.

After each successful Airflow run, refresh Power BI separately and show the new snapshot date or updated values. Follow `docs/RUNNING_COMMANDS.md` for the terminals, Airflow runs and Power BI refresh. Follow `docs/PowerBI.Build.Guide.md` for dashboard setup.

## Submission files

- `Milestone.3.IER.DWH.Excel.xlsx` — the IER data warehouse design workbook, using the Phase 1 workbook as a visual template.
- `Milestone.3.IER.BI.Excel.xlsx` — the separate required BI Excel workbook with formula-based summaries.
- `Milestone.3.Report.pdf` — the project report, no more than five pages.
- `video/Milestone.3.IER.DWH.BI.Video.Script.md` — the recording script split between Hiba and Bilqees.
- `video/Milestone.3.IER.DWH.BI.Video.Placeholder.txt` — replace this placeholder with the final video, up to five minutes.
- The saved Power BI report (`.pbix`) — include the finished interactive dashboard with the submission.

## Phase 3: End-to-End Traceability and Cold-Chain Performance (Milestone 4)

The traceability mart connects IoT sensor readings with medicine storage limits, warehouse locations and delivery records. It flags temperature and humidity excursions, summarizes readings by hour, and reports delivery OTIF and freight cost.

The `traceability_streaming_refresh` Airflow DAG is scheduled for one-minute micro-batches and has four tasks: ingest a telemetry batch, build the DuckDB mart, validate excursion and delivery metrics, and export tables for Power BI. Refresh Power BI Desktop after each successful run to show the new readings.

See the [Milestone 4 EET folder](milestones/Milestone.4.EET/) for the DWH and BI workbooks, report, Power BI file, source code, run steps, and demo.

**Milestone 4 report:** [Open the report](milestones/Milestone.4.EET/Milestone.4.Report.pdf).

**Milestone 4 video:** [Watch the demo](milestones/Milestone.4.EET/video/Milestone.4.EET.DWH.BI.Video.mp4).

**Data note:** The current package includes the medicine, delivery and warehouse sources but not the official `07_iot_streaming_data.csv`. The DAG can create clearly labeled simulated sensor batches for demonstrating two refreshes. Do not present these generated readings as real sensor events. Add the official IoT CSV when available.

## Run the Project

See [RUNNING_COMMANDS.md](RUNNING_COMMANDS.md) for setup and execution instructions.

