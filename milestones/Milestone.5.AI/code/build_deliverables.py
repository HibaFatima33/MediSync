"""Build Phase 4 Bonus Excel workbooks, constellation diagram, and short report."""
from __future__ import annotations

from pathlib import Path
import json
import math

import duckdb
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference, DoughnutChart
from openpyxl.chart.label import DataLabelList
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table as PDFTable,
                                TableStyle, Image as PDFImage, PageBreak, KeepTogether)

PKG = Path(__file__).resolve().parents[1]
DB = PKG / "data/runtime/enterprise_mart.duckdb"
OUT = PKG
PLUM = "873C96"
DARK = "5D145E"
LIGHT = "F5EAF5"
PALE = "FCF8FC"
INK = "322333"
GRAY = "6E6570"
WHITE = "FFFFFF"


def fetch(con, sql):
    return con.execute(sql).fetchall()


def get_data():
    con = duckdb.connect(str(DB), read_only=True)
    data = {}
    data["kpi"] = dict(fetch(con, """
      SELECT 'Net sales USD', SUM(NetSalesAmountUSD) FROM FactPharmacySales UNION ALL
      SELECT 'Gross margin USD', SUM(GrossMarginUSD) FROM FactPharmacySales UNION ALL
      SELECT 'Unfulfilled demand packs', SUM(UnfulfilledDemandPacks) FROM FactHospitalDemand UNION ALL
      SELECT 'Available packs', SUM(BaselineAvailablePacks) FROM FactEnterpriseStockPosition UNION ALL
      SELECT 'Suggested replenishment packs', SUM(SuggestedReplenishmentPacks) FROM FactEnterpriseStockPosition UNION ALL
      SELECT 'Reorder pairs', COUNT(*) FROM FactEnterpriseStockPosition WHERE InventoryRiskBand IN ('Reorder now','Stockout') UNION ALL
      SELECT 'Expiry risk USD', SUM(FinancialAtRiskValueUSD) FROM FactBatchExpirySnapshot UNION ALL
      SELECT 'Temperature breaches', COUNT(*) FROM FactTelemetryReading WHERE TemperatureExcursionFlag UNION ALL
      SELECT 'Humidity breaches', COUNT(*) FROM FactTelemetryReading WHERE HumidityExcursionFlag UNION ALL
      SELECT 'Delivery lines', COUNT(*) FROM FactDeliveryPerformance UNION ALL
      SELECT 'OTIF lines', COUNT(*) FROM FactDeliveryPerformance WHERE CalculatedOTIFFlag UNION ALL
      SELECT 'Freight USD', SUM(FreightCostUSD) FROM FactDeliveryPerformance UNION ALL
      SELECT 'Shipped packs', SUM(ShippedQuantityPacks) FROM FactDeliveryPerformance UNION ALL
      SELECT 'Simulated events', COUNT(*) FROM FactEnterpriseSimulationEvent
    """))
    data["counts"] = dict(fetch(con, """
      SELECT 'Pharmacy sales', COUNT(*) FROM FactPharmacySales UNION ALL
      SELECT 'Hospital demand', COUNT(*) FROM FactHospitalDemand UNION ALL
      SELECT 'Inventory snapshots', COUNT(*) FROM FactInventorySnapshot UNION ALL
      SELECT 'Expiry lots', COUNT(*) FROM FactBatchExpirySnapshot UNION ALL
      SELECT 'IER delivery lines', COUNT(*) FROM FactDeliveryLine UNION ALL
      SELECT 'Manufacturing orders', COUNT(*) FROM FactManufacturingOrder UNION ALL
      SELECT 'Telemetry readings', COUNT(*) FROM FactTelemetryReading UNION ALL
      SELECT 'Hourly exposure rows', COUNT(*) FROM FactHourlyThermalExposure UNION ALL
      SELECT 'EET delivery lines', COUNT(*) FROM FactDeliveryPerformance UNION ALL
      SELECT 'Simulation events', COUNT(*) FROM FactEnterpriseSimulationEvent
    """))
    data["warehouses"] = fetch(con, """
      SELECT w.WarehouseName, CAST(SUM(s.BaselineAvailablePacks) AS BIGINT),
       CAST(SUM(s.SuggestedReplenishmentPacks) AS BIGINT), COUNT(*) FILTER(WHERE s.InventoryRiskBand='Stockout'),
       COUNT(*) FILTER(WHERE s.InventoryRiskBand='Reorder now')
      FROM FactEnterpriseStockPosition s JOIN DimEnterpriseWarehouse w USING(WarehouseID)
      GROUP BY 1 ORDER BY 1
    """)
    data["expiry"] = fetch(con, """
      SELECT ExpiryBucket, COUNT(*), CAST(SUM(FinancialAtRiskValueUSD) AS BIGINT)
      FROM FactBatchExpirySnapshot GROUP BY 1 ORDER BY 1
    """)
    data["monthly"] = fetch(con, """
      WITH sales AS (SELECT strftime(SalesDate,'%Y-%m') ym, SUM(NetSalesAmountUSD) sales_usd
        FROM FactPharmacySales GROUP BY 1), demand AS
       (SELECT strftime(DemandDate,'%Y-%m') ym, SUM(UnfulfilledDemandPacks) unmet
        FROM FactHospitalDemand GROUP BY 1)
      SELECT coalesce(s.ym,d.ym), coalesce(s.sales_usd,0), coalesce(d.unmet,0)
      FROM sales s FULL JOIN demand d USING(ym) ORDER BY 1
    """)
    data["carriers"] = fetch(con, """
      SELECT v.CarrierName, COUNT(*), SUM(CASE WHEN f.CalculatedOTIFFlag THEN 1 ELSE 0 END),
       CAST(SUM(f.FreightCostUSD) AS BIGINT), CAST(SUM(f.ShippedQuantityPacks) AS BIGINT),
       CAST(SUM(f.ReceivedQuantityPacks) AS BIGINT)
      FROM FactDeliveryPerformance f JOIN DimEnterpriseVehicle v USING(VehicleID)
      GROUP BY 1 ORDER BY 1
    """)
    data["health"] = fetch(con, """
      SELECT PhaseName, TableName, RunStatus, RowCount, CountQuerySeconds, FinishedAtUTC
      FROM FactPipelineRun ORDER BY FinishedAtUTC DESC, PhaseName, TableName LIMIT 80
    """)
    data["refresh"] = fetch(con, """
      SELECT RunID, StartedAtUTC, FinishedAtUTC, DurationSeconds, RunStatus, SLAStatus,
       SimulationEvents FROM FactEnterpriseRun ORDER BY FinishedAtUTC DESC LIMIT 10
    """)
    data["validation"] = json.loads((PKG / "data/runtime/enterprise_validation.json").read_text(encoding="utf-8"))
    data["run_summary"] = json.loads((PKG / "data/runtime/enterprise_run_summary.json").read_text(encoding="utf-8"))
    con.close()
    return data


