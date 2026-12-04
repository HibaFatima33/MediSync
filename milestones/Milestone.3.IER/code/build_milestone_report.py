"""Create the five-page plum-themed IER milestone report."""
from __future__ import annotations

import json
import os
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "data/exports/workbook_content.json").read_text(encoding="utf-8"))
OUT = Path(os.environ.get("IER_REPORT_OUTPUT", ROOT / "Milestone.3.Report.pdf"))

PLUM = colors.HexColor("#5B2C6F")
PURPLE = colors.HexColor("#8E44AD")
LILAC = colors.HexColor("#F4ECF7")
INK = colors.HexColor("#263238")
MUTED = colors.HexColor("#64727D")
LINE = colors.HexColor("#DCCFE2")
WHITE = colors.white

styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name="CoverTitleIER", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=23, leading=27, textColor=PLUM, alignment=TA_LEFT, spaceAfter=5))
styles.add(ParagraphStyle(name="SubTitleIER", parent=styles["Normal"], fontSize=9.5, leading=13, textColor=MUTED, spaceAfter=6))
styles.add(ParagraphStyle(name="SectionIER", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=13, leading=16, textColor=PLUM, spaceBefore=2, spaceAfter=5))
styles.add(ParagraphStyle(name="SubSectionIER", parent=styles["Heading3"], fontName="Helvetica-Bold", fontSize=9.5, leading=12, textColor=PURPLE, spaceBefore=3, spaceAfter=3))
styles.add(ParagraphStyle(name="BodyIER", parent=styles["BodyText"], fontSize=8, leading=10.5, textColor=INK, spaceAfter=3))
styles.add(ParagraphStyle(name="SmallIER", parent=styles["BodyText"], fontSize=7, leading=8.5, textColor=INK))
styles.add(ParagraphStyle(name="HeaderCellIER", parent=styles["BodyText"], fontSize=7.2, leading=8.5, textColor=WHITE, fontName="Helvetica-Bold"))
styles.add(ParagraphStyle(name="CalloutIER", parent=styles["BodyText"], fontSize=7.7, leading=9.5, textColor=PLUM, backColor=LILAC, borderColor=PURPLE, borderWidth=0.6, borderPadding=6, spaceBefore=2, spaceAfter=4))
styles.add(ParagraphStyle(name="ChartLabelIER", parent=styles["BodyText"], fontName="Helvetica-Bold", fontSize=7.3, leading=8.7, textColor=PLUM))
styles.add(ParagraphStyle(name="ChartBodyIER", parent=styles["BodyText"], fontSize=7.3, leading=8.8, textColor=INK))
styles.add(ParagraphStyle(name="RunHeadRightIER", parent=styles["BodyText"], fontName="Helvetica-Bold", fontSize=6.8, leading=8, textColor=WHITE, alignment=2))


def p(text: str, style: str = "BodyIER") -> Paragraph:
    return Paragraph(text, styles[style])


def table(rows, widths, header=True):
    converted = [[p(str(cell), "HeaderCellIER" if header and r == 0 else "SmallIER") for cell in row] for r, row in enumerate(rows)]
    t = Table(converted, colWidths=widths, repeatRows=1 if header else 0, hAlign="LEFT")
    commands = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("GRID", (0, 0), (-1, -1), 0.35, LINE),
    ]
    if header:
        commands.append(("BACKGROUND", (0, 0), (-1, 0), PLUM))
    for r in range(1 if header else 0, len(rows)):
        if r % 2 == 0:
            commands.append(("BACKGROUND", (0, r), (-1, r), LILAC))
    t.setStyle(TableStyle(commands))
    return t


def explanation_table(rows):
    converted = [[p(label, "ChartLabelIER"), p(text, "ChartBodyIER")] for label, text in rows]
    t = Table(converted, colWidths=[43*mm, 133*mm], hAlign="LEFT")
    commands = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("GRID", (0, 0), (-1, -1), 0.35, LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("BACKGROUND", (0, 0), (0, -1), LILAC),
    ]
    for r in range(1, len(rows), 2):
        commands.append(("BACKGROUND", (1, r), (1, r), colors.HexColor("#FBF9FC")))
    t.setStyle(TableStyle(commands))
    return t


