"""Create the labeled IER DWH and BI Excel deliverables from mart summaries."""
from __future__ import annotations

import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.table import Table, TableStyleInfo


ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "data" / "exports" / "workbook_content.json").read_text(encoding="utf-8"))
NAVY = "17324D"
TEAL = "147D80"
MINT = "DFF3EF"
PALE = "F2F6F8"
INK = "203145"
MUTED = "64788A"
AMBER = "E9A23B"
WHITE = "FFFFFF"
RED = "FDE9E5"
YELLOW = "FFF0DB"
THIN = Side(style="thin", color="D9E3E8")


def title(ws, text: str, subtitle: str = "") -> None:
    ws.sheet_view.showGridLines = False
    ws.merge_cells("A1:H1")
    cell = ws["A1"]
    cell.value = text
    cell.fill = PatternFill("solid", fgColor=NAVY)
    cell.font = Font(name="Aptos Display", size=18, bold=True, color=WHITE)
    cell.alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 34
    ws.merge_cells("A2:H2")
    ws["A2"] = subtitle
    ws["A2"].font = Font(name="Aptos", size=10, color=MUTED, italic=True)
    ws["A2"].alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[2].height = 28


def add_table(ws, start_row: int, start_col: int, headers: list[str], rows: list[list], name: str) -> None:
    for col, header in enumerate(headers, start_col):
        cell = ws.cell(start_row, col, header)
        cell.fill = PatternFill("solid", fgColor=TEAL)
        cell.font = Font(name="Aptos", size=10, bold=True, color=WHITE)
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        cell.border = Border(bottom=Side(style="medium", color=NAVY))
    for r_idx, row in enumerate(rows, start_row + 1):
        for c_idx, value in enumerate(row, start_col):
            cell = ws.cell(r_idx, c_idx, value)
            cell.font = Font(name="Aptos", size=9, color=INK)
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = Border(bottom=THIN)
            if (r_idx - start_row) % 2 == 0:
                cell.fill = PatternFill("solid", fgColor=PALE)
    end_row = start_row + len(rows)
    end_col = start_col + len(headers) - 1
    if rows:
        ref = f"{ws.cell(start_row,start_col).coordinate}:{ws.cell(end_row,end_col).coordinate}"
        table = Table(displayName=name, ref=ref)
        table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True, showColumnStripes=False)
        ws.add_table(table)
    ws.freeze_panes = ws.cell(start_row + 1, start_col).coordinate
    ws.auto_filter.ref = f"{ws.cell(start_row,start_col).coordinate}:{ws.cell(end_row,end_col).coordinate}"


def configure_widths(ws, widths: dict[str, float]) -> None:
    for col, width in widths.items():
        ws.column_dimensions[col].width = width


def build_dwh() -> None:
    from build_m1_style_ier_workbook import build_dwh as build_template_dwh
    build_template_dwh()


def add_chart(ws, title_text: str, data_col: int, cats_col: int, rows: int, anchor: str, horizontal: bool = True, percent: bool = False):
    chart = BarChart()
    chart.type = "bar" if horizontal else "col"
    chart.style = 10
    chart.title = title_text
    chart.y_axis.title = None
    chart.x_axis.title = "Percent" if percent else "Packs / USD"
    chart.height = 7.4
    chart.width = 13.4
    chart.legend = None
    chart.add_data(Reference(ws, min_col=data_col, min_row=3, max_row=3 + rows), titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=cats_col, min_row=4, max_row=3 + rows))
    if percent:
        chart.x_axis.numFmt = '0%'
    ws.add_chart(chart, anchor)


def build_bi() -> None:
    from build_ier_bi_excel import build_bi_workbook

    build_bi_workbook(ROOT)


if __name__ == "__main__":
    build_dwh()
    build_bi()
    print("Created Milestone.3.IER.DWH.Excel.xlsx and Milestone.3.IER.BI.Excel.xlsx")