def setup_sheet(ws, title, subtitle=""):
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A5"
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_LETTER
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.page_margins.left = ws.page_margins.right = 0.25
    ws.page_margins.top = ws.page_margins.bottom = 0.35
    ws.merge_cells("A1:H1")
    c = ws["A1"]
    c.value = title
    c.font = Font(name="Aptos Display", size=18, bold=True, color=DARK)
    c.alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 32
    ws.merge_cells("A2:H2")
    ws["A2"] = subtitle
    ws["A2"].font = Font(name="Aptos", size=10, italic=True, color=GRAY)
    ws.row_dimensions[2].height = 22
    ws.row_dimensions[3].height = 8
    ws.column_dimensions["A"].width = 29
    for col in "BCDEFGH": ws.column_dimensions[col].width = 23


def add_table(ws, start_row, headers, rows, name):
    for j, h in enumerate(headers, 1):
        cell = ws.cell(start_row, j, h)
        cell.fill = PatternFill("solid", fgColor=PLUM)
        cell.font = Font(name="Aptos", size=10, bold=True, color=WHITE)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for i, row in enumerate(rows, start_row + 1):
        for j, val in enumerate(row, 1):
            cell = ws.cell(i, j, val)
            cell.font = Font(name="Aptos", size=10, color=INK)
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            if (i-start_row) % 2 == 0: cell.fill = PatternFill("solid", fgColor=PALE)
    if rows:
        ref = f"A{start_row}:{get_column_letter(len(headers))}{start_row+len(rows)}"
        tbl = Table(displayName=name, ref=ref)
        tbl.tableStyleInfo = TableStyleInfo(name="TableStyleMedium4", showRowStripes=True, showColumnStripes=False)
        ws.add_table(tbl)
    ws.row_dimensions[start_row].height = 30
    return start_row + len(rows)


