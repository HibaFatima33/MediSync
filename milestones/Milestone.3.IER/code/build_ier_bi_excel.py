"""Build the IER BI workbook with formula-based summaries over exported mart data."""
from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.table import Table, TableStyleInfo


PLUM = "7B2E83"
LIGHT_PLUM = "F2E4F3"
PALE = "FAF6FB"
INK = "2D2430"
MUTED = "706676"
WHITE = "FFFFFF"
EDGE = Side(style="thin", color="E2D9E5")


def csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def number(value: str | None) -> float | int:
    if value in (None, ""):
        return 0
    return float(value)


def excel_date(value: str) -> date:
    return date.fromisoformat(value[:10])


def header(ws, title: str, subtitle: str, last_col: str = "H") -> None:
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 90
    ws.merge_cells(f"A1:{last_col}1")
    ws["A1"] = title
    ws["A1"].fill = PatternFill("solid", fgColor=PLUM)
    ws["A1"].font = Font(name="Aptos Display", size=18, bold=True, color=WHITE)
    ws["A1"].alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 36
    ws.merge_cells(f"A2:{last_col}2")
    ws["A2"] = subtitle
    ws["A2"].font = Font(name="Aptos", size=10, color=MUTED, italic=True)
    ws["A2"].alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[2].height = 30
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1


def section(ws, row: int, label: str, last_col: int = 8) -> None:
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=last_col)
    cell = ws.cell(row, 1, label)
    cell.fill = PatternFill("solid", fgColor=LIGHT_PLUM)
    cell.font = Font(name="Aptos", size=11, bold=True, color=PLUM)
    cell.alignment = Alignment(vertical="center")
    ws.row_dimensions[row].height = 23


def cards(ws, labels: list[str], start_row: int = 5) -> None:
    for i, label in enumerate(labels):
        col = 1 + 2 * i
        ws.merge_cells(start_row=start_row, start_column=col, end_row=start_row, end_column=col + 1)
        ws.merge_cells(start_row=start_row + 1, start_column=col, end_row=start_row + 2, end_column=col + 1)
        name = ws.cell(start_row, col, label)
        name.fill = PatternFill("solid", fgColor=PLUM)
        name.font = Font(name="Aptos", size=9, bold=True, color=WHITE)
        name.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        value = ws.cell(start_row + 1, col)
        value.fill = PatternFill("solid", fgColor=LIGHT_PLUM)
        value.font = Font(name="Aptos Display", size=16, bold=True, color=PLUM)
        value.alignment = Alignment(horizontal="center", vertical="center")
    for row in range(start_row, start_row + 3):
        ws.row_dimensions[row].height = 24


def write_table(ws, row: int, col: int, headers: list[str], rows: list[list], name: str | None = None) -> None:
    for j, label in enumerate(headers, col):
        cell = ws.cell(row, j, label)
        cell.fill = PatternFill("solid", fgColor=PLUM)
        cell.font = Font(name="Aptos", size=9, bold=True, color=WHITE)
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[row].height = 32
    for i, data in enumerate(rows, row + 1):
        for j, value in enumerate(data, col):
            cell = ws.cell(i, j, value)
            cell.font = Font(name="Aptos", size=9, color=INK)
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            cell.border = Border(bottom=EDGE)
            if (i - row) % 2 == 0:
                cell.fill = PatternFill("solid", fgColor=PALE)
    if name and rows:
        end_row = row + len(rows)
        end_col = col + len(headers) - 1
        table = Table(displayName=name, ref=f"{ws.cell(row,col).coordinate}:{ws.cell(end_row,end_col).coordinate}")
        table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium4", showRowStripes=True, showColumnStripes=False)
        ws.add_table(table)
        ws.auto_filter.ref = table.ref


