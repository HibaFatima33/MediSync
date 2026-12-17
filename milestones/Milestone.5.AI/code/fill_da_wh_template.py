from pathlib import Path
from copy import copy
from shutil import copy2
from openpyxl import load_workbook
from openpyxl.styles import Alignment
from openpyxl.drawing.image import Image as XLImage
from openpyxl.utils import get_column_letter
P=Path(r"D:\IDA'26\Project Phase 1\milestones\Phase.4.Bonus.Enterprise"); T=Path(r"D:\Downloads\DAWH.BI.Template (1).xlsx"); O=P/"Milestone.4.Bonus.Enterprise.BI.Excel.xlsx"
(P/"templates").mkdir(exist_ok=True); copy2(T,P/"templates"/"DAWH.BI.Template.xlsx"); w=load_workbook(T)
def put(s,cell,val,wrap=True):
 c=s[cell]; c.value=val; a=copy(c.alignment); a=Alignment(horizontal=a.horizontal,vertical="top",wrap_text=wrap,indent=a.indent); c.alignment=a
def ht(s,r,n): s.row_dimensions[r].height=n
# Business needs
s=w["Business.Req.XRay"]
A={2:"Enterprise pharmaceutical supply chain: sales, hospital demand, warehouse stock, expiry, delivery and cold-chain monitoring.",3:"Combine the three phase data marts into one enterprise fact constellation for analysis.",4:"Pharmacies record sales; hospitals record medicine demand; manufacturers release batches and send them to warehouses. Warehouses track stock and expiry. Vehicles and devices record delivery and temperature/humidity. Shared medicine, date, warehouse and transport dimensions make these topics comparable. Each fact keeps its own row meaning so totals are not multiplied.",5:"Pharmacy and hospital planners; warehouse and replenishment teams; manufacturing and delivery coordinators; cold-chain quality staff; managers; and data engineers who monitor refreshes.",6:"Competitor data was not supplied, so we do not make claims about how competitors perform. A fair comparison needs public or licensed data with matching definitions and dates.",7:"No external case-study data was supplied. Our project example is the three-mart integration: shared dimensions connect the topics, while separate fact tables preserve their original grain.",8:"Compare sales with hospital demand; find high unmet demand and low stock; rank replenishment needs; track expiry and FEFO; find temperature/humidity breaches; compare OTIF and freight; and check refresh health. Filter by medicine, warehouse, date, hospital, pharmacy, carrier and vehicle.",9:"Also provide time trends, year/month drill-down, top/bottom lists, threshold alerts, product/location comparisons, data freshness, validation status and a way to identify simulated rows. Every measure needs a unit and a clear fact grain.",10:"Net sales USD; gross margin USD; unfulfilled demand packs; available packs; stockout/reorder medicine-warehouse pairs; suggested replenishment packs; near-expiry value USD; FEFO %; temperature/humidity breaches; affected shipments; OTIF %; freight USD and freight per shipped pack; pipeline success/SLA; simulation event count.",11:"See supply and demand together so teams can protect needed medicines, replenish low stock, reduce expiry waste, protect cold-chain products, improve deliveries and detect failed or slow refreshes."}
for r,v in A.items():put(s,f"C{r}",v)
# Source systems map
s=w["OLTP.XRay"];put(s,"C2","Join the Phase 1 sales/demand, Phase 2 inventory and Phase 3 traceability marts for enterprise analysis; keep the fact tables separate.")
put(s,"C3","01_master_data.csv; 02_manufacturing_data.csv; 03_manufacturer_delivery_data.csv; 04_warehouse_data.csv; 05_pharmacy_sales.csv; 06_hospital_demand.csv; 07_iot_streaming_data.csv and the existing phase DuckDB marts.")
src=[
("01_master_data.csv","DimEnterpriseMedicine","Medicine ID, SKU, name, class, pack, price, storage limits","Medicine details, costs/prices","Shared medicine master; choose best populated values."),
("05_pharmacy_sales.csv","Date, Pharmacy, Warehouse, Medicine, SalesProfile","Date, pharmacy, warehouse, product, channel/status","Sold/returned packs, net sales, tax, cost, margin","One pharmacy sales transaction line."),
("06_hospital_demand.csv","Date, Hospital, Location, Medicine, DemandStatus","Hospital, location, product, request/formulary status","Forecast/requested/received/consumed/unfulfilled packs","One hospital demand record; packs, not dollars."),
("02_manufacturing_data.csv","Date, Medicine","Order/release date and product","Planned/actual/rejected/released packs, yield, cost","One manufacturing order/batch."),
("03_manufacturer_delivery_data.csv","Date, Warehouse, Medicine, Vehicle","Dispatch/promised/arrival date, destination, carrier","Shipped/received/short/damaged packs, freight, OTIF","One delivery line."),
("04_warehouse_data.csv","Date, Warehouse, Medicine","Snapshot, warehouse, product","Opening/closing/available stock, reorder, capacity","Stock by date/product; lot detail is separate."),
("07_iot_streaming_data.csv","Date, Device, Vehicle, Warehouse, Medicine","Event time, device, zone, shipment and product","Temperature, humidity and excursion flags","Generated demo readings are marked simulated."),
("Phase DuckDB marts + demo stream","10 shared dimensions, 13 facts","Stable IDs, dates and source-mart labels","Stock projection, events, run status and row counts","Source marts read-only; generated events use SimulationFlag=Y.")]
for i,row in enumerate(src,5):
 for j,v in enumerate(row,1):put(s,f"{get_column_letter(j)}{i}",v)
 ht(s,i,50)