def note_box(text):
    t = Table([[p(text, "SmallIER")]], colWidths=[176*mm], hAlign="LEFT")
    t.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,-1), LILAC), ("BOX", (0,0), (-1,-1), 0.7, PURPLE), ("LEFTPADDING", (0,0), (-1,-1), 6), ("RIGHTPADDING", (0,0), (-1,-1), 6), ("TOPPADDING", (0,0), (-1,-1), 5), ("BOTTOMPADDING", (0,0), (-1,-1), 5)]))
    return t


def page_chrome(canvas, doc):
    canvas.saveState()
    width, height = A4
    canvas.setStrokeColor(PURPLE)
    canvas.setLineWidth(0.8)
    canvas.line(17*mm, 16*mm, width-17*mm, 16*mm)
    canvas.setFillColor(MUTED)
    canvas.setFont("Helvetica", 7.5)
    canvas.drawString(17*mm, 10*mm, "Hiba Fatima (ERP 29005)  |  Bilqees Nazar (ERP 31638)")
    canvas.drawRightString(width-17*mm, 10*mm, f"Page {doc.page}")
    canvas.restoreState()


def running_header():
    row = [[p("MEDISYNC  |  MILESTONE 3", "HeaderCellIER"), p("INVENTORY • EXPIRY • REPLENISHMENT", "RunHeadRightIER")]]
    t = Table(row, colWidths=[88*mm, 88*mm], rowHeights=[7*mm], hAlign="LEFT")
    t.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,-1), PLUM), ("VALIGN", (0,0), (-1,-1), "MIDDLE"), ("LEFTPADDING", (0,0), (-1,-1), 5), ("RIGHTPADDING", (0,0), (-1,-1), 5), ("TOPPADDING", (0,0), (-1,-1), 2), ("BOTTOMPADDING", (0,0), (-1,-1), 2)]))
    return t


source = DATA["sourceCounts"]
sumry = DATA["summary"]
table_counts = DATA["tableCounts"]
story = []

