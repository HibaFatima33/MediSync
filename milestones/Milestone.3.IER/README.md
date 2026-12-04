# Phase 2 — Inventory, Expiry and Replenishment (IER)

This package implements the IER data mart and prepares its Power BI inputs for Milestone 3. It uses the supplied medicine master, manufacturing, manufacturer delivery and daily warehouse snapshot files.

## What is included

- `code/ier_pipeline.py` reads source CSVs, builds DuckDB dimensions and facts, checks data, partitions snapshots by date and exports Power BI CSVs.
- `code/ier_api.py` lets Airflow in WSL call the pipeline on Windows.
- `airflow_dags/ier_inventory_refresh_dag.py` runs four ordered refresh tasks.
- `code/build_snapshot_summary.py` creates the latest summary used by the Excel files and required PDF report.
- `code/build_excel_deliverables.py` rebuilds the two required Excel files.
- `code/build_m1_style_ier_workbook.py` uses the original M1 DWH workbook as the template for M3 DWH Excel.
- `code/build_milestone_report.py` rebuilds the required five-page PDF report. Keep this code.
- `sql/ier_dashboard_queries.sql` contains the main inventory, expiry and FEFO analysis queries.
- `docs/PowerBI.Build.Guide.md` and `docs/PowerBI.Measures.dax` support the Power BI report.
- `docs/File.Purpose.Guide.md`, `docs/RUNNING_COMMANDS.md` and `docs/IER.Problem.Statement.And.Assumptions.md` explain files, run steps and metric limits.
- `data/source/` has the four input CSV files. `data/exports/` receives the tables to import into Power BI.

There is no HTML business dashboard in this version. Power BI Desktop is the business dashboard. The BI Excel workbook stays because it is a separate required Excel submission file.

The BI Excel workbook is intentionally simple: open `Start Here`, then choose `Inventory`, `Expiry Risk`, or `FEFO & Replenishment`. Its visible KPIs and summaries are Excel formulas over the latest exported inventory and expiry rows, stored in hidden data tabs. After a new pipeline refresh, rerun `code/build_excel_deliverables.py`; then open the workbook in Excel Desktop so it loads the refreshed CSV rows and recalculates. Use the Power BI report for interactive filters and its full dashboard.

## Data model

`DimMedicine` and `DimWarehouse` describe medicines and warehouse locations. `DimDate` supplies calendar labels. `FactInventorySnapshot` is one row per snapshot date, warehouse and medicine. `FactBatchExpirySnapshot` keeps lot-level expiry detail. `FactDeliveryLine` records each delivery line, while `FactManufacturingOrder` records each manufacturing order. Keeping these row meanings separate avoids counting stock multiple times.

## Two-refresh demonstration

Use the included Airflow DAG for both demo refreshes. Turn **Create a demo snapshot** on for each run. The demo copies the last stock quantities to a new date, marks those rows simulated and recalculates days to expiry; it does not represent real stock movement. Refresh the Power BI report separately after each successful Airflow run.

Follow `docs/RUNNING_COMMANDS.md` for all three terminals, Airflow, the two runs and Power BI refresh. Follow `docs/PowerBI.Build.Guide.md` for the dashboard build steps.

## Submission files

- `Milestone.3.IER.DWH.Excel.xlsx` — same seven-tab layout and colors as the original M1 design workbook.
- `Milestone.3.IER.BI.Excel.xlsx` — required Excel BI workbook.
- `Milestone.3.Report.pdf` — required report, maximum five pages.
- `video/Milestone.3.IER.DWH.BI.Video.Script.md` — split recording script for Hiba and Bilqees.
- `video/Milestone.3.IER.DWH.BI.Video.Placeholder.txt` — replace with the recorded video (maximum five minutes).
- Save the finished Power BI report as a PBIX file with the submission.