# Transformation sheets
s=w["Transform.OLTP"]
dt=[("Medicine fields","DimEnterpriseMedicine","Conform on MedicineID; choose populated preferred attributes.","Shared product key."),
("Warehouse fields","DimEnterpriseWarehouse","Conform on WarehouseID; standardize name/location.","Retain capacity and source-mart presence."),
("Calendar dates","DimEnterpriseDate","Create one date row and derive year, quarter, month, day.","Shared date filtering."),
("Vehicle/carrier","DimEnterpriseVehicle","Match VehicleID; retain carrier and transport details.","Delivery and telemetry."),
("Sensor/device","DimEnterpriseDevice","Match DeviceID; retain warehouse zone and type.","Telemetry."),
("Pharmacy/sales profile","DimEnterprisePharmacy; DimEnterpriseSalesProfile","Separate pharmacy identity from transaction channel/status.","Avoid mixing transaction data into pharmacy."),
("Hospital/location","DimEnterpriseHospital; DimEnterpriseLocation","Keep hospital details separate; share LocationKey.","Geographic roll-up."),
("Request status","DimEnterpriseDemandStatus","Normalize request and formulary statuses.","Hospital demand."),
("Natural keys","All dimensions","Preserve source IDs as stable conformed keys.","Do not join facts row by row."),
("Quality checks","All dimensions","Check required keys, uniqueness, dates and data types.","Count/flag invalid rows."),
("History assumption","All descriptive dimensions","Current descriptions only; full Type 2 history is not claimed.","Can add effective dates later.")]
for i,(a,b,c,d) in enumerate(dt,3):
 for col,v in zip("BCDEG",[a,b,"varchar / numeric",c,d]):put(s,f"{col}{i}",v)
 ht(s,i,43)
fr=[
("FactPharmacySales","One sales transaction line","Keep amounts, packs, returns and margin together.","Do not join raw facts."),
("FactHospitalDemand","One hospital demand record","Keep requested/received/consumed/unfulfilled packs.","Packs, not USD."),
("FactInventorySnapshot","Snapshot date + warehouse + medicine","Calculate stock, safety/reorder points and risk.","Periodic snapshot."),
("FactBatchExpirySnapshot","Snapshot date + warehouse lot/batch","Calculate days to expiry, bucket, risk value and FEFO.","Lot snapshot; cost basis."),
("FactManufacturingOrder","One order/batch","Keep planned/released/rejected quantity, yield and cost.","Separate from stock."),
("FactDeliveryLine","One source delivery line","Keep dates, quantities, freight and source OTIF.","Delivery grain."),
("FactTelemetryReading","One sensor event","Check medicine limits; retain breach flags.","Raw reading; simulated flag."),
("FactHourlyThermalExposure","One hour + location/product context","Aggregate count, min/avg/max and breach counts.","Hourly summary."),
("FactDeliveryPerformance","One shipment line with vehicle","Calculate OTIF from dates and shipped/received packs.","Keep source OTIF too."),
("FactEnterpriseStockPosition","Baseline date + warehouse + medicine after demo","Show baseline, simulated change, projected stock and risk.","Not physical stock movement."),
("FactEnterpriseSimulationEvent","One generated event","Store event type, source, date, quantity/value/telemetry and flag.","Five streams; flag Y."),
("FactPipelineRun","One phase/table run count","Record status, row count, timing and notes.","Pipeline health."),
("FactEnterpriseRun","One master DAG run","Record duration, status, SLA and events.","Run health.")]
for i,(n,g,a,c) in enumerate(fr,22):
 for col,v in zip("BCDEG",[n,g,"mixed",a,c]):put(s,f"{col}{i}",v)
 ht(s,i,42)