def build_dwh(data):
    wb = Workbook()
    wb.remove(wb.active)
    # Keep the same seven planning tabs and sequence as Milestone 1.
    names = ["ReadMe", "Business.Req.XRay", "OLTP.XRay", "Transform.OLTP", "Dim.Tables", "Fact.Table", "Star.Schema"]
    for name in names: wb.create_sheet(name)
    ws = wb["ReadMe"]
    setup_sheet(ws, "Phase 4 Bonus - Enterprise Data Mart", "Simple workbook guide | MediSync | Hiba Fatima and Bilqees Nazar")
    rows = [
      ("What is this?", "One combined view that connects the three project data marts."),
      ("Business problem", "Medicine can be sold, requested by hospitals, stored in warehouses, shipped, or exposed to unsafe temperature. Teams need one view to see these together."),
      ("What is shared?", "Medicine, warehouse, date, and transport details give facts a common way to connect."),
      ("What stays separate?", "Each fact keeps its original row meaning. We do not join all raw facts together because that would multiply totals."),
      ("Pipeline order", "Refresh sources if needed -> build combined DuckDB tables -> check data -> export Power BI CSVs -> refresh Power BI."),
      ("Use the tabs", "Read Business.Req.XRay, then OLTP.XRay, Transform.OLTP, Dim.Tables, Fact.Table and Star.Schema."),
      ("Simulation note", "The five-stream demo creates clearly marked sample events. It demonstrates changing data; it does not claim to be live pharmacy activity."),
      ("Latest build", f"{data['run_summary'].get('run_id','')} | {data['run_summary'].get('build_seconds','')} seconds | checks: {data['validation'].get('status','unknown')}"),
    ]
    add_table(ws, 5, ["Item", "In easy words"], rows, "ReadMeGuide")
    ws.column_dimensions["A"].width = 26; ws.column_dimensions["B"].width = 100

    ws = wb["Business.Req.XRay"]
    setup_sheet(ws, "X-Ray of Business Requirements", "What problem are we solving across the three phases?")
    req = [
      ("Business area", "Medicine sales, hospital demand, warehouse inventory, expiry, deliveries and cold-chain tracking."),
      ("Main question", "Can we see supply, demand, stock, expiry and delivery risk together for the same medicine and place?"),
      ("Decision users", "Pharmacy and hospital planners, warehouse teams, supply coordinators and project supervisors."),
      ("What to watch", "Unfulfilled hospital demand, low stock, near-expiry value, temperature/humidity breaches, delivery OTIF and pipeline failures."),
      ("Important rule", "Each dashboard calculation must use its own fact table first. Shared dimensions filter the facts; raw facts are not joined row by row."),
      ("How this helps", "The team can see where demand is high while stock is low, where expiry risk is rising, and whether shipments or cold-chain conditions need attention."),
    ]
    add_table(ws, 5, ["Question", "Answer"], req, "BusinessReq")
    ws.column_dimensions["A"].width=29; ws.column_dimensions["B"].width=100

    ws = wb["OLTP.XRay"]
    setup_sheet(ws, "X-Ray of the Three Existing Marts", "The enterprise mart reads the existing DuckDB marts and keeps each source fact at its own grain.")
    sources = [
      ("Phase 1 - SDI", "sales_demand.duckdb", "Pharmacy sales and hospital demand", "504,000 sales rows; 30,240 demand rows"),
      ("Phase 2 - IER", "ier_mart.duckdb", "Inventory snapshots, expiry lots, manufacturing and delivery", "98,031 inventory rows; 112,720 expiry rows"),
      ("Phase 3 - EET", "traceability_mart.duckdb", "Sensor readings, hourly exposure and delivery performance", "3,900 readings; 3,553 hourly exposure rows"),
      ("Phase 4 - Bonus", "enterprise_mart.duckdb", "Shared dimensions, separate phase facts, current stock view, simulation and run records", "10 dimensions; 13 facts"),
    ]
    add_table(ws,5,["Source", "Local database", "Data brought in", "Current example count"],sources,"MartSources")
    ws.column_dimensions["A"].width=24; ws.column_dimensions["B"].width=37; ws.column_dimensions["C"].width=65; ws.column_dimensions["D"].width=42

    ws = wb["Transform.OLTP"]
    setup_sheet(ws, "How Data Is Prepared", "A short version of the real pipeline steps.")
    trans = [
      (1,"Read source marts","Open the three existing DuckDB databases read-only."),
      (2,"Make shared medicine list","Use MedicineID to line up the same medicine across phases; choose the best populated attributes."),
      (3,"Make shared warehouse and date lists","Use natural IDs and calendar dates so different facts can use the same slicers."),
      (4,"Keep each fact separate","Copy sales, demand, stock, expiry, manufacturing, delivery, telemetry and hourly facts without changing their row meaning."),
      (5,"Create combined stock position","Start from latest stock per warehouse and medicine, then show simulated event quantity change separately."),
      (6,"Create five-stream demo events","Run five threads for manufacturing, receipt, stock snapshot, sale and IoT event. Mark every row SimulationFlag=Y."),
      (7,"Check and export","Check duplicate/shared keys, simulated labels and output rows. Export separate CSVs for Power BI."),
    ]
    add_table(ws,5,["Step", "Action", "What it means"],trans,"TransformationSteps")
    ws.column_dimensions["A"].width=12; ws.column_dimensions["B"].width=35; ws.column_dimensions["C"].width=90

    ws = wb["Dim.Tables"]
    setup_sheet(ws, "Shared Dimension Tables", "Dimensions describe the people, products, places and dates used to filter facts.")
    dims = [
      ("DimEnterpriseMedicine","One medicine","MedicineID","Shared across sales, demand, stock, expiry, delivery and telemetry."),
      ("DimEnterpriseWarehouse","One warehouse","WarehouseID","Shared warehouse/location filter for stock, delivery and telemetry."),
      ("DimEnterpriseDate","One calendar day","DateKey","Date slicer; use the matching date role for each fact."),
      ("DimEnterpriseVehicle","One vehicle/carrier","VehicleID","Filters deliveries and in-transit readings."),
      ("DimEnterpriseDevice","One IoT device","DeviceID","Filters sensor readings."),
      ("DimEnterprisePharmacy","One pharmacy","PharmacyID","Filters pharmacy sales."),
      ("DimEnterpriseHospital","One hospital","HospitalID","Filters hospital demand."),
      ("DimEnterpriseLocation","One location","LocationKey","Shared city/state/location information."),
      ("DimEnterpriseSalesProfile","One sales status/channel profile","SalesProfileKey","Filters sales channel and status."),
      ("DimEnterpriseDemandStatus","One demand status","DemandStatusKey","Filters request/formulary status."),
    ]
    add_table(ws,5,["Dimension", "One row means", "Key", "Why it is used"],dims,"EnterpriseDimensions")
    ws.column_dimensions["A"].width=36; ws.column_dimensions["B"].width=36; ws.column_dimensions["C"].width=25; ws.column_dimensions["D"].width=72

    ws = wb["Fact.Table"]
    setup_sheet(ws, "Enterprise Fact Tables", "Facts store measurable activity. The grain tells you what one row means.")
    facts = [
      ("FactPharmacySales","One pharmacy sales transaction","SDI","sales, packs, revenue, margin"),
      ("FactHospitalDemand","One hospital medicine demand record","SDI","forecast, requested, received, unfulfilled packs"),
      ("FactInventorySnapshot","One date + warehouse + medicine stock snapshot","IER","available, received, shipped, reorder"),
      ("FactBatchExpirySnapshot","One medicine warehouse lot on one snapshot date","IER","expiry days, at-risk packs, at-risk USD, FEFO"),
      ("FactManufacturingOrder","One manufacturing order","IER","planned/released/rejected quantity, yield"),
      ("FactDeliveryLine","One manufacturer delivery line","IER","shipped/received/damaged quantity, freight"),
      ("FactTelemetryReading","One sensor reading","EET","temperature, humidity, excursion flags"),
      ("FactHourlyThermalExposure","One hour + location/medicine exposure summary","EET","reading counts, min/avg/max temperature, excursions"),
      ("FactDeliveryPerformance","One delivery line scored for OTIF","EET","dates, shipped/received packs, freight, OTIF"),
      ("FactEnterpriseStockPosition","One latest warehouse + medicine position","Enterprise","baseline stock, demo change, reorder and risk band"),
      ("FactEnterpriseSimulationEvent","One simulated operational event","Enterprise","event kind, quantity/value delta, sensor values"),
      ("FactPipelineRun","One source table readiness/count check","Enterprise","phase, table, count, duration, status"),
      ("FactEnterpriseRun","One integrated enterprise build","Enterprise","start/end, duration, SLA result, demo event count"),
    ]
    add_table(ws,5,["Fact", "One row means (grain)", "Comes from", "What it measures"],facts,"EnterpriseFacts")
    ws.column_dimensions["A"].width=36; ws.column_dimensions["B"].width=48; ws.column_dimensions["C"].width=22; ws.column_dimensions["D"].width=70

    ws = wb["Star.Schema"]
    setup_sheet(ws,"Enterprise Fact Constellation","Shared dimensions connect separate fact tables. This is a constellation because there are several facts, not one star.")
    diagram = PKG / "docs/Enterprise.Fact.Constellation.png"
    if diagram.exists():
        from openpyxl.drawing.image import Image as XLImage
        im = XLImage(str(diagram)); im.width=1080; im.height=650
        ws.add_image(im,"A5")
        add_table(ws,39,["Model rule","Plain meaning"],[
          ("Shared key","MedicineID, WarehouseID and DateKey help compare facts at the right level."),
          ("No raw fact-to-fact joins","Aggregate each fact first. Otherwise sales, stock or sensor totals can be multiplied."),
          ("Simulation","Demo rows are labeled Y and can be filtered out of the operational history."),
        ],"ModelRules")
    wb.calculation.fullCalcOnLoad = True
    wb.calculation.forceFullCalc = True
    wb.calculation.calcMode = "auto"
    wb.save(OUT/"Milestone.4.Bonus.Enterprise.DWH.Excel.xlsx")


