# Milestone 3 IER file purpose guide

| Folder or file | Purpose |
| --- | --- |
| `airflow_dags/ier_inventory_refresh_dag.py` | Daily four-task Airflow workflow: prepare snapshot, build mart, validate, export Power BI tables. |
| `code/ier_pipeline.py` | Reads source CSVs, builds DuckDB dimensions and facts, validates, partitions snapshots by date, and exports BI CSVs. |
| `code/ier_api.py` | Windows API that Airflow in WSL calls for each pipeline stage. |
| `code/build_snapshot_summary.py` | Writes current counts and KPI summaries used to rebuild the Excel files and PDF report. |
| `code/build_excel_deliverables.py` | Rebuilds the required DWH and BI Excel files from the latest mart summary. |
| `code/build_ier_bi_excel.py` | Loads the latest inventory and expiry CSV exports into hidden source tabs, then builds visible BI KPIs and summaries with Excel formulas. |
| `code/build_m1_style_ier_workbook.py` | Uses the original M1 Excel book as the DWH workbook template; keep the M1 workbook beside the M3 folder. |
| `code/build_milestone_report.py` | Rebuilds the required five-page PDF report after the mart or dashboard evidence changes. Keep this code. |
| `data/source/01_master_data.csv` | Medicine attributes, storage limits, shelf life and planning settings. |
| `data/source/02_manufacturing_data.csv` | Production orders, released batches, expiry dates and batch unit costs. |
| `data/source/03_manufacturer_delivery_data.csv` | Manufacturer shipment lines and destination warehouse locations. |
| `data/source/04_warehouse_data.csv` | Daily warehouse lot snapshots, quantities, expiry flags and FEFO flags. |
| `data/runtime/ier_mart.duckdb` | Local runtime warehouse database; regenerate with the pipeline and do not commit. |
| `data/runtime/parquet/` | Fact snapshot tables partitioned into `SnapshotDate=YYYY-MM-DD` folders. |
| `data/exports/Dim*.csv` | Dimension tables to import into Power BI. |
| `data/exports/Fact*.csv` | Inventory, lot-expiry, delivery and manufacturing tables to import into Power BI. |
| `data/exports/workbook_content.json` | Latest counts and summary values used by the Excel and PDF rebuild scripts. |
| `sql/ier_dashboard_queries.sql` | SQL for stock risk, near-expiry value and FEFO compliance. |
| `docs/PowerBI.Build.Guide.md` | Power BI model, measures, dashboard pages and refresh notes. |
| `docs/PowerBI.Measures.dax` | DAX measures for Power BI Desktop. |
| `docs/RUNNING_COMMANDS.md` | Windows, WSL, API and Airflow run steps. |
| `docs/IER.Problem.Statement.And.Assumptions.md` | Problem definition, metric logic and data limitations. |
| `docs/IER.Fact.Constellation.png` | High-resolution diagram of three shared dimensions and four fact tables. |
| `evidence/IER.Fact.Constellation.Report.png` | Exact supplied data-mart diagram image used on page 2 of the report. |
| `evidence/PowerBI.Inventory.Overview.png` | Submitted inventory dashboard page screenshot, included in the report. |
| `evidence/PowerBI.Expiry.Risk.png` | Submitted expiry-risk dashboard page screenshot, included in the report. |
| `evidence/PowerBI.FEFO.Replenishment.png` | Submitted FEFO/replenishment dashboard page screenshot, included in the report. |
| `Milestone.3.IER.DWH.Excel.xlsx` | DWH design in the same seven-tab layout and colors as the original M1 workbook; its `Star.Schema` tab now includes the high-resolution constellation diagram below the written table map. |
| `Milestone.3.IER.BI.Excel.xlsx` | Required BI workbook with formula-based KPI cards, warehouse summaries, and charts. `Start Here` gives simple steps. Its hidden data tabs hold exported mart rows; rerun the Excel builder after an Airflow refresh to load updated exports. Use Power BI for its interactive filters. |
| `Milestone.3.Report.pdf` | Five-page plum report with the fact constellation, a separate page for each Power BI dashboard, chart explanations, data-engineering analysis, problems/solutions and refresh evidence. |
| `video/Milestone.3.IER.DWH.BI.Video.Script.md` | Easy English recording script split into Hiba and Bilqees sections, with commands and screens. |
| `video/Milestone.3.IER.DWH.BI.Video.Placeholder.txt` | Reminder to record and add the final video, maximum five minutes. |