# Dimension details; append styled blocks for remaining dimensions
s=w["Dim.Tables"]
D=[
("DimEnterpriseDate","DateKey","Calendar date","DateKey|date|Stable|Date|Date row","CalendarYear|int|Derived|Year|Calendar year","CalendarQuarter|int|Derived|Year>quarter|Quarter","MonthNumber|int|Derived|Month|Sort key","MonthName|text|Derived|Month|Readable month","YearMonth|text|Derived|Year>month|Sortable month","DayOfMonth|int|Derived|Day|Day number","DayOfWeek|text|Derived|Weekday|Day name","EventDate|date|Derived|Date|Fact date role"),
("DimEnterpriseMedicine","MedicineID","MedicineID","MedicineID|text|Stable|Medicine|Shared product key","GenericName|text|Current|Medicine|Product name","TherapeuticClass|text|Current|Class|Therapeutic group","DiseaseCategory|text|Current|Disease|Disease group","DosageForm / Strength|text|Current|Medicine|Presentation","PackSize|int|Current|Pack|Units per pack","ColdChainFlag|text|Current|Storage|Cold-chain need","Storage limits|numeric|Current|Storage|Allowed temperature/humidity","Cost / prices / SKU / GTIN|mixed|Current|Medicine|Cost, prices and identifiers"),
("DimEnterpriseWarehouse","WarehouseID","WarehouseID","WarehouseID|text|Stable|Warehouse|Shared key","WarehouseName|text|Current|Warehouse|Readable label","City|text|Current|City|Warehouse city","State|text|Current|State|Region","CountryCode|text|Current|Country|Country code","CapacityPacks|numeric|Current|Warehouse|Capacity","ActivityStatus|text|Current|Status|Warehouse status","AvailableInMarts|text|Lineage|Source|Mart presence","Location roll-up|text|Current|Country>state>city|Place hierarchy"),
("DimEnterpriseVehicle","VehicleID","VehicleID","VehicleID|text|Stable|Vehicle|Vehicle key","CarrierName|text|Current|Carrier|Carrier label","TransportMode|text|Current|Mode|Transport type","TemperatureMonitoringRequiredFlag|text|Current|Requirement|Monitoring need","Carrier group|text|Current|Carrier|BI grouping","SourceMart|text|Lineage|Source|Source phase","Change history|n/a|Current only|n/a|No Type 2 history","Vehicle natural key|text|Stable|Vehicle|Source ID kept","Usage|n/a|n/a|n/a|Delivery and telemetry"),
("DimEnterpriseDevice","DeviceID","DeviceID","DeviceID|text|Stable|Device|Sensor ID","WarehouseID|text|Current|Warehouse|Associated warehouse","WarehouseZoneID|text|Current|Zone|Zone ID","DeviceType|text|Current|Type|Device type","Zone hierarchy|text|Current|Warehouse>zone|Grouping","SourceMart|text|Lineage|Source|Source phase","Change history|n/a|Current only|n/a|No Type 2 history","Device natural key|text|Stable|Device|Source ID kept","Usage|n/a|n/a|n/a|Telemetry"),
("DimEnterprisePharmacy","PharmacyID","PharmacyID","PharmacyID|text|Stable|Pharmacy|Pharmacy key","PharmacyName|text|Current|Pharmacy|Readable name","PharmacyType|text|Current|Type|Category","HospitalID|text|Current|Hospital|Linked hospital if present","PharmacyGLN|text|Current|Pharmacy|GLN if supplied","LocationKey|int|Current|Location|Shared place key","Location hierarchy|text|Current|Country>state>city|Geography","Natural key|text|Stable|Pharmacy|Source ID kept","Usage|n/a|n/a|n/a|Sales"),
("DimEnterpriseHospital","HospitalID","HospitalID","HospitalID|text|Stable|Hospital|Hospital key","HospitalName|text|Current|Hospital|Readable name","HospitalType|text|Current|Type|Category","TraumaLevel|text|Current|Trauma|Classification","LicensedBeds / ICUBeds|int|Current|Capacity|Bed counts","BedSizeBand|text|Current|Size|Size group","AverageOccupancyRatePct|numeric|Current|Occupancy|Source occupancy","LocationKey|int|Current|Location|Shared place key","Location hierarchy|text|Current|Country>state>city|Geography"),
("DimEnterpriseLocation","LocationKey","City + State + CountryCode","LocationKey|int|Surrogate|Location|Shared key","City|text|Current|City|City name","State|text|Current|State|Region","CountryCode|text|Current|Country|Country code","Natural location key|composite|Stable|Country>state>city|Combined values","City|text|Current|City|Descriptor","State|text|Current|State|Descriptor","CountryCode|text|Current|Country|Descriptor","Usage|n/a|n/a|n/a|Hospital/pharmacy context"),
("DimEnterpriseSalesProfile","SalesProfileKey","Sales transaction profile","SalesProfileKey|int|Surrogate|Profile|Profile key","SalesChannel|text|Current|Channel|Sales channel","PrescriptionRequiredFlag|text|Current|Prescription|Requirement","CustomerSegment|text|Current|Segment|Customer group","PayerType|text|Current|Payer|Payer group","PaymentMethod|text|Current|Payment|Method","EcommerceDeliveryStatus|text|Current|Delivery|Online order state","PromotionCode|text|Current|Promotion|Code","SaleStatus|text|Current|Status|Transaction status"),
("DimEnterpriseDemandStatus","DemandStatusKey","MedicationRequestStatus + FormularyStatus","DemandStatusKey|int|Surrogate|Status|Status key","MedicationRequestStatus|text|Current|Request|Request state","FormularyStatus|text|Current|Formulary|Formulary state","Request group|text|Current|Request|Status group","Formulary group|text|Current|Formulary|Status group","Natural status pair|composite|Stable|Status|Source pair","SourceMart|text|Lineage|Source|Phase source","Change history|n/a|Current only|n/a|No Type 2 history","Usage|n/a|n/a|n/a|Demand")]
starts=[2,17,32,46,62,77,92,107,122,137]
for idx,(start,d) in enumerate(zip(starts,D)):
 name,key,nat,*attrs=d; new=idx>=5; special=idx==4
 if new:
  for off in range(15):
   for col in range(1,8):
    x,y=s.cell(2+off,col),s.cell(start+off,col)
    if x.has_style:y._style=copy(x._style);y.alignment=copy(x.alignment)
   if s.row_dimensions[2+off].height:s.row_dimensions[start+off].height=s.row_dimensions[2+off].height
  s.merge_cells(start_row=start,start_column=1,end_row=start,end_column=7)
  s.merge_cells(start_row=start+1,start_column=2,end_row=start+1,end_column=7)
  s.merge_cells(start_row=start+2,start_column=2,end_row=start+2,end_column=7)
  for rr in range(start+4,start+13):s.merge_cells(start_row=rr,start_column=3,end_row=rr,end_column=5)
 put(s,f"A{start}",name);put(s,f"B{start+1}",f"Primary / surrogate key: {key}");put(s,f"B{start+2}",f"Natural key: {nat}")
 if special:put(s,f"B{start+3}","Conformed shared dimension")
 h=start+(4 if special else 3); first=h+1
 for col,val in zip("ABCFG",["Attribute","Data type","SCD strategy","Hierarchy","Comments"]):put(s,f"{col}{h}",val)
 for j,a in enumerate(attrs[:9]):
  nm,ty,scd,hier,comment=a.split("|");r=first+j
  for col,val in zip("ABCFG",[nm,ty,scd,hier,comment]):put(s,f"{col}{r}",val)
  ht(s,r,26 if len(comment)>32 else 21)