def build_bi(data):
    wb=Workbook(); start=wb.active; start.title="Start Here"
    setup_sheet(start,"Phase 4 Bonus - BI Workbook","Easy guide and current summary | Use Power BI for full interactive filtering.")
    intro=[
      ("What is this?","A simple Excel companion to the Phase 4 enterprise data mart."),
      ("Main dashboard story","See if medicine supply can meet sales and hospital demand while controlling stock, expiry, delivery and cold-chain risks."),
      ("Where are live filters?","Power BI is the interactive dashboard. Import the CSV files in data/exports and follow docs/PowerBI.Build.Guide.md."),
      ("How to update these sheets","After a successful master DAG run, run: python code/build_deliverables.py. This workbook is rebuilt from DuckDB facts."),
      ("How to refresh Power BI","Home -> Refresh after the DAG exports new CSV files."),
      ("Simulation","Five-stream events are demo data. Each event has SimulationFlag=Y. They are not real purchases or physical stock movements."),
      ("Current check",""+str(data['validation'].get('status','unknown')).upper()+"; "+str(data['kpi']['Simulated events'])+" demo events currently stored."),
    ]
    add_table(start,5,["Topic","In easy words"],intro,"StartHere")
    start.column_dimensions["A"].width=30; start.column_dimensions["B"].width=100

    src=wb.create_sheet("Data")
    setup_sheet(src,"Refreshable Summary Data","Generated from the enterprise DuckDB mart by the deliverables script.")
    # Formula source blocks: cached source values are kept small; visible sheets calculate from these rows.
    src["A5"]="Metric";src["B5"]="Current value"
    kpis=list(data["kpi"].items())
    for i,(k,v) in enumerate(kpis,6):src.cell(i,1,k);src.cell(i,2,float(v or 0))
    src["D5"]="Warehouse";src["E5"]="Available packs";src["F5"]="Replenish packs";src["G5"]="Stockout pairs";src["H5"]="Reorder pairs"
    for i,row in enumerate(data["warehouses"],6):
      for j,v in enumerate(row,4):src.cell(i,j,v)
    src["J5"]="Expiry window";src["K5"]="Lots";src["L5"]="Risk USD"
    for i,row in enumerate(data["expiry"],6):
      for j,v in enumerate(row,10):src.cell(i,j,v)
    src["N5"]="Month";src["O5"]="Sales USD";src["P5"]="Unfulfilled demand packs"
    for i,row in enumerate(data["monthly"],6):
      for j,v in enumerate(row,14):src.cell(i,j,v)
    src["R5"]="Carrier";src["S5"]="Lines";src["T5"]="OTIF lines";src["U5"]="Freight USD";src["V5"]="Shipped packs";src["W5"]="Received packs"
    for i,row in enumerate(data["carriers"],6):
      for j,v in enumerate(row,18):src.cell(i,j,v)
    for cell in src[5]:
      if cell.value: cell.fill=PatternFill("solid",fgColor=PLUM);cell.font=Font(bold=True,color=WHITE);cell.alignment=Alignment(wrap_text=True)
    src.sheet_state="hidden"

    ws=wb.create_sheet("360 Overview");setup_sheet(ws,"MediSync Enterprise 360 Overview","Sales + hospital demand + warehouse stock + expiry + cold chain")
    metrics=[("Net Sales USD","=Data!B6"),("Unfulfilled Demand Packs","=Data!B8"),("Available Packs","=Data!B9"),("Reorder Pairs","=Data!B11"),("Expiry Risk USD","=Data!B12"),("Temperature Breaches","=Data!B13")]
    for idx,(label,form) in enumerate(metrics):
      col=1+(idx%3)*2; row=5+(idx//3)*4
      ws.cell(row,col,label).font=Font(name="Aptos",size=10,bold=True,color=WHITE);ws.cell(row,col).fill=PatternFill("solid",fgColor=PLUM)
      ws.cell(row+1,col,form).font=Font(name="Aptos Display",size=16,bold=True,color=DARK);ws.cell(row+1,col).number_format='#,##0.0;[Red](#,##0.0);-'
      ws.merge_cells(start_row=row,start_column=col,end_row=row,end_column=col+1)
      ws.merge_cells(start_row=row+1,start_column=col,end_row=row+1,end_column=col+1)
    add_table(ws,15,["Warehouse","Available packs","Suggested packs","Stockout pairs","Reorder pairs"],
      [[f"=Data!{get_column_letter(j)}{i}" for j in range(4,9)] for i in range(6,6+len(data["warehouses"]))],"OverviewWarehouse")
    chart=BarChart();chart.type="bar";chart.style=10;chart.title="Available and Suggested Packs by Warehouse";chart.y_axis.title="Warehouse";chart.x_axis.title="Packs";chart.height=7;chart.width=15
    chart.add_data(Reference(ws,min_col=2,max_col=3,min_row=15,max_row=15+len(data["warehouses"])),titles_from_data=True);chart.set_categories(Reference(ws,min_col=1,min_row=16,max_row=15+len(data["warehouses"])));ws.add_chart(chart,"G5")

    ws=wb.create_sheet("Expiry and Cold Chain");setup_sheet(ws,"Expiry and Cold-Chain Risk","See batch risk value and sensor breach counts.")
    add_table(ws,5,["Expiry bucket","Lots","At-risk USD"],[[f"=Data!{get_column_letter(j)}{i}" for j in range(10,13)] for i in range(6,6+len(data["expiry"]))],"ExpiryWindow")
    dc=DoughnutChart();dc.title="Expiry Risk by Window";dc.height=8;dc.width=13;dc.add_data(Reference(ws,min_col=3,min_row=5,max_row=5+len(data["expiry"])),titles_from_data=True);dc.set_categories(Reference(ws,min_col=1,min_row=6,max_row=5+len(data["expiry"])));dc.dataLabels=DataLabelList();dc.dataLabels.showPercent=True;ws.add_chart(dc,"E5")
    add_table(ws,19,["Measure","Current value"],[("Temperature breaches","=Data!B13"),("Humidity breaches","=Data!B14"),("Expiry risk USD","=Data!B12")],"ColdChainKPIs")

    ws=wb.create_sheet("Supply and Demand");setup_sheet(ws,"Supply and Demand Trends","Monthly summaries keep sales dollars and demand packs in separate columns.")
    add_table(ws,5,["Month","Sales USD","Unfulfilled demand packs"],[[f"=Data!{get_column_letter(j)}{i}" for j in range(14,17)] for i in range(6,6+len(data["monthly"]))],"MonthlySupplyDemand")
    lc=LineChart();lc.title="Monthly Sales (USD)";lc.y_axis.title="USD";lc.x_axis.title="Month";lc.height=8;lc.width=15;lc.add_data(Reference(ws,min_col=2,min_row=5,max_row=5+len(data["monthly"])),titles_from_data=True);lc.set_categories(Reference(ws,min_col=1,min_row=6,max_row=5+len(data["monthly"])));ws.add_chart(lc,"E5")
    add_table(ws,25,["Carrier","Delivery lines","OTIF lines","Freight USD","Shipped packs","Received packs"],[[f"=Data!{get_column_letter(j)}{i}" for j in range(18,24)] for i in range(6,6+len(data["carriers"]))],"CarrierSummary")

    ws=wb.create_sheet("Pipeline Health");setup_sheet(ws,"Pipeline Health and Refresh Log","Airflow is the authority for task success, retries and failures. These rows record the integrated count checks.")
    add_table(ws,5,["Run ID","Started UTC","Finished UTC","Seconds","Result","SLA","Simulated events"],data["refresh"],"EnterpriseRefreshLog")
    add_table(ws,22,["Phase","Table","Result","Rows","Count seconds","Finished UTC"],data["health"],"PipelineCounts")
    for sheet in wb.worksheets:
      sheet.sheet_view.showGridLines=False
      for row in sheet.iter_rows():
        for cell in row:
          if cell.value is not None and cell.font.name is None: cell.font=Font(name="Aptos",size=10,color=INK)
    wb.calculation.fullCalcOnLoad = True
    wb.calculation.forceFullCalc = True
    wb.calculation.calcMode = "auto"
    wb.save(OUT/"Milestone.4.Bonus.Enterprise.BI.Excel.xlsx")


def create_diagram():
    # High-resolution explanatory constellation map: dimensions and facts are grouped separately.
    w,h=3000,1900
    im=Image.new("RGB",(w,h),"white");d=ImageDraw.Draw(im)
    candidates=[r"C:\Windows\Fonts\segoeui.ttf",r"C:\Windows\Fonts\arial.ttf"]
    bolds=[r"C:\Windows\Fonts\segoeuib.ttf",r"C:\Windows\Fonts\arialbd.ttf"]
    fontpath=next((p for p in candidates if Path(p).exists()),None);boldpath=next((p for p in bolds if Path(p).exists()),fontpath)
    def font(sz,bold=False):
      try:return ImageFont.truetype(boldpath if bold else fontpath,sz)
      except:return ImageFont.load_default()
    d.rounded_rectangle((30,30,w-30,h-30),radius=28,fill="#FCF8FC",outline="#873C96",width=8)
    d.text((100,70),"MEDISYNC | ENTERPRISE FACT CONSTELLATION",font=font(64,True),fill="#5D145E")
    d.text((100,155),"Three phase marts • shared dimensions • facts kept at their original grain",font=font(36),fill="#6E6570")
    d.rounded_rectangle((85,255,925,1670),radius=24,fill="#F5EAF5",outline="#873C96",width=4)
    d.text((125,285),"SHARED DIMENSIONS",font=font(42,True),fill="#5D145E")
    dims=["DimEnterpriseMedicine | MedicineID","DimEnterpriseWarehouse | WarehouseID","DimEnterpriseDate | DateKey","DimEnterpriseVehicle | VehicleID","DimEnterpriseDevice | DeviceID","DimEnterprisePharmacy | PharmacyID","DimEnterpriseHospital | HospitalID","DimEnterpriseLocation | LocationKey","DimEnterpriseSalesProfile | SalesProfileKey","DimEnterpriseDemandStatus | DemandStatusKey"]
    for i,label in enumerate(dims):
      y=360+i*122
      d.rounded_rectangle((125,y,885,y+88),radius=16,fill="white",outline="#B987BF",width=3)
      d.text((153,y+20),label,font=font(27,True),fill="#322333")
    d.rounded_rectangle((1050,255,2915,1675),radius=24,fill="white",outline="#873C96",width=4)
    d.text((1100,285),"FACT TABLES | EACH ROW KEEPS ITS OWN MEANING",font=font(42,True),fill="#5D145E")
    facts=[
      ("FactPharmacySales","One pharmacy sale","SDI"),("FactHospitalDemand","One hospital demand record","SDI"),
      ("FactInventorySnapshot","One date + warehouse + medicine","IER"),("FactBatchExpirySnapshot","One lot on one snapshot date","IER"),
      ("FactManufacturingOrder","One manufacturing order","IER"),("FactDeliveryLine","One manufacturer delivery line","IER"),
      ("FactTelemetryReading","One sensor reading","EET"),("FactHourlyThermalExposure","One hourly exposure summary","EET"),
      ("FactDeliveryPerformance","One scored delivery line","EET"),("FactEnterpriseStockPosition","One current warehouse + medicine position","Enterprise"),
      ("FactEnterpriseSimulationEvent","One simulated operation event","Enterprise"),("FactPipelineRun","One source table count check","Enterprise"),
      ("FactEnterpriseRun","One integrated build run","Enterprise")]
    for i,(name,grain,phase) in enumerate(facts):
      col=i%2;row=i//2;x=1100+col*870;y=360+row*184
      fill={"SDI":"#F4E6F3","IER":"#F9EDF7","EET":"#EFE8F8","Enterprise":"#F2DCF2"}[phase]
      d.rounded_rectangle((x,y,x+810,y+140),radius=16,fill=fill,outline="#B987BF",width=3)
      d.text((x+22,y+18),name,font=font(28,True),fill="#5D145E")
      d.text((x+22,y+67),grain,font=font(26),fill="#322333")
      d.text((x+22,y+108),phase,font=font(22,True),fill="#873C96")
    d.rounded_rectangle((100,1710,2900,1830),radius=18,fill="#5D145E")
    d.text((145,1745),"Join rule: dimensions filter facts. Aggregate facts before comparing them. Never join raw fact tables directly.",font=font(31,True),fill="white")
    im.save(PKG/"docs/Enterprise.Fact.Constellation.png",dpi=(220,220))


def make_report(data):
    path=PKG/"Milestone.4.Bonus.Report.pdf"
    plum=colors.HexColor("#873C96");dark=colors.HexColor("#5D145E");pale=colors.HexColor("#F5EAF5");ink=colors.HexColor("#322333");gray=colors.HexColor("#6E6570")
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name="CoverTitle",parent=styles["Title"],fontName="Helvetica-Bold",fontSize=23,leading=28,textColor=dark,alignment=TA_LEFT,spaceAfter=14))
    styles.add(ParagraphStyle(name="Section",parent=styles["Heading2"],fontName="Helvetica-Bold",fontSize=14,leading=18,textColor=dark,spaceBefore=7,spaceAfter=5))
    styles.add(ParagraphStyle(name="BodyEasy",parent=styles["BodyText"],fontName="Helvetica",fontSize=9.2,leading=13,textColor=ink,spaceAfter=5))
    styles.add(ParagraphStyle(name="Small",parent=styles["BodyText"],fontName="Helvetica",fontSize=8,leading=10,textColor=gray,spaceAfter=3))
    story=[]
    def p(txt,style="BodyEasy"):story.append(Paragraph(txt,styles[style]))
    def table(rows,widths=None,header=True):
      white_header=ParagraphStyle("TableHeader",parent=styles["Small"],textColor=colors.white,fontName="Helvetica-Bold")
      cooked=[]
      for ix,row in enumerate(rows):
        use=white_header if header and ix==0 else styles["Small"]
        cooked.append([Paragraph(str(v),use) for v in row])
      t=PDFTable(cooked,colWidths=widths,repeatRows=1 if header else 0,hAlign="LEFT")
      cmds=[("VALIGN",(0,0),(-1,-1),"TOP"),("GRID",(0,0),(-1,-1),0.35,colors.HexColor("#E1D3E2")),("LEFTPADDING",(0,0),(-1,-1),6),("RIGHTPADDING",(0,0),(-1,-1),6),("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5)]
      if header:cmds += [("BACKGROUND",(0,0),(-1,0),plum),("TEXTCOLOR",(0,0),(-1,0),colors.white)]
      t.setStyle(TableStyle(cmds));story.extend([t,Spacer(1,7)])
    # Page 1: Purpose, analysis, assumptions.
    p("PHASE 4 BONUS", "Section")
    p("Enterprise Fact Constellation and 360-Degree Inventory Intelligence","CoverTitle")
    p("MediSync | Hiba Fatima and Bilqees Nazar | December 2026")
    p("The business problem", "Section")
    p("A medicine can appear in sales, hospital requests, warehouse stock, expiry lots, delivery records and sensor readings. If these are kept in separate reports, teams may miss a shortage, an expiry risk or a cold-chain problem. The bonus mart makes the phases visible together through shared medicine, place and date dimensions.")
    p("What the data-engineering dashboard adds", "Section")
    p("The business dashboard shows what is happening to medicines. The engineering view shows whether the data arrived and the refresh completed. It records row-count checks by phase and table, plus integrated run duration, status and SLA result. Airflow still shows task states, retries and failures.")
    p("Current local build", "Section")
    current=[("Sales transactions",f"{data['counts']['Pharmacy sales']:,}"),("Hospital demand rows",f"{data['counts']['Hospital demand']:,}"),("Inventory snapshots",f"{data['counts']['Inventory snapshots']:,}"),("Expiry lot rows",f"{data['counts']['Expiry lots']:,}"),("Sensor readings",f"{data['counts']['Telemetry readings']:,}"),("Current demo events",f"{data['counts']['Simulation events']:,}")]
    table([["Measure","Current rows"]]+[[a,b] for a,b in current],[3.0*inch,2.0*inch])
    p("Assumptions", "Section")
    p("Source facts are historical project datasets. The five-thread generator adds sample events marked SimulationFlag=Y; it does not change the original three databases or prove physical inventory movement. The enterprise stock position shows the latest stock baseline and simulated quantity changes separately. Compare sales dollars and demand packs on separate axes because they use different units.")
    story.append(PageBreak())
    # Page 2: model.
    p("1. Enterprise data model", "Section")
    p("The constellation has shared dimensions around multiple fact tables. Each fact keeps its own grain: one sale, one demand record, one stock snapshot, one expiry lot, one sensor reading, one delivery line, or one pipeline/run check. That separation stops totals from being accidentally multiplied.")
    story.append(PDFImage(str(PKG/"docs/Enterprise.Fact.Constellation.png"),width=7.25*inch,height=4.59*inch))
    table([["Shared dimensions","Facts they help filter"],
      ["Medicine and date","Sales, demand, inventory, expiry, manufacturing, delivery, telemetry and hourly exposure."],
      ["Warehouse and location","Stock, expiry, delivery, telemetry and hourly exposure."],
      ["Vehicle, device, pharmacy and hospital","Vehicle: delivery/sensor; device: sensor; pharmacy: sales; hospital: demand."],
      ["Sales and demand status","Sales channel/status and hospital request/formulary status."],
    ],[2.1*inch,4.9*inch])
    p("In Power BI, dimensions use one-to-many, single-direction links to facts. Avoid fact-to-fact joins; aggregate each fact first when comparing measures.","Small")
    story.append(PageBreak())
    # Page 3: business pages.
    p("2. Business dashboard story", "Section")
    table([["Dashboard page","What it answers","Useful visuals"],
      ["Enterprise Inventory Intelligence","Are sales and hospital need aligned with stock?","KPI cards, stock risk by warehouse, separate monthly sales and demand charts, expiry risk windows."],
      ["Stock and Demand","Which medicine/warehouse needs replenishment?","Available vs reorder packs, demand trend, top unfulfilled medicines, stock detail table."],
      ["Expiry and Cold Chain","What may expire or face unsafe storage?","Expiry risk donut and warehouse bars, hourly temperature trend, temperature/humidity breach counts."],
      ["Delivery and Supply","Are shipments arriving on time and in full?","OTIF by carrier, freight by warehouse, deliveries over time, shipped vs received packs."],
    ],[1.65*inch,2.55*inch,3.0*inch])
    p("How to read it", "Section")
    p("Use a medicine, warehouse or date slicer to focus the view. A low stock quantity together with high unfulfilled demand points to a supply concern. A high at-risk dollar amount points to expiry waste. Temperature or humidity breaches identify lots or locations that need investigation. A low OTIF rate points to delivery follow-up.")
    p("Keep units clear", "Section")
    p("Money is in USD, stock and demand are in packs, time is in UTC, and temperature is in degrees C. Do not put USD and packs on one numeric axis. The BI companion workbook contains refreshable summaries; the build guide gives the Power BI field placements.")
    story.append(PageBreak())
    # Page 4: DE dashboard + issues.
    p("3. Data engineering dashboard and refresh", "Section")
    table([["Monitor","Meaning"],
      ["Source rows by phase/table","Shows how many rows were read from each source fact."],
      ["Read/query duration","Helps find tables that take longer to count and review."],
      ["Enterprise refresh status and duration","Shows the integrated build result and elapsed seconds."],
      ["SLA","Compares the build duration with the configured 45-minute target."],
      ["Airflow grid","Shows task success, retries and failures; use it as the task-level authority."],
    ],[2.6*inch,4.5*inch])
    p("Implementation problems and solutions", "Section")
    table([["Problem","Solution"],
      ["Different marts use different key formats.","Map back to natural medicine IDs and calendar dates; create shared enterprise dimensions."],
      ["Joining raw facts can multiply counts.","Keep original fact tables separate and preserve each fact's documented grain."],
      ["Many historical rows make a full refresh expensive.","Build from local DuckDB marts and record counts/timings by source table; export only after validation."],
      ["A classroom demo needs changing data, but original files are historical.","Use five concurrent simulated event streams and clearly mark each generated row Y."],
      ["Sensor/delivery date roles can be confused.","Keep explicit event, dispatch, promised and actual dates; use only one active date link per role unless separate role dates are built."],
    ],[2.5*inch,4.6*inch])
    story.append(PageBreak())
    # Page 5: approach, validation, explicit refresh evidence.
    p("4. Problem-solving approach and result", "Section")
    p("We first checked the existing phase databases and table meanings. Then we chose shared dimensions and wrote down the one-row meaning of each fact. We built the integration as a separate DuckDB mart, added validations for duplicate keys and missing medicine/warehouse links, and only then exported Power BI CSVs. Finally, we created the refresh DAG, a clearly marked demo generator, and easy dashboard instructions.")
    p("Refresh evidence from the current local build", "Section")
    run=data["run_summary"]
    table([["Check","Result"],
      ["Latest enterprise build",str(run.get("run_id",""))],
      ["Build duration",f"{float(run.get('build_seconds',0)):.2f} seconds"],
      ["Validation",str(data["validation"].get("status","unknown")).upper()],
      ["Shared-key duplicates",str(data["validation"].get("duplicate_medicine_keys",0))+" medicine; "+str(data["validation"].get("duplicate_warehouse_keys",0))+" warehouse"],
      ["Simulated events in current local mart",f"{int(data['kpi']['Simulated events']):,} (all labeled Y)"],
      ["Two-run classroom demonstration","Run the Airflow DAG twice and show two new event batches and two successful enterprise-run records; refresh Power BI after each run."],
    ],[2.8*inch,4.3*inch])
    p("Important note", "Section")
    p("The numbers above describe the local build at report creation. The Airflow two-refresh demonstration should be recorded from the live run; simulated events must be described as a demonstration, not real-world activity. The current package contains the CSV exports, DWH workbook, BI companion workbook and Power BI build instructions.")
    def footer(canvas,doc):
      canvas.saveState();width,height=letter
      canvas.setStrokeColor(plum);canvas.setLineWidth(1);canvas.line(0.55*inch,0.48*inch,width-0.55*inch,0.48*inch)
      canvas.setFont("Helvetica",8);canvas.setFillColor(gray)
      canvas.drawString(0.58*inch,0.30*inch,"MediSync | Phase 4 Bonus | Enterprise Fact Constellation")
      canvas.drawRightString(width-0.58*inch,0.30*inch,f"Page {doc.page} of 5")
      canvas.restoreState()
    doc=SimpleDocTemplate(str(path),pagesize=letter,rightMargin=.55*inch,leftMargin=.55*inch,topMargin=.62*inch,bottomMargin=.62*inch,title="Milestone 4 Bonus Enterprise Fact Constellation",author="Hiba Fatima and Bilqees Nazar")
    doc.build(story,onFirstPage=footer,onLaterPages=footer)


def main():
    data=get_data()
    create_diagram()
    build_dwh(data)
    build_bi(data)
    make_report(data)
    print(json.dumps({"status":"built","counts":data["counts"],"validation":data["validation"],"outputs":[
      str(PKG/"Milestone.4.Bonus.Enterprise.DWH.Excel.xlsx"),str(PKG/"Milestone.4.Bonus.Enterprise.BI.Excel.xlsx"),str(PKG/"Milestone.4.Bonus.Report.pdf"),str(PKG/"docs/Enterprise.Fact.Constellation.png")
    ]},indent=2))

if __name__=="__main__":main()
