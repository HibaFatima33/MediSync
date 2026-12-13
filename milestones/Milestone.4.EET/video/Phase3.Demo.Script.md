# Phase 3 demo script — Hiba and Bilqees

**Target:** under one minute. Show two successful Airflow runs and refresh Power BI after each. Explain that the available telemetry batches are simulated unless the official IoT CSV is present.

| Speaker / step | Show | Say |
|---|---|---|
| Hiba 1. Introduce the work | Project folder and Phase 3 title | “Assalamoalaikum. This is our third phase: traceability and cold-chain performance. We use sensor readings to find possible temperature or humidity problems and delivery data to review OTIF and freight cost.” |
| Hiba 2. Explain the source and limits | Source folder; point to master, delivery, warehouse and IoT CSV if available | “The medicine master gives safe temperature and humidity limits. Delivery records give carrier, dates, quantities and freight. The IoT file gives sensor readings. In this copy the official IoT file is not included, so these labeled demo readings are simulated.” |
| Hiba 3. Explain the mart | Show DuckDB tables / data-model workbook | “Each reading stays at sensor-event level. A second table summarizes readings by hour. Delivery performance stays at delivery-line level. Keeping these separate avoids counting sensor readings as deliveries.” |
| Hiba 4. First refresh | Trigger Airflow; show all four green tasks and the new batch ID/row count | “Airflow runs four steps: it ingests a small sensor batch, builds the mart, checks excursion and delivery metrics, and exports the Power BI tables. This is refresh one.” |
| Hiba 5. Refresh BI | Power BI Home → Refresh; show updated event time or rows | “I refreshed Power BI after the successful pipeline run. The latest time and reading count now include this batch.” |
| Bilqees 1. Explain excursion page | Temperature/humidity KPI, time trend, warehouse or device chart, detail table | “The excursion page compares each reading with that medicine’s allowed storage limits. The trend shows when readings went outside the limits, and the detail table tells us which medicine, device, zone and shipment to investigate.” |
| Bilqees 2. Explain hourly page | Hourly exposure trend and matrix | “This page groups readings by hour, warehouse zone and medicine. It helps find periods and locations with repeated excursions. It summarizes recorded sensor points; it does not estimate exposure between readings.” |
| Bilqees 3. Explain delivery page | OTIF and freight cards/charts | “This page compares delivery lines with promised dates and shipped quantities. OTIF means on time and in full. Freight charts compare carrier cost and cost per pack.” |
| Bilqees 4. Second refresh and close | Trigger Airflow again; show four green tasks; refresh Power BI and show later event/count | “This is our second refresh. Earlier rows were kept and another micro-batch was added. After the successful run, I refreshed Power BI again. The dashboard now shows the later event time and more readings. Thank you.” |

Only say a refresh succeeded when all four Airflow tasks are green. Keep the simulation slicer or label visible during the demo.