# Page 1 — project, source data, and pipeline.
story += [running_header(), Spacer(1, 4*mm), p("PHASE 2 • INVENTORY, EXPIRY & REPLENISHMENT", "SubTitleIER"), p("Inventory, Expiry & Replenishment<br/>Data Mart and BI Dashboard", "CoverTitleIER"), p("Milestone 3 report | Hiba Fatima and Bilqees Nazar", "SubTitleIER")]
story += [p("Problem and goal", "SectionIER"), p("Medicine stock can run out, sit unused, or expire before teams notice. Manufacturing, delivery and warehouse records are separate, so it is difficult to see the full picture. This project combines them into a dated inventory mart and dashboard to help teams find stock risks, review near-expiry batches and plan replenishment.")]
story += [p("Source data", "SectionIER"), table([["Source file", "Rows", "What it contains"], ["01_master_data.csv", f"{source['01_master_data.csv']:,}", "Medicine, shelf life and planning settings"], ["02_manufacturing_data.csv", f"{source['02_manufacturing_data.csv']:,}", "Production orders, batches and costs"], ["03_manufacturer_delivery_data.csv", f"{source['03_manufacturer_delivery_data.csv']:,}", "Shipment lines and warehouse destinations"], ["04_warehouse_data.csv", f"{source['04_warehouse_data.csv']:,}", "Daily warehouse and batch stock snapshots"]], [55*mm, 22*mm, 99*mm])]
story += [Spacer(1, 3*mm), p("How the pipeline works", "SectionIER"), p("Airflow runs four tasks in order: prepare a daily snapshot, build the DuckDB mart, validate the records, and export tables for Power BI. Airflow runs in WSL and calls the Windows API. The Power BI Desktop report is refreshed after each successful pipeline run.")]
flow = Table([[p("Source files  &gt;  snapshot preparation  &gt;  DuckDB facts and dimensions  &gt;  validation  &gt;  Power BI tables  &gt;  Power BI refresh", "SmallIER")]], colWidths=[176*mm], hAlign="LEFT")
flow.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,-1), LILAC), ("BOX", (0,0), (-1,-1), 0.7, PURPLE), ("LEFTPADDING", (0,0), (-1,-1), 6), ("RIGHTPADDING", (0,0), (-1,-1), 6), ("TOPPADDING", (0,0), (-1,-1), 6), ("BOTTOMPADDING", (0,0), (-1,-1), 6)]))
story += [flow, Spacer(1, 2*mm)]
story += [p("Problem-solving approach", "SubSectionIER"), p("For the DWH, we checked source columns and row grains first, kept inventory, expiry, delivery and manufacturing records in separate fact tables, calculated only measures supported by available fields, and checked keys, dates, quantities and row counts. For BI, we mapped stockout, expiry and FEFO decisions to clear KPIs and visuals, used a single snapshot-date filter for stock measures, and checked the dashboard summaries against warehouse and lot-level mart data.")]
story += [p("Data mart fact tables", "SubSectionIER"), table([["Fact table", "One row represents", "Main use"], ["FactInventorySnapshot", "Medicine + warehouse + snapshot date", "Stock, risk, reorder and FEFO measures"], ["FactBatchExpirySnapshot", "Lot + medicine + warehouse + snapshot date", "Expiry window, packs and estimated value"], ["FactDeliveryLine", "One manufacturer shipment line", "Received, shipped, damaged and short packs"], ["FactManufacturingOrder", "One production order / batch", "Planned, released and rejected production"]], [43*mm, 68*mm, 65*mm])]
story += [p("Engineering dashboard analysis", "SubSectionIER"), p("Airflow task states show whether pipeline stages completed; five validation checks report data quality; exported counts and SnapshotDate partitions confirm that refresh data reached the mart. These technical signals complement the business dashboard pages.")]
story += [PageBreak(), running_header()]

# Page 2 — include the exact schema image supplied for the report.
story += [p("1. IER Data Mart constellation", "SectionIER"), p("This figure shows the three shared dimensions and four fact tables in the data mart. The key symbols and connector lines show how the tables are related.")]
constellation = Image(str(ROOT / "evidence" / "IER.Fact.Constellation.Report.png"), width=176*mm, height=212.3*mm)
story += [constellation]
story += [PageBreak()]

def dashboard_page(title: str, filename: str, intro: str, rows, note: str | None = None):
    shot = Image(str(ROOT / "evidence" / filename), width=176*mm, height=98.6*mm)
    story.extend([running_header(), p(title, "SectionIER"), p(intro), shot, Spacer(1, 2*mm), explanation_table(rows)])
    if note:
        story.extend([Spacer(1, 2*mm), note_box(note)])
    story.append(PageBreak())


# Page 3 — one full dashboard page with its own explanation.
dashboard_page(
    "2. Inventory Overview dashboard",
    "PowerBI.Inventory.Overview.png",
    "This page helps warehouse teams see what is available, what may run short and where to review replenishment.",
    [
        ("KPI cards", "Available Packs is stock available to use. Stockout Pairs and Reorder Now Pairs count medicine–warehouse combinations that need review. Suggested Replenishment Packs estimates the amount to reach the reorder point; FEFO and Near Expiry Value summarize related risks."),
        ("Available vs Reorder Point", "The warehouse bars compare available packs with the calculated reorder point, helping teams spot locations below their planning target."),
        ("Risk by state", "The stacked bars split medicine–warehouse pairs into Healthy, Reorder now, Watch and Stockout bands for each state."),
        ("Risk donut", "The donut shows how the selected pairs are divided across the risk bands."),
        ("Detail table", "The table names the warehouse and medicine and shows available and suggested packs, so a team can investigate a flagged pair."),
    ],
    "Select one SnapshotDate for stock and suggested-replenishment cards. Otherwise, the same stock may be counted once for every selected daily snapshot.",
)

