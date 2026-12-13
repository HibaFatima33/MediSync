# Phase 3 — End-to-End Traceability and Cold-Chain Performance

This package implements Phase 3, Milestone 4: ingest IoT readings in short micro-batches, flag temperature or humidity excursions against the medicine master limits, summarize exposure by hour, and analyze delivery OTIF and freight costs.

## Pipeline stages

1. Ingest an official IoT file or create a small, clearly labeled demo micro-batch.
2. Build the DuckDB mart with shared medicine, warehouse, vehicle and device dimensions.
3. Validate telemetry and calculate excursion and delivery metrics.
4. Export mart tables as CSV files for Power BI.

The Airflow DAG is `traceability_streaming_refresh`. Its schedule is every minute, within the requested 1–5 minute micro-batch pattern. Pause the DAG outside the demo. Airflow controls order and retries; the API runs local Windows pipeline code.

## Included files

- `code/traceability_pipeline.py` — micro-batch generation, mart build, validation and export.
- `code/traceability_api.py` — API bridge between Airflow in WSL and Windows.
- `airflow_dags/traceability_streaming_refresh_dag.py` — four modular Airflow tasks.
- `code/build_phase3_excel.py` — creates the simple Phase 3 DWH design workbook.
- `code/build_phase3_report.py` — creates the report with assumptions and dashboard explanations.
- `sql/traceability_dashboard_queries.sql` — excursion, shipment and carrier queries.
- `docs/RUNNING_COMMANDS.md` — startup and two-refresh demonstration.
- `docs/File.Purpose.Guide.md` — plain-language file guide.
- `data/source/` — shared master, delivery and warehouse files.
- `data/exports/` — CSV tables to load in Power BI.
- `Milestone.4.EET.DWH.Excel.xlsx` and `Milestone.4.EET.BI.Excel.xlsx` — the DWH and BI workbooks.
- `Milestone.4.Report.pdf` — the five-page project report.
- `video/Milestone.4.EET.DWH.BI.Video.mp4` and `video/Milestone.4.EET.DWH.BI.Video.Script.md` — demo video and recording script.
- `docs/Fact.Constellation.dbml` and `docs/Fact.Constellation.ClassDiagram.mmd` — editable data-model diagram sources.

## Data model

`FactTelemetryReading` holds validated sensor events with each medicine's allowed limits and calculated excursion flags. `FactHourlyThermalExposure` summarizes temperatures and humidity by hour and operating location. `FactDeliveryPerformance` holds delivery dates, quantities, freight and calculated on-time-in-full status. The three facts remain at separate grains to avoid multiplying sensor or delivery counts in combined visuals.

Shared dimensions: `DimMedicine`, `DimWarehouse`, `DimVehicle` (carrier/transport details), and `DimDevice`.

## Data assumption and source gap

The available source copy does not include `07_iot_streaming_data.csv`. Add the official file to `data/source/` when available. Until then, the DAG can generate labeled synthetic sensor events to demonstrate the pipeline and dashboard refresh. These readings are not real observations. The provided delivery file is used for OTIF and freight analysis. See the report assumptions and running guide before recording.

## Power BI

Power BI Desktop is the interactive BI dashboard. The completed report is `bi_dashboard/Milestone.4.Traceability.pbix`. After each successful DAG run, refresh it from the exported tables and show the updated reading count and latest event time. The recording script in `video/` explains what to show and say.