# Fact constellation summary table
s=w["Fact.Table"]
for cell,val in {"A2":"Enterprise Fact Constellation (13 facts)","A3":"Shared dimensions filter facts; facts stay separate.","B4":"Transactional, event, snapshot, aggregate, simulation and pipeline facts","B5":"Each fact has its own key and grain; see list below.","B6":"SnapshotDate / EventDate / EventTimestampUTC as appropriate","B7":"Keys include MedicineID, WarehouseID, date, shipment, pharmacy, hospital, vehicle and device"}.items():put(s,cell,val)
heads=["S.No","Name","Data.Type","FK (Y/N)","Measure Type (Fully/Semi/Non)","Degenerate (Y/N)","OLTP Source Table","Comments / grain"]
for j,v in enumerate(heads,1):put(s,f"{get_column_letter(j)}8",v)
for i,row in enumerate([
("FactPharmacySales","Transaction","Y","Fully additive","Y","05 pharmacy sales","One sales transaction line."),
("FactHospitalDemand","Transaction","Y","Fully additive","N","06 hospital demand","One demand record; packs."),
("FactInventorySnapshot","Periodic snapshot","Y","Semi-additive","N","04 warehouse","One date + warehouse + medicine."),
("FactBatchExpirySnapshot","Periodic snapshot","Y","Semi-additive","N","04 warehouse","One date + warehouse lot/batch."),
("FactManufacturingOrder","Transaction","Y","Fully additive","Y","02 manufacturing","One order/batch."),
("FactDeliveryLine","Transaction","Y","Fully additive","Y","03 manufacturer delivery","One delivery line."),
("FactTelemetryReading","Event","Y","Readings non-additive; countable","Y","07 IoT","One sensor event."),
("FactHourlyThermalExposure","Hourly aggregate","Y","Mixed","N","07 IoT","One hour + place/product context."),
("FactDeliveryPerformance","Transaction","Y","Fully additive","Y","03 manufacturer delivery","One shipment line with vehicle."),
("FactEnterpriseStockPosition","Simulated projection","Y","Semi-additive","N","Phase marts + demo","One date + warehouse + medicine after demo."),
("FactEnterpriseSimulationEvent","Simulated event","Y","Mixed","Y","Five demo streams","One generated event; SimulationFlag=Y."),
("FactPipelineRun","Pipeline status/count","N","Counts/duration","Y","Airflow and phase exports","One phase + table + count record."),
("FactEnterpriseRun","Workflow run/SLA","N","Duration/count","Y","Master DAG","One enterprise workflow run.")],9):
 if i>16:
  for col in range(1,9):
   x,y=s.cell(16,col),s.cell(i,col)
   if x.has_style:y._style=copy(x._style);y.alignment=copy(x.alignment)
 for j,v in enumerate([i-8,*row],1):put(s,f"{get_column_letter(j)}{i}",v)
 ht(s,i,38)
