# Phase 4 Bonus — Enterprise Inventory Intelligence

This bonus brings the Phase 1 Sales and Demand Intelligence, Phase 2 Inventory/Expiry/Replenishment, and Phase 3 End-to-End Traceability marts into one enterprise fact constellation. The source mart databases stay separate and are read-only during integration.

## What it does

- Shares medicine, date and warehouse dimensions across the three marts, while keeping each fact table at its original level of detail.
- Orchestrates optional source-mart refreshes, a five-stream demo generator, the enterprise build, validation and Power BI CSV export in one Airflow DAG.
- Generates concurrent demo events for manufacturing releases, shipment receipts, warehouse snapshots, sales transactions and IoT readings. Every generated row has `SimulationFlag=Y`.
- Calculates a projected warehouse stock position from the latest IER snapshot plus simulated release, receipt and sales changes. The projection is clearly labeled as simulated.
- Exports pipeline table counts and enterprise run duration/SLA status for the separate data-engineering health page.

## Main files

- `code/enterprise_pipeline.py` — builds, validates and exports the unified DuckDB mart; also runs the concurrent event generator.
- `code/enterprise_api.py` — Windows API called by the master Airflow DAG.
- `code/build_deliverables.py` — refreshes both workbooks, the constellation PNG and the report from the enterprise DuckDB mart.
- `airflow_dags/enterprise_master_refresh_dag.py` — orchestrates the three phase APIs and enterprise integration with health polling, task order, retries and timeouts.
- `sql/enterprise_dashboard_queries.sql` — safe aggregate-first examples. Do not join fact tables directly.
- `docs/Enterprise.Fact.Constellation.dbml` and `docs/Enterprise.Fact.Constellation.ClassDiagram.mmd` — editable model diagrams.
- `docs/PowerBI.Build.Guide.md` and `docs/PowerBI.Measures.dax` — dashboard pages, exact fields, relationships and measures.
- `docs/Data.Model.And.Assumptions.md` — table grains, shared keys, assumptions and simulation limits.
- `docs/RUNNING_COMMANDS.md` — step-by-step Windows / WSL / Airflow run instructions.
- `docs/File.Purpose.Guide.md` — simple guide to the package files.
- `Milestone.4.Bonus.Enterprise.DWH.Excel.xlsx` — M1-style warehouse design workbook.
- `Milestone.4.Bonus.Enterprise.BI.Excel.xlsx` — lightweight formula-based companion summary workbook.
- `Milestone.4.Bonus.Report.pdf` — short report on the constellation, two dashboards, decisions and assumptions.
- `video/Phase4.Bonus.Demo.Script.md` — concise presentation and two-refresh demo script.
- `docs/Enterprise.Fact.Constellation.png` — high-resolution constellation diagram, embedded in the DWH workbook and report.

## Important grain rule

The shared dimensions filter many facts. The facts are not joined to each other. This avoids multiplying sales, demand, inventory or sensor totals when a single medicine has multiple rows in different marts.

## Data note

Run the component marts first so the local DuckDB databases exist at the paths in `code/enterprise_pipeline.py`. Enterprise runtime databases, generated events and Power BI CSV exports are created locally and are excluded from Git; they are built with the run commands. Phase 1 facts do not contain a reliable simulation flag, so the enterprise layer marks them `NotFlagged`. New bonus demo events are always labeled simulated. The BI Excel workbook is a refreshable companion; the interactive Power BI report is built from the CSV exports using the guide, and is not the same file as the Excel workbook.