def build_bi_workbook(root: Path) -> Path:
    exports = root / "data" / "exports"
    warehouses = csv_rows(exports / "DimWarehouse.csv")
    medicines = csv_rows(exports / "DimMedicine.csv")
    warehouse_lookup = {row["WarehouseID"]: row for row in warehouses}
    medicine_lookup = {row["MedicineID"]: row for row in medicines}

    inv_rows: list[list] = []
    for row in csv_rows(exports / "FactInventorySnapshot.csv"):
        warehouse = warehouse_lookup[row["WarehouseID"]]
        medicine = medicine_lookup[row["MedicineID"]]
        inv_rows.append([
            excel_date(row["SnapshotDate"]), warehouse["WarehouseName"], warehouse["State"],
            medicine["GenericName"], number(row["AvailableQuantityPacks"]),
            number(row["ClosingQuantityPacks"]), number(row["ReorderPointPacks"]),
            number(row["SuggestedReplenishmentPacks"]), row["StockoutRiskBand"],
            number(row["FEFOCompliantLotCount"]), number(row["FEFOObservedLotCount"]),
        ])

    exp_rows: list[list] = []
    for row in csv_rows(exports / "FactBatchExpirySnapshot.csv"):
        warehouse = warehouse_lookup[row["WarehouseID"]]
        medicine = medicine_lookup[row["MedicineID"]]
        exp_rows.append([
            excel_date(row["SnapshotDate"]), warehouse["WarehouseName"], medicine["GenericName"],
            row["ExpiryBucket"], int(number(row["DaysRemainingShelfLife"])),
            number(row["AtRiskPacks"]), number(row["FinancialAtRiskValueUSD"]),
        ])

    wb = Workbook()
    wb.calculation.fullCalcOnLoad = True
    wb.calculation.forceFullCalc = True
    wb.calculation.calcMode = "auto"

    # Simple directions first; the underlying source tabs are hidden to keep the workbook easy to use.
    start = wb.active
    start.title = "Start Here"
    header(start, "IER BI Excel - Start Here", "A simple, formula-based summary of the IER data mart.", "B")
    section(start, 4, "What do I open?", 2)
    write_table(start, 5, 1, ["Tab", "What it shows"], [
        ["Inventory", "Available stock, stockout risk and suggested reorders by warehouse."],
        ["Expiry Risk", "Medicine stock expiring within 30, 60 or 90 days and its estimated cost."],
        ["FEFO & Replenishment", "FEFO score by warehouse and medicine restock suggestions."],
    ])
    section(start, 11, "How do I update it?", 2)
    write_table(start, 12, 1, ["Step", "What to do"], [
        ["1", "Run the Airflow refresh and wait until all four tasks succeed."],
        ["2", "In the project folder, run: .\\.venv\\Scripts\\python.exe .\\milestones\\Milestone.3.IER\\code\\build_excel_deliverables.py"],
        ["3", "Open this workbook in Excel Desktop. Excel recalculates the KPI formulas when it opens."],
        ["4", "Use the Power BI report when you want its interactive filters and charts."],
    ])
    start.merge_cells("A19:B20")
    start["A19"] = "The hidden Data - Inventory and Data - Expiry tabs contain the latest exported mart rows. The visible KPI and summary values are formulas over those rows. Rebuild this file after a pipeline refresh to load new CSV exports."
    start["A19"].font = Font(name="Aptos", size=9, color=MUTED, italic=True)
    start["A19"].alignment = Alignment(wrap_text=True, vertical="center")
    start.row_dimensions[19].height = 30
    start.column_dimensions["A"].width = 27
    start.column_dimensions["B"].width = 95
    start.freeze_panes = "A5"
    start.print_area = "A1:B20"

    inv = wb.create_sheet("Inventory")
    header(inv, "1. Inventory Overview", "Which warehouses have usable stock, and where may a reorder be needed?", "H")
    inv["A3"] = "Snapshot date"
    inv["A3"].font = Font(bold=True, color=PLUM)
    inv["B3"] = "=MAX(tblInventory[Snapshot Date])"
    inv["B3"].number_format = "dd mmm yyyy"
    cards(inv, ["Available packs", "Stockout pairs", "Pairs to reorder", "Suggested packs"])
    inv["A6"] = "=SUMIFS(tblInventory[Available Packs],tblInventory[Snapshot Date],$B$3)"
    inv["C6"] = '=COUNTIFS(tblInventory[Snapshot Date],$B$3,tblInventory[Risk Band],"Stockout")'
    inv["E6"] = '=COUNTIFS(tblInventory[Snapshot Date],$B$3,tblInventory[Risk Band],"Reorder now")'
    inv["G6"] = "=SUMIFS(tblInventory[Suggested Packs],tblInventory[Snapshot Date],$B$3)"
    for cell in ("A6", "G6"):
        inv[cell].number_format = "#,##0"
    section(inv, 9, "Stock and reorder amounts by warehouse", 6)
    wnames = [row["WarehouseName"] for row in warehouses]
    wstates = {row["WarehouseName"]: row["State"] for row in warehouses}
    write_table(inv, 10, 1, ["Warehouse", "State", "Available packs", "Reorder point packs", "Suggested packs", "Pairs to reorder", "Stockout pairs"], [
        [name, wstates[name],
         f'=SUMIFS(tblInventory[Available Packs],tblInventory[Snapshot Date],$B$3,tblInventory[Warehouse],$A{r})',
         f'=SUMIFS(tblInventory[Reorder Point Packs],tblInventory[Snapshot Date],$B$3,tblInventory[Warehouse],$A{r})',
         f'=SUMIFS(tblInventory[Suggested Packs],tblInventory[Snapshot Date],$B$3,tblInventory[Warehouse],$A{r})',
         f'=COUNTIFS(tblInventory[Snapshot Date],$B$3,tblInventory[Warehouse],$A{r},tblInventory[Risk Band],"Reorder now")',
         f'=COUNTIFS(tblInventory[Snapshot Date],$B$3,tblInventory[Warehouse],$A{r},tblInventory[Risk Band],"Stockout")']
        for r, name in enumerate(wnames, 11)
    ], "tblInventoryByWarehouse")
    for row in range(11, 11 + len(wnames)):
        for col in "CDE": inv[f"{col}{row}"].number_format = "#,##0"
    chart = BarChart()
    chart.type = "bar"
    chart.style = 10
    chart.title = "Available packs vs reorder point"
    chart.x_axis.title = "Packs"
    chart.height = 7
    chart.width = 17
    chart.add_data(Reference(inv, min_col=3, max_col=4, min_row=10, max_row=10 + len(wnames)), titles_from_data=True)
    chart.set_categories(Reference(inv, min_col=1, min_row=11, max_row=10 + len(wnames)))
    chart.legend.position = "b"
    inv.add_chart(chart, "A19")
    inv.merge_cells("A34:G35")
    inv["A34"] = "Available packs are ready to use. Suggested packs are a planning estimate, not an automatic purchase order."
    inv["A34"].font = Font(italic=True, color=MUTED, size=9)
    inv["A34"].alignment = Alignment(wrap_text=True, vertical="center")
    for col, width in {"A": 38, "B": 12, "C": 19, "D": 23, "E": 19, "F": 19, "G": 16}.items(): inv.column_dimensions[col].width = width
    inv.freeze_panes = "A11"
    inv.print_area = "A1:G35"

    exp = wb.create_sheet("Expiry Risk")
    header(exp, "2. Expiry Risk", "Which lots may expire soon, and what is their estimated stock cost?", "H")
    exp["A3"] = "Snapshot date"
    exp["A3"].font = Font(bold=True, color=PLUM)
    exp["B3"] = "=Inventory!B3"
    exp["B3"].number_format = "dd mmm yyyy"
    cards(exp, ["Expired value", "Value in 0-30 days", "Value in 31-60 days", "Value in 61-90 days"])
    buckets = ["Expired", "0-30 days", "31-60 days", "61-90 days", "Over 90 days"]
    for cell, bucket in zip(("A6", "C6", "E6", "G6"), buckets[:4]):
        exp[cell] = f'=SUMIFS(tblExpiry[At-risk Value USD],tblExpiry[Snapshot Date],$B$3,tblExpiry[Expiry Bucket],"{bucket}")'
        exp[cell].number_format = '"$"#,##0'
    section(exp, 9, "At-risk stock by expiry window", 3)
    write_table(exp, 10, 1, ["Expiry window", "At-risk packs", "Estimated value (USD)"], [
        [bucket,
         f'=SUMIFS(tblExpiry[At-risk Packs],tblExpiry[Snapshot Date],$B$3,tblExpiry[Expiry Bucket],$A{r})',
         f'=SUMIFS(tblExpiry[At-risk Value USD],tblExpiry[Snapshot Date],$B$3,tblExpiry[Expiry Bucket],$A{r})']
        for r, bucket in enumerate(buckets, 11)
    ], "tblExpiryByBucket")
    for row in range(11, 16): exp[f"C{row}"].number_format = '"$"#,##0'
    chart = BarChart()
    chart.type = "bar"
    chart.style = 10
    chart.title = "Estimated value by expiry window"
    chart.x_axis.title = "USD"
    chart.height = 6.5
    chart.width = 14
    chart.add_data(Reference(exp, min_col=3, min_row=10, max_row=15), titles_from_data=True)
    chart.set_categories(Reference(exp, min_col=1, min_row=11, max_row=15))
    chart.legend = None
    exp.add_chart(chart, "E9")
    section(exp, 23, "Near-expiry stock by warehouse", 3)
    write_table(exp, 24, 1, ["Warehouse", "At-risk packs (90 days)", "Estimated value (USD)"], [
        [name,
         f'=SUMIFS(tblExpiry[At-risk Packs],tblExpiry[Snapshot Date],$B$3,tblExpiry[Warehouse],$A{r},tblExpiry[Expiry Bucket],"0-30 days")+SUMIFS(tblExpiry[At-risk Packs],tblExpiry[Snapshot Date],$B$3,tblExpiry[Warehouse],$A{r},tblExpiry[Expiry Bucket],"31-60 days")+SUMIFS(tblExpiry[At-risk Packs],tblExpiry[Snapshot Date],$B$3,tblExpiry[Warehouse],$A{r},tblExpiry[Expiry Bucket],"61-90 days")',
         f'=SUMIFS(tblExpiry[At-risk Value USD],tblExpiry[Snapshot Date],$B$3,tblExpiry[Warehouse],$A{r},tblExpiry[Expiry Bucket],"0-30 days")+SUMIFS(tblExpiry[At-risk Value USD],tblExpiry[Snapshot Date],$B$3,tblExpiry[Warehouse],$A{r},tblExpiry[Expiry Bucket],"31-60 days")+SUMIFS(tblExpiry[At-risk Value USD],tblExpiry[Snapshot Date],$B$3,tblExpiry[Warehouse],$A{r},tblExpiry[Expiry Bucket],"61-90 days")']
        for r, name in enumerate(wnames, 25)
    ], "tblExpiryByWarehouse")
    for row in range(25, 25 + len(wnames)): exp[f"C{row}"].number_format = '"$"#,##0'
    exp.merge_cells("A33:H34")
    exp["A33"] = "At-risk value is estimated stock cost for review; it is not sales or profit. Expiry windows are measured from the snapshot date above."
    exp["A33"].font = Font(italic=True, color=MUTED, size=9)
    exp["A33"].alignment = Alignment(wrap_text=True, vertical="center")
    for col, width in {"A": 38, "B": 23, "C": 24, "D": 4, "E": 17, "F": 17, "G": 17, "H": 17}.items(): exp.column_dimensions[col].width = width
    exp.freeze_panes = "A11"
    exp.print_area = "A1:H34"

    fefo = wb.create_sheet("FEFO & Replenishment")
    header(fefo, "3. FEFO & Replenishment", "Are warehouses following FEFO, and which medicines have the largest restock suggestion?", "H")
    fefo["A3"] = "Snapshot date"
    fefo["A3"].font = Font(bold=True, color=PLUM)
    fefo["B3"] = "=Inventory!B3"
    fefo["B3"].number_format = "dd mmm yyyy"
    cards(fefo, ["FEFO compliance", "Pairs to reorder", "Suggested packs", "Stockout pairs"])
    fefo["A6"] = '=IFERROR(SUMIFS(tblInventory[FEFO Compliant Lots],tblInventory[Snapshot Date],$B$3)/SUMIFS(tblInventory[FEFO Observed Lots],tblInventory[Snapshot Date],$B$3),0)'
    fefo["A6"].number_format = "0.0%"
    fefo["C6"] = '=COUNTIFS(tblInventory[Snapshot Date],$B$3,tblInventory[Risk Band],"Reorder now")'
    fefo["E6"] = "=SUMIFS(tblInventory[Suggested Packs],tblInventory[Snapshot Date],$B$3)"
    fefo["G6"] = '=COUNTIFS(tblInventory[Snapshot Date],$B$3,tblInventory[Risk Band],"Stockout")'
    for cell in ("E6",): fefo[cell].number_format = "#,##0"
    section(fefo, 9, "FEFO score by warehouse", 4)
    write_table(fefo, 10, 1, ["Warehouse", "State", "FEFO compliance", "Pairs to reorder"], [
        [name, wstates[name],
         f'=IFERROR(SUMIFS(tblInventory[FEFO Compliant Lots],tblInventory[Snapshot Date],$B$3,tblInventory[Warehouse],$A{r})/SUMIFS(tblInventory[FEFO Observed Lots],tblInventory[Snapshot Date],$B$3,tblInventory[Warehouse],$A{r}),0)',
         f'=COUNTIFS(tblInventory[Snapshot Date],$B$3,tblInventory[Warehouse],$A{r},tblInventory[Risk Band],"Reorder now")']
        for r, name in enumerate(wnames, 11)
    ], "tblFEFOByWarehouse")
    for row in range(11, 11 + len(wnames)): fefo[f"C{row}"].number_format = "0.0%"
    chart = BarChart()
    chart.type = "bar"
    chart.style = 10
    chart.title = "FEFO compliance by warehouse"
    chart.x_axis.title = "Percent"
    chart.height = 6.5
    chart.width = 15
    chart.add_data(Reference(fefo, min_col=3, min_row=10, max_row=10 + len(wnames)), titles_from_data=True)
    chart.set_categories(Reference(fefo, min_col=1, min_row=11, max_row=10 + len(wnames)))
    chart.legend = None
    fefo.add_chart(chart, "F9")
    section(fefo, 20, "Suggested packs by medicine", 2)
    medicine_names = sorted({row["GenericName"] for row in medicines})
    write_table(fefo, 21, 1, ["Medicine", "Suggested packs"], [
        [name, f'=SUMIFS(tblInventory[Suggested Packs],tblInventory[Snapshot Date],$B$3,tblInventory[Medicine],$A{r})']
        for r, name in enumerate(medicine_names, 22)
    ], "tblSuggestedByMedicine")
    for row in range(22, 22 + len(medicine_names)): fefo[f"B{row}"].number_format = "#,##0"
    fefo.merge_cells("D20:H22")
    fefo["D20"] = "Use the filter arrow in Suggested packs to sort largest to smallest. These amounts are planning suggestions, not purchase orders."
    fefo["D20"].font = Font(italic=True, color=MUTED, size=9)
    fefo["D20"].alignment = Alignment(wrap_text=True, vertical="center")
    for col, width in {"A": 38, "B": 18, "C": 22, "D": 18, "E": 16, "F": 16, "G": 16, "H": 16}.items(): fefo.column_dimensions[col].width = width
    fefo.freeze_panes = "A11"
    fefo.print_area = "A1:H85"

    # These are source inputs for the visible formulas. Keep them hidden so the four simple BI tabs stay first.
    inventory_data = wb.create_sheet("Data - Inventory")
    inventory_headers = ["Snapshot Date", "Warehouse", "State", "Medicine", "Available Packs", "Closing Packs", "Reorder Point Packs", "Suggested Packs", "Risk Band", "FEFO Compliant Lots", "FEFO Observed Lots"]
    write_table(inventory_data, 1, 1, inventory_headers, inv_rows, "tblInventory")
    inventory_data.freeze_panes = "A2"
    inventory_data.sheet_state = "hidden"

    expiry_data = wb.create_sheet("Data - Expiry")
    expiry_headers = ["Snapshot Date", "Warehouse", "Medicine", "Expiry Bucket", "Days Left", "At-risk Packs", "At-risk Value USD"]
    write_table(expiry_data, 1, 1, expiry_headers, exp_rows, "tblExpiry")
    expiry_data.freeze_panes = "A2"
    expiry_data.sheet_state = "hidden"

    for sheet in wb.worksheets:
        sheet.sheet_view.showGridLines = False
    wb.active = 0
    output = root / "Milestone.3.IER.BI.Excel.xlsx"
    wb.save(output)
    return output
