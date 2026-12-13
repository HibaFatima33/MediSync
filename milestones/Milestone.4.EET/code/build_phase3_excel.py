"""Create a plain-language Phase 3 data warehouse design workbook."""
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.utils import get_column_letter

PACKAGE = Path(__file__).resolve().parents[1]
OUT = PACKAGE / "Milestone.4.EET.DWH.Excel.xlsx"
PLUM = "873C96"
LIGHT = "F3E8F5"
WHITE = "FFFFFF"
INK = "342338"

wb = Workbook()
start = wb.active
start.title = "Start Here"
intro = [
    ["PHASE 3 — TRACEABILITY & COLD-CHAIN", ""],
    ["What this workbook is", "A simple design guide to the Phase 3 data mart. The interactive dashboard is built separately in Power BI."],
    ["Business question", "Which medicine, warehouse zone, device or shipment had readings outside safe storage limits? How did carriers perform on delivery time, quantity and freight cost?"],
    ["Pipeline order", "IoT batch → DuckDB mart → validation → Power BI CSV exports"],
    ["Important data note", "The current project copy does not include the official 07_iot_streaming_data.csv. Demo rows are synthetic and marked SimulationFlag=Y."],
    ["How to use", "Read Data Model, Source Files, and Field Guide. Add real refresh evidence to the Refresh Log during the two-run demo."],
    ["Team", "Hiba Fatima (ERP 29005) and Bilqees Nazar (ERP 31638)"],
]
for row in intro: start.append(row)

model = wb.create_sheet("Data Model")
model.append(["Table", "Type", "One row means", "Main links", "What it answers"])
model_rows = [
    ["DimMedicine", "Shared dimension", "One medicine", "MedicineID", "What are the allowed temperature and humidity limits?"],
    ["DimWarehouse", "Shared dimension", "One warehouse", "WarehouseID", "Which warehouse and region?"],
    ["DimVehicle", "Shared dimension", "One carrier/transport identity", "VehicleID maps to CarrierID", "Which carrier and transport mode?"],
    ["DimDevice", "Shared dimension", "One sensor device", "DeviceID", "Which device and storage zone?"],
    ["FactTelemetryReading", "Fact", "One sensor reading", "MedicineID, WarehouseID, DeviceID, ShipmentID", "Did this reading exceed medicine limits?"],
    ["FactHourlyThermalExposure", "Fact summary", "One hour and location/medicine combination", "Hour, WarehouseID, zone, MedicineID", "When and where did excursions occur?"],
    ["FactDeliveryPerformance", "Fact", "One delivery line", "MedicineID, WarehouseID, VehicleID, ShipmentID", "Was it on time and in full, and what did freight cost?"],
]
for row in model_rows: model.append(row)

sources = wb.create_sheet("Source Files")
sources.append(["File", "What it contains", "Used for", "Status"])
for row in [
    ["01_master_data.csv", "Medicine catalog and safe storage limits", "DimMedicine and excursion checks", "Included"],
    ["03_manufacturer_delivery_data.csv", "Delivery lines, carrier, promised/actual dates, quantities and freight", "Delivery performance fact and dimensions", "Included"],
    ["04_warehouse_data.csv", "Warehouse, zone and inventory snapshot references", "Warehouse dimension and demo context", "Included"],
    ["07_iot_streaming_data.csv", "Temperature, humidity and device events", "Telemetry fact", "Not in current workspace copy; add official file when available"],
    ["Generated micro-batch CSVs", "Small demonstration sensor batches", "Show Airflow and BI refresh", "Generated only for demo; SimulationFlag=Y"],
]: sources.append(row)

fields = wb.create_sheet("Field Guide")
fields.append(["Field", "Plain meaning", "Used in"])
for row in [
    ["EventTimestampUTC", "Time the sensor reading happened (UTC)", "FactTelemetryReading, hourly summary"],
    ["TemperatureC", "Temperature recorded by the sensor", "Telemetry and excursion charts"],
    ["StorageMinTempC / StorageMaxTempC", "Allowed temperature range for that medicine", "Medicine dimension and excursion check"],
    ["TemperatureExcursionFlag", "True when temperature is below or above the medicine's allowed range", "Telemetry and hourly summary"],
    ["HumidityExcursionFlag", "True when humidity is higher than the medicine's allowed maximum", "Telemetry and hourly summary"],
    ["CalculatedOTIFFlag", "True when a delivery line arrived by promise date and received quantity met or exceeded shipped quantity", "Delivery performance"],
    ["FreightCostUSD", "Recorded freight cost for a delivery line", "Carrier and cost charts"],
    ["SimulationFlag", "Y marks demo-created data; N marks source data", "All telemetry pages and refresh evidence"],
]: fields.append(row)

log = wb.create_sheet("Refresh Log")
log.append(["Run", "Run time", "Airflow result", "Rows in batch", "Total telemetry rows", "Latest event time", "Power BI refreshed", "Evidence / note"])
log.append(["Run 1", "", "", "", "", "", "", "Fill from the successful Airflow run and validation output"])
log.append(["Run 2", "", "", "", "", "", "", "Fill from the successful Airflow run and validation output"])

thin = Side(style="thin", color="D9C8DE")
for ws in wb.worksheets:
    ws.freeze_panes = "A2" if ws.title != "Start Here" else "A2"
    ws.sheet_view.showGridLines = False
    ws.row_dimensions[1].height = 30
    for cell in ws[1]:
        cell.fill = PatternFill("solid", fgColor=PLUM)
        cell.font = Font(name="Aptos", size=11, bold=True, color=WHITE)
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.font = Font(name="Aptos", size=10, color=INK)
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = Border(bottom=thin)
            if cell.row % 2 == 0: cell.fill = PatternFill("solid", fgColor=LIGHT)
    for col in ws.columns:
        letter = get_column_letter(col[0].column)
        max_len = max((len(str(c.value or "")) for c in col), default=10)
        ws.column_dimensions[letter].width = min(max(max_len + 3, 16), 48)

start.column_dimensions["A"].width = 28
start.column_dimensions["B"].width = 100
for r in range(2, start.max_row + 1): start.row_dimensions[r].height = 40
for r in range(2, model.max_row + 1): model.row_dimensions[r].height = 44
for r in range(2, sources.max_row + 1): sources.row_dimensions[r].height = 42
for r in range(2, fields.max_row + 1): fields.row_dimensions[r].height = 40
for ws in (model, sources, fields, log):
    ref = f"A1:{get_column_letter(ws.max_column)}{ws.max_row}"
    name = "T" + "".join(c for c in ws.title if c.isalnum())
    tab = Table(displayName=name, ref=ref)
    tab.tableStyleInfo = TableStyleInfo(name="TableStyleMedium4", showRowStripes=True, showColumnStripes=False)
    ws.add_table(tab)

wb.save(OUT)
print(OUT)
