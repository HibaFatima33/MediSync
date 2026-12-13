"""Build the short Phase 3 report with stated assumptions and dashboard story."""
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

PACKAGE = Path(__file__).resolve().parents[1]
OUTPUT = PACKAGE / "Milestone.4.Report.pdf"
PLUM = colors.HexColor("#873C96")
LIGHT = colors.HexColor("#F3E8F5")
INK = colors.HexColor("#342338")

styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name="CoverTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=20, leading=25, textColor=PLUM, alignment=TA_CENTER, spaceAfter=14))
styles.add(ParagraphStyle(name="H2Plum", parent=styles["Heading2"], textColor=PLUM, fontSize=13, leading=16, spaceBefore=8, spaceAfter=5))
styles.add(ParagraphStyle(name="BodySmall", parent=styles["BodyText"], fontSize=9, leading=13, textColor=INK, spaceAfter=5))
styles.add(ParagraphStyle(name="Cell", parent=styles["BodyText"], fontSize=8, leading=10, textColor=INK))

def para(text): return Paragraph(text, styles["BodySmall"])
def cell(text): return Paragraph(text, styles["Cell"])

def header_footer(canvas, doc):
    canvas.saveState()
    w, h = letter
    canvas.setFillColor(PLUM); canvas.rect(0, h - 0.32*inch, w, 0.32*inch, fill=1, stroke=0)
    canvas.setFillColor(colors.white); canvas.setFont("Helvetica-Bold", 8)
    canvas.drawString(0.55*inch, h - 0.22*inch, "MEDISYNC  |  PHASE 3 TRACEABILITY & COLD CHAIN")
    canvas.setStrokeColor(colors.HexColor("#DCCBE0")); canvas.line(0.55*inch, 0.48*inch, w - 0.55*inch, 0.48*inch)
    canvas.setFillColor(PLUM); canvas.setFont("Helvetica", 8)
    canvas.drawString(0.55*inch, 0.30*inch, "Hiba Fatima (ERP 29005)  |  Bilqees Nazar (ERP 31638)")
    canvas.drawRightString(w - 0.55*inch, 0.30*inch, f"Page {doc.page}")
    canvas.restoreState()

story = [
    Spacer(1, 0.35*inch),
    Paragraph("End-to-End Traceability &amp;<br/>Cold-Chain Performance Data Mart", styles["CoverTitle"]),
    Paragraph("Milestone 4  |  MediSync  |  Fall 2026", styles["BodySmall"]),
    Spacer(1, 0.1*inch),
    Paragraph("Project goal", styles["H2Plum"]),
    para("This phase helps a supply-chain team identify medicine readings outside their allowed storage conditions and review delivery reliability. It combines medicine limits, warehouse locations, delivery records and sensor events for analysis."),
    Paragraph("Pipeline and data model", styles["H2Plum"]),
    para("Airflow runs four separate tasks: ingest a small telemetry micro-batch, build the DuckDB mart, validate readings and delivery measures, then export CSV tables for Power BI. The shared dimensions describe medicine, warehouse, vehicle/carrier and device. The facts keep their own grain: one row per sensor reading, one summary per hour/location/medicine, and one row per delivery line."),
]
rows = [
    [cell("Dashboard page"), cell("What it shows and the question it answers")],
    [cell("Cold-Chain Excursions"), cell("Temperature and humidity readings compared with medicine-specific limits. A time trend, warehouse/device comparison and detail table help locate the affected medicine, device, zone and shipment." )],
    [cell("Hourly Exposure"), cell("Hourly summaries show when and where excursion readings occurred. The page helps identify repeated risk periods; it summarizes recorded sensor points and does not estimate exposure between readings." )],
    [cell("Delivery Performance"), cell("OTIF means on time and in full. Carrier and warehouse visuals compare delivery reliability, freight cost and freight cost per pack." )],
]
t = Table(rows, colWidths=[1.55*inch, 5.2*inch], repeatRows=1)
t.setStyle(TableStyle([
    ("BACKGROUND", (0,0), (-1,0), PLUM), ("TEXTCOLOR", (0,0), (-1,0), colors.white),
    ("VALIGN", (0,0), (-1,-1), "TOP"), ("GRID", (0,0), (-1,-1), 0.4, colors.HexColor("#D5C6D9")),
    ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, LIGHT]),
    ("LEFTPADDING", (0,0), (-1,-1), 6), ("RIGHTPADDING", (0,0), (-1,-1), 6),
    ("TOPPADDING", (0,0), (-1,-1), 6), ("BOTTOMPADDING", (0,0), (-1,-1), 6),
]))
story += [Paragraph("Dashboard story", styles["H2Plum"]), t, Spacer(1, 7),
          Paragraph("Implementation challenges and approach", styles["H2Plum"]),
          para("The official IoT source file was not present in the available project copy, so real sensor results could not be built or claimed. The pipeline accepts the official file when supplied and uses a clearly marked synthetic micro-batch only for demonstrating ingestion and refresh. A second challenge is that temperature limits differ by medicine; the pipeline joins readings to the medicine master and evaluates each event against that medicine’s limits. Finally, sensor readings and delivery lines have different grains, so they are stored in separate facts to prevent duplicated counts in BI."),
          Paragraph("Assumptions and limits", styles["H2Plum"]),
          para("The medicine master supplies minimum/maximum temperature and maximum humidity values. Calculated OTIF is true when a delivery line arrives on or before its promised date and received quantity is at least the shipped quantity; the original source OTIF field is retained separately. Hourly exposure counts are aggregates of available readings, not a continuous thermal dose calculation. Synthetic demo rows carry SimulationFlag=Y and must not be described as real observations."),
          para("The current package includes the data mart code, Airflow DAG, SQL queries, a DWH design workbook, Power BI build instructions and a split demo script. Add the official 07_iot_streaming_data.csv and save the finished Power BI report before treating the live dashboard portion as complete.")]

doc = SimpleDocTemplate(str(OUTPUT), pagesize=letter, rightMargin=0.55*inch, leftMargin=0.55*inch, topMargin=0.48*inch, bottomMargin=0.62*inch, title="MediSync Phase 3 Traceability Report", author="Hiba Fatima and Bilqees Nazar")
doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
print(OUTPUT)
