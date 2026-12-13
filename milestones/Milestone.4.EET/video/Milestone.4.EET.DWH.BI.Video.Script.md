# Milestone 4 EET Demo Script

**Target length:** 4:45–5:00. Keep the demo batch labelled as simulated. Refresh the DWH twice, and refresh Power BI after each run.

| Time | Command or screen to show | What to say |
| --- | --- | --- |
| 0:00–0:15 — Hiba | Show the title page with both names. | “Assalamualaikum. I’m Hiba, and my teammate is Bilqees. Our project follows medicine deliveries and checks whether the cold chain stayed within safe limits.” |
| 0:15–0:35 — Hiba | In VS Code or File Explorer, open `milestones/Milestone.4.EET/data/source/`. Show the medicine, delivery, and warehouse files. | “These files describe medicines, deliveries, and warehouses. The shared folder does not include the official IoT readings, so our demo creates clearly labelled sample sensor readings.” |
| 0:35–0:55 — Hiba | Open `Milestone.4.EET.BI.Excel.xlsx` and show the `Star.Schema` tab. Point to the four dimensions and three facts. | “Medicine, warehouse, vehicle, and device are the shared dimensions. The three fact tables keep sensor events, hourly summaries, and delivery lines separate, so we do not count the same records twice.” |
| 0:55–1:15 — Hiba | Open Airflow at `http://localhost:8080`. Open `traceability_streaming_refresh` and point to its four tasks. | “Airflow runs four steps in order: make or read an IoT batch, build the DuckDB mart, validate the results, and export tables for Power BI.” |
| 1:15–1:40 — Hiba | In Airflow, trigger the DAG. Keep **Create demo IoT batch** enabled and use 100 rows. Show the run turning green. | “This is refresh one. The 100 readings are simulated for the demo and are marked as simulated in the data.” |
| 1:40–1:55 — Hiba | In PowerShell, run the count check below. | “The database now contains the first batch. I’m checking its row count, batch ID, latest event time, and temperature breaches.” |
| 1:55–2:15 — Hiba | Trigger the same Airflow DAG a second time with **Create demo IoT batch** enabled. Wait for all four tasks to succeed. | “This is refresh two. A new micro-batch is added, then the mart is rebuilt, checked, and exported again.” |
| 2:15–2:30 — Hiba | Run the same count check again and point out that the batch count increased. Hand the screen to Bilqees. | “The second batch is saved separately, and the total reading count has increased. Bilqees will show how the refreshed data appears in the report.” |
| 2:30–3:10 — Bilqees | Open Power BI and select **Home → Refresh**. Show the `Cold-Chain Excursions` page. Point to breach cards and the medicine/zone charts. | “This page helps us find possible temperature and humidity issues. The bar charts show which medicines and zones need a closer look. Our demo readings are simulated, not live sensor data.” |
| 3:10–3:20 — Bilqees | If temperature or humidity cards show totals such as 1.95K or 5.94K, pause on those cards and correct the aggregation to **Maximum** or **Average** before recording. | “Temperature and humidity are readings, so we use a maximum or average. We do not add them together.” |
| 3:20–3:55 — Bilqees | Open the `Hourly Exposure` page. Show the hourly chart, warehouse breach chart, and detail table. | “This page groups readings by hour and location. Our demo batch covers a short time window, so it shows only a small time range. With more sensor history, the trend becomes more useful.” |
| 3:55–4:35 — Bilqees | Open `Delivery Performance`. Show OTIF, freight, per-pack cost, carrier chart, and shipped-versus-received chart. | “This page checks delivery service and cost. OTIF means the delivery arrived on time and the full shipped quantity was received. We can compare carriers and warehouses.” |
| 4:35–4:55 — Bilqees | Return briefly to Airflow or the model, then finish on the dashboard. | “We refreshed the data mart twice, validated and exported each run, and refreshed Power BI. The model connects traceability, cold-chain exposure, and delivery performance.” |

## Commands to prepare the demo

**Windows PowerShell, project root:**

```powershell
cd "D:\IDA'26\Project Phase 1"
.\.venv\Scripts\python.exe .\milestones\Milestone.4.EET\code\traceability_api.py --host 172.17.128.1 --port 8877
```

Keep this terminal open while Airflow runs. Start Airflow using the same WSL/Docker command used for the earlier milestones, then open `http://localhost:8080`. The Airflow DAG is `traceability_streaming_refresh`. Trigger it twice; after the second successful run, pause the one-minute schedule.

**After each successful run, PowerShell count check:**

```powershell
cd "D:\IDA'26\Project Phase 1"
.\.venv\Scripts\python.exe -c "import duckdb; c=duckdb.connect(r'milestones\Milestone.4.EET\data\runtime\traceability_mart.duckdb', read_only=True); print('Telemetry rows:', c.execute('SELECT count(*) FROM FactTelemetryReading').fetchone()[0]); print('Micro-batches:', c.execute('SELECT count(DISTINCT MicroBatchID) FROM FactTelemetryReading').fetchone()[0]); print('Latest event:', c.execute('SELECT max(EventTimestampUTC) FROM FactTelemetryReading').fetchone()[0]); print('Temperature breaches:', c.execute('SELECT count(*) FROM FactTelemetryReading WHERE TemperatureExcursionFlag').fetchone()[0]); c.close()"
```

Then in Power BI Desktop, select **Home → Refresh**. If the report was built from exported CSVs, confirm Power BI points to the current `data/exports/` folder before recording.