# Constellation image and three business questions
s=w["Star.Schema"];put(s,"A2","Shared dimensions connect marts; every fact keeps its original business grain.")
pic=P/"docs"/"Enterprise.Fact.Constellation.png"
if pic.exists():
 im=XLImage(str(pic));im.width=850;im.height=538;s.add_image(im,"A5")
qs=[
("Which medicines have high hospital unmet demand while warehouse stock is low?","Compare unmet packs with available packs and risk band by shared medicine and warehouse."),
("Which warehouses need replenishment, and what is their near-expiry value?","Rank suggested packs and stock risk; summarize lot at-risk USD by expiry bucket, product and warehouse."),
("Where do cold-chain breaches and poor deliveries need action?","Compare sensor breach counts with OTIF, shortages and freight by warehouse, carrier, vehicle and time.")]
for r,(q,a) in enumerate(qs,6):put(s,f"M{r}",q);put(s,f"N{r}",a);ht(s,r,74)
# BI planning answers
s=w["BI.Dynamics"]
B={
3:"Warehouse/replenishment teams; hospital and pharmacy planners; manufacturing/delivery coordinators; cold-chain quality staff; managers; data engineers.",
7:"Find products and places where demand, stock, expiry, delivery and temperature risks need action. Show whether refresh worked.",
11:"Where is supply at risk, what is driving it, and what should the team check or replenish first?",
15:"Use common patterns: KPI cards, product/place/time filters, ranked risk bars, trends and detail tables. No external dashboard is claimed as project evidence.",
19:"Facts: sales, hospital demand, inventory, expiry, manufacturing, deliveries, sensor readings, hourly exposure, stock projection, events and pipeline runs. Dimensions: medicine, date, warehouse, vehicle, device, pharmacy, hospital, location, sales profile and demand status.",
23:"Design request: build a simple enterprise view for sales, demand, stock/expiry, cold-chain and delivery. Rules: use supplied fields, keep packs and USD separate, do not join raw facts, label simulation, show definitions and refresh time.",
26:"Use each fact at its own grain. Summarize facts to medicine/warehouse/month before comparing. Shared dimensions filter facts; raw facts are not joined together.",
30:"Net Sales USD; Gross Margin USD; Unfulfilled Demand Packs; Available Packs; Stockout/Reorder Pairs; Suggested Replenishment Packs; Near-Expiry Value USD; FEFO %; Temperature/Humidity Breaches; Affected Shipments; OTIF %; Freight USD; Freight per Pack; Simulation Events; Pipeline Success/SLA.",
33:"Net sales = sum of net sales USD. Unfulfilled demand = sum of packs. Available stock = latest projected packs, labeled simulated as needed. Reorder pairs = count of warehouse-medicine rows in reorder/stockout bands. Expiry value = sum at-risk USD. FEFO = compliant / observed lots. OTIF = calculated OTIF lines / delivery lines. Breaches = count true flags. Freight per pack = freight / shipped packs. Pipeline success = successful runs / all runs.",
36:"Goal: safe availability and delivery. Drivers: demand/unmet packs; stock/reorder; expiry/FEFO; temperature/humidity and OTIF/freight; refresh status and data quality.",
39:"Medicine: name/class/storage limits. Date: year/month/day. Place: warehouse/state/hospital/pharmacy. Delivery: carrier/vehicle. Risk: stock band, expiry bucket, breach, OTIF and SimulationFlag.",
42:"Near-expiry value by 0-30/31-60/61-90 days, affected shipments, freight per pack, freshness and SLA. These help prioritize risk and check if data is current.",
45:"Analytical and operational: compare patterns and support daily replenishment, expiry, excursion and delivery review.",
48:"Monitor health; compare demand/supply; diagnose risks; prioritize action; review cold-chain and delivery; explain refresh or data problems.",
51:"Operational users check at shift start and after a refresh. Demo runs on demand; live frequency depends on Airflow schedule and source availability.",
54:"Check first: stockout/reorder pairs, unfulfilled demand, expiry value and breaches. Act if stock is below need, risk value is high, or a shipment is breached/late/short.",
57:"Clear titles, units, definitions, tooltips, latest refresh time and a note that generated demo events are simulated. Keep USD and packs separate.",
60:"Desktop-first for detailed work; a smaller summary may be adapted for mobile.",
63:"Main view: KPIs, latest refresh, high-risk products/warehouses, demand-vs-stock, expiry, breach and OTIF summaries. Details one click away: lots, sensor events, delivery lines and pipeline logs.",
67:"1 Check demand against stock. 2 Rank reorder/stockout. 3 Review expiry/FEFO. 4 Check breaches and OTIF. 5 Confirm refresh/validation. 6 Filter to product/place/date/carrier and inspect detail.",
70:"Overview: KPI cards and risk summary. Supply & Demand: monthly trend and warehouse comparison. Inventory & Expiry: risk bars, expiry donut and lot table. Cold Chain & Delivery: breach chart, hourly exposure line, OTIF by carrier and shipment table. Pipeline Health: task status, row counts, duration and SLA.",
73:"Date, medicine, warehouse, hospital/pharmacy, carrier/vehicle, risk band, expiry bucket, breach status and SimulationFlag. Show only relevant filters per page.",
76:"Layout: title and latest refresh on top; plum KPI cards below; date/product/place filters left; four visuals in the centre; detail table and simulation note below. Pages cover supply/demand, inventory/expiry, cold-chain/delivery and pipeline health.",
79:"Verify each page answers its question. Select a product/warehouse and inspect its source fact. Compare summaries, never raw fact joins. Confirm demo rows remain marked simulated.",
82:"Most important risk cards first, charts second, details last. Group filters and use consistent titles.",
85:"Plum matches the project theme. Use dark text on pale backgrounds, clear units, whitespace, and red/amber for risk. Never rely on color alone."}
for r,v in B.items():put(s,f"B{r}",v);ht(s,r,max(42,min(98,20+len(v)//78*12)))
s.column_dimensions["B"].width=72;s.column_dimensions["C"].width=18;s.sheet_view.showGridLines=False
for sh in w.worksheets:
 sh.sheet_view.showGridLines=False;sh.sheet_properties.pageSetUpPr.fitToPage=True;sh.page_setup.orientation="landscape";sh.page_setup.fitToWidth=1;sh.page_setup.fitToHeight=0
w.save(O)
print("Saved:",O);print("Template copy:",P/"templates"/"DAWH.BI.Template.xlsx");print("Sheets:",", ".join(w.sheetnames));print("Documented dimensions:",len(D),"; facts:",len(fr),"; diagram:",pic.exists())
copy2(Path(__file__), P/"code"/"fill_da_wh_template.py")

