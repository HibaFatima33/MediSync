# Build the IER report in Power BI Desktop

## 1. Load the mart tables

Run the pipeline first. In Power BI Desktop, use **Home -> Get data -> Text/CSV**
and import these files from `data/exports/`:

- `DimMedicine.csv`
- `DimWarehouse.csv`
- `DimDate.csv`
- `FactInventorySnapshot.csv`
- `FactBatchExpirySnapshot.csv`
- `FactDeliveryLine.csv`
- `FactManufacturingOrder.csv`

Set date columns to **Date**, pack and amount columns to **Whole number** or
**Decimal number**, and percent measures to **Percentage**. Do not append or
merge the two snapshot facts.

## 2. Create relationships

Create one-to-many, single-direction relationships from each dimension to its
fact table:

| One side | Many side | Active |
| --- | --- | --- |
| `DimMedicine[MedicineID]` | `FactInventorySnapshot[MedicineID]` | Yes |
| `DimMedicine[MedicineID]` | `FactBatchExpirySnapshot[MedicineID]` | Yes |
| `DimMedicine[MedicineID]` | `FactDeliveryLine[MedicineID]` | Yes |
| `DimMedicine[MedicineID]` | `FactManufacturingOrder[MedicineID]` | Yes |
| `DimWarehouse[WarehouseID]` | `FactInventorySnapshot[WarehouseID]` | Yes |
| `DimWarehouse[WarehouseID]` | `FactBatchExpirySnapshot[WarehouseID]` | Yes |
| `DimWarehouse[WarehouseID]` | `FactDeliveryLine[WarehouseID]` | Yes |
| `DimDate[DateKey]` | `FactInventorySnapshot[SnapshotDate]` | Yes |
| `DimDate[DateKey]` | `FactBatchExpirySnapshot[SnapshotDate]` | Yes |

The manufacturing and delivery date columns are separate date roles. Leave them
inactive or create additional role-playing date dimensions if those trends are
needed. Avoid direct fact-to-fact relationships.

## 3. Add measures

Copy measures from `PowerBI.Measures.dax`. Format USD measures as currency and
compliance/capacity measures as percentages. Because inventory is a snapshot,
cards should respond to a **single selected SnapshotDate**. Add a single-select
date slicer, plus Warehouse, Medicine, Therapeutic Class and Cold Chain slicers.

## 4. Suggested report pages

### Inventory Overview

- KPI cards: Available Packs, Stockout Pairs, Reorder Now Pairs, Suggested
  Replenishment Packs, Near Expiry Value, FEFO Compliance.
- Clustered bar: Available Packs versus Reorder Point by warehouse.
- Stacked bar: Healthy / Watch / Reorder now / Stockout pairs by region.
- Detail table: warehouse, medicine, available packs, reorder point, suggested
  replenishment, capacity utilization and risk band.

### Expiry Risk

- KPI cards: expired value, value expiring in 30 days, 60 days and 90 days.
- Matrix: Warehouse and medicine on rows; `ExpiryBucket` on columns; values are
  At Risk Packs and Financial At Risk Value USD.
- Bar chart: financial at-risk value by warehouse and therapeutic class.
- Detail table: batch, expiry date, remaining days, closing packs and risk value.

### FEFO and Replenishment

- Bar chart: FEFO Compliance % by warehouse.
- Table: non-compliant lots and their expiry dates, sorted earliest first.
- Bar chart: Suggested Replenishment Packs by medicine and warehouse.
- Table: recent outbound rate, safety stock days, lead time, review cycle,
  reorder point and available stock.

## 5. Refresh workflow

After an Airflow run succeeds, refresh the imported CSV sources in Power BI
Desktop with **Home -> Refresh**. For the two-refresh demonstration, trigger the
DAG twice with **Create a demo snapshot** enabled, and refresh Power BI after
each run. Show that both new snapshot dates remain selectable.

## Metric meanings and assumptions

- Stockout Risk uses the source stockout flag first, then compares available
  stock with a reorder point based on the trailing 30-calendar-day warehouse
  outbound rate and the medicine's lead-time, review-cycle and safety-stock
  days from the master data.
- Suggested Replenishment Packs are `max(0, reorder point - available packs)`.
- Overstock monitoring uses allocated-bin capacity and warehouse capacity.
  Capacity utilization is not called business overstock when no business target
  is supplied. `OverAllocatedFlag` means closing packs exceed allocated bin
  capacity in the aggregate.
- FEFO Compliance uses the supplied `FEFOComplianceFlag`; it is a measured
  source indicator, not a newly inferred picking sequence.
- Financial At Risk Value uses released batch cost per pack, falling back to
  medicine standard manufacturing cost when batch cost is missing. It values
  expired or soon-to-expire closing stock; it is not revenue or profit.
- `SnapshotSimulationFlag = Y` identifies carry-forward demo rows. They retain
  stock quantities and advance the as-of date so shelf-life aging and snapshot
  retention can be demonstrated without making up receipts or consumption.
