# Phase 3 file guide

- `data/source/01_master_data.csv`: shared medicine details and safe storage limits.
- `data/source/03_manufacturer_delivery_data.csv`: deliveries, carriers, dates, quantities and freight costs.
- `data/source/04_warehouse_data.csv`: warehouse and zone reference values from inventory snapshots.
- `data/source/07_iot_streaming_data.csv`: official sensor events, when supplied. The current package copy does not contain this file.
- `data/runtime/iot_microbatches/`: append-only demo batches generated when official telemetry is missing. Rows carry `SimulationFlag=Y`.
- `data/runtime/traceability_mart.duckdb`: reporting database with shared dimensions and fact tables.
- `data/exports/`: CSVs loaded into Power BI.
- `code/traceability_pipeline.py`: generate demo readings, build, validate and export.
- `code/traceability_api.py`: Windows API called by Airflow under WSL.
- `airflow_dags/traceability_streaming_refresh_dag.py`: four tasks scheduled every minute.
- `sql/traceability_dashboard_queries.sql`: example analysis questions.
- `docs/PowerBI.Build.Guide.md`: suggested Power BI pages and visuals.
- `docs/RUNNING_COMMANDS.md`: startup and demo steps.

The synthetic batches are only for showing that ingestion and dashboard refresh work. Treat them as simulated data in the report and demo.