# Page 4 — expiry dashboard with each chart described separately.
dashboard_page(
    "3. Expiry Risk dashboard",
    "PowerBI.Expiry.Risk.png",
    "This page shows which medicine lots may expire soon and estimates the inventory cost tied to those lots.",
    [
        ("Expiry KPI cards", "Show expired-stock cost and estimated at-risk value in the next 30, 31–60 and 61–90 days."),
        ("Expiry-window donut", "Shows how the estimated at-risk value is split across the expiry windows."),
        ("Warehouse bars", "Compare at-risk value and packs by warehouse, highlighting where the expiry exposure is concentrated."),
        ("Monthly line", "Shows how estimated near-expiry value changes by month, making changes over time easier to spot."),
        ("Expiry matrix", "Breaks at-risk packs and estimated value down by warehouse and expiry window for follow-up."),
    ],
    "Select one snapshot date when reading expiry totals. The dollar value estimates inventory cost; it is not a booked financial loss.",
)

# Page 5 — FEFO/replenishment dashboard plus required problems and refresh evidence.
story += [running_header(), p("4. FEFO and Replenishment dashboard", "SectionIER"), p("This page helps compare FEFO compliance by warehouse and review suggested orders by medicine.")]
story += [Image(str(ROOT / "evidence" / "PowerBI.FEFO.Replenishment.png"), width=176*mm, height=98.6*mm), Spacer(1, 2*mm)]
story += [explanation_table([
    ("KPI cards", "FEFO Compliance is the share marked compliant. Reorder Now Pairs counts pairs to review. Suggested Replenishment Packs is the calculated quantity. ‘--’ means Over-Allocated has no displayed value under the current filter."),
    ("FEFO by warehouse + gauge", "The bars compare warehouse compliance; the gauge compares the selected result with the 100% goal."),
    ("Replenishment by medicine", "Ranks medicines by suggested packs so planners can see where the largest calculated quantities are."),
    ("Lot detail table", "Shows lot-level FEFO flags to help teams investigate which warehouse records need checking."),
])]
story += [Spacer(1, 2*mm), note_box("Select one SnapshotDate for stock and replenishment totals. Summing multiple daily snapshots can overstate the stock or suggested quantity.")]
story += [Spacer(1, 2*mm), p("Implementation problems and solutions", "SubSectionIER")]
story += [table([["Problem", "Solution"], ["Some manufacturing rows had no batch cost", "Use medicine standard cost as the documented estimate when batch cost is missing."], ["Warehouse input ended on 31 Dec 2025", "Carry the last stock forward for two demo snapshots and label those rows simulated—not real movement."], ["No business overstock limit was supplied", "Show capacity/over-allocation indicators instead of inventing a threshold."], ["Fact tables have different row grains", "Keep each fact separate and use shared dimensions to compare them safely."]], [63*mm, 113*mm])]
story += [Spacer(1, 2*mm), p("Two-refresh evidence and limits", "SubSectionIER"), p("Each demo refresh added 134 simulated lot rows and 120 aggregated medicine–warehouse rows while retaining earlier snapshots. The source quantities were carried forward, so this demonstrates snapshot history and expiry aging—not new real deliveries or changing stock. FEFO follows the supplied source flag, and the replenishment rate uses recent shipped packs as a planning proxy.")]

doc = SimpleDocTemplate(str(OUT), pagesize=A4, rightMargin=17*mm, leftMargin=17*mm, topMargin=21*mm, bottomMargin=21*mm, title="Milestone 3 IER Report", author="Hiba Fatima and Bilqees Nazar")
doc.build(story, onFirstPage=page_chrome, onLaterPages=page_chrome)
print(OUT)
