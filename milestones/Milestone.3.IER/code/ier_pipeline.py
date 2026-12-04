"""Build an inventory, expiry and replenishment mart from the supplied CSVs.

Source data is immutable. Demo refreshes append carry-forward daily snapshots
only when requested; replace that mode with the next real warehouse extract
when operational data becomes available.
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import duckdb


PACKAGE = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = PACKAGE / "data" / "source"
DEFAULT_RUNTIME = PACKAGE / "data" / "runtime"


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, default=str) + "\n", encoding="utf-8")


def sql_path(path: Path) -> str:
    return "'" + str(path.resolve()).replace("'", "''") + "'"


def prepare_snapshot(source_dir: Path, runtime_dir: Path, requested_date: str | None = None) -> dict:
    """Create one clearly-marked demo carry-forward snapshot for refresh demos."""
    warehouse_csv = source_dir / "04_warehouse_data.csv"
    if not warehouse_csv.exists():
        raise FileNotFoundError(f"Missing source file: {warehouse_csv}")
    generated_dir = runtime_dir / "generated_snapshots"
    generated_dir.mkdir(parents=True, exist_ok=True)
    registry_path = generated_dir / "snapshot_registry.json"
    registry = read_json(registry_path, {"last_generated_date": None, "generated": []})

    with warehouse_csv.open("r", newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
        fields = list(reader.fieldnames or [])
    if not rows:
        raise ValueError("Warehouse source has no rows.")
    source_latest = max(date.fromisoformat(row["SnapshotDate"]) for row in rows if row.get("SnapshotDate"))
    registry_date = date.fromisoformat(registry["last_generated_date"]) if registry.get("last_generated_date") else source_latest
    last_generated = max(source_latest, registry_date)
    snapshot_date = date.fromisoformat(requested_date) if requested_date else last_generated + timedelta(days=1)
    if snapshot_date <= last_generated:
        raise ValueError(f"Snapshot date {snapshot_date} must be after the latest generated/source date {last_generated}.")

    latest_rows = [row for row in rows if row.get("SnapshotDate") == source_latest.isoformat()]
    if not latest_rows:
        raise ValueError("Could not find rows for the latest source snapshot date.")
    expiry_field = "BatchExpiryDate"
    for row in latest_rows:
        expiry = date.fromisoformat(row[expiry_field]) if row.get(expiry_field) else None
        days = (expiry - snapshot_date).days if expiry else ""
        row["SnapshotDate"] = snapshot_date.isoformat()
        row["InventorySnapshotID"] = f"DEMO-{snapshot_date:%Y%m%d}-{row['InventorySnapshotID']}"
        row["DaysToExpiry"] = str(days) if days != "" else ""
        row["SnapshotSimulationFlag"] = "Y"
        if days != "" and days < 0:
            row["InventoryStatus"] = "Expired"
            row["NearExpiryFlag"] = "N"
        elif days != "" and days <= 90:
            row["InventoryStatus"] = "Near expiry"
            row["NearExpiryFlag"] = "Y"
        else:
            row["NearExpiryFlag"] = "N"

    if "SnapshotSimulationFlag" not in fields:
        fields.append("SnapshotSimulationFlag")
    output = generated_dir / f"warehouse_snapshot_{snapshot_date.isoformat()}.csv"
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(latest_rows)
    registry["last_generated_date"] = snapshot_date.isoformat()
    registry.setdefault("generated", []).append({
        "snapshot_date": snapshot_date.isoformat(),
        "rows": len(latest_rows),
        "source_base_date": source_latest.isoformat(),
        "method": "carry forward the latest source stock without simulated receipts or shipments",
        "file": output.name,
    })
    write_json(registry_path, registry)
    return registry["generated"][-1]


def build_mart(source_dir: Path, runtime_dir: Path) -> dict:
    runtime_dir.mkdir(parents=True, exist_ok=True)
    db_path = runtime_dir / "ier_mart.duckdb"
    con = duckdb.connect(str(db_path))
    try:
        paths = {name: source_dir / name for name in (
            "01_master_data.csv", "02_manufacturing_data.csv",
            "03_manufacturer_delivery_data.csv", "04_warehouse_data.csv")}
        missing = [str(p) for p in paths.values() if not p.exists()]
        if missing:
            raise FileNotFoundError("Required source file(s) missing: " + ", ".join(missing))
        for table, file in (("stg_medicine", paths["01_master_data.csv"]),
                            ("stg_manufacturing", paths["02_manufacturing_data.csv"]),
                            ("stg_delivery", paths["03_manufacturer_delivery_data.csv"])):
            con.execute(f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM read_csv_auto({sql_path(file)}, header=true, sample_size=-1)")

        warehouse_files = [paths["04_warehouse_data.csv"]]
        warehouse_files.extend(sorted((runtime_dir / "generated_snapshots").glob("warehouse_snapshot_*.csv")))
        source_list = "[" + ",".join(sql_path(p) for p in warehouse_files) + "]"
        con.execute(f"CREATE OR REPLACE TABLE stg_warehouse AS SELECT * FROM read_csv_auto({source_list}, header=true, union_by_name=true, sample_size=-1)")
        warehouse_columns = {row[1] for row in con.execute("PRAGMA table_info('stg_warehouse')").fetchall()}
        if "SnapshotSimulationFlag" not in warehouse_columns:
            con.execute("ALTER TABLE stg_warehouse ADD COLUMN SnapshotSimulationFlag VARCHAR DEFAULT 'N'")
        else:
            con.execute("UPDATE stg_warehouse SET SnapshotSimulationFlag='N' WHERE SnapshotSimulationFlag IS NULL OR SnapshotSimulationFlag=''")

        con.execute("""
        CREATE OR REPLACE TABLE DimMedicine AS
        SELECT MedicineID, InternalSKU, GTIN14, GenericName, FictionalBrandName,
               DiseaseCategory, TherapeuticClass, DosageForm, Strength,
               RouteOfAdministration, PackSize, ControlledMedicineFlag,
               ColdChainFlag, StorageMinTempC, StorageMaxTempC, MaxHumidityPct,
               ShelfLifeMonths, MinimumRemainingShelfLifeDays,
               ManufacturingLeadTimeDays, SafetyStockDays, ReorderReviewCycleDays,
               UnitManufacturingCostUSD, WholesalePriceUSD, ProductStatus
        FROM stg_medicine
        QUALIFY row_number() OVER (PARTITION BY MedicineID ORDER BY EffectiveFromDate DESC)=1
        """)
        con.execute("""
        CREATE OR REPLACE TABLE DimWarehouse AS
        WITH locations AS (
          SELECT DestinationWarehouseID AS WarehouseID,
                 any_value(DestinationWarehouseGLN) AS WarehouseGLN,
                 any_value(DestinationWarehouseName) AS WarehouseName,
                 any_value(DestinationCity) AS City,
                 any_value(DestinationState) AS State,
                 any_value(DestinationCountryCode) AS CountryCode
          FROM stg_delivery GROUP BY DestinationWarehouseID
        ), capacity AS (
          SELECT WarehouseID,
                 max(TRY_CAST(WarehouseTotalCapacityPacks AS DOUBLE)) AS WarehouseCapacityPacks,
                 any_value(WarehouseActivityStatus) AS WarehouseActivityStatus
          FROM stg_warehouse GROUP BY WarehouseID
        )
        SELECT l.WarehouseID, l.WarehouseGLN, l.WarehouseName, l.City,
               l.State, l.CountryCode, c.WarehouseCapacityPacks,
               c.WarehouseActivityStatus
        FROM locations l LEFT JOIN capacity c USING (WarehouseID)
        """)
        con.execute("""
        CREATE OR REPLACE TABLE DimDate AS
        WITH dates AS (
          SELECT TRY_CAST(SnapshotDate AS DATE) AS DateValue FROM stg_warehouse
          UNION SELECT TRY_CAST(OrderDate AS DATE) FROM stg_manufacturing
          UNION SELECT TRY_CAST(ActualDeliveryDate AS DATE) FROM stg_delivery
        )
        SELECT DISTINCT DateValue AS DateKey, year(DateValue) AS CalendarYear,
               quarter(DateValue) AS CalendarQuarter, month(DateValue) AS MonthNumber,
               monthname(DateValue) AS MonthName, day(DateValue) AS DayOfMonth,
               strftime(DateValue, '%Y-%m') AS YearMonth
        FROM dates WHERE DateValue IS NOT NULL
        """)
        con.execute("""
        CREATE OR REPLACE TABLE FactManufacturingOrder AS
        SELECT ManufacturingOrderID, ProductionBatchID, MedicineID, PlantID,
               TRY_CAST(OrderDate AS DATE) AS OrderDate,
               TRY_CAST(BatchReleaseDate AS DATE) AS BatchReleaseDate,
               TRY_CAST(ExpiryDate AS DATE) AS ExpiryDate,
               TRY_CAST(PlannedQuantityPacks AS BIGINT) AS PlannedQuantityPacks,
               TRY_CAST(ActualQuantityPacks AS BIGINT) AS ActualQuantityPacks,
               TRY_CAST(RejectedQuantityPacks AS BIGINT) AS RejectedQuantityPacks,
               TRY_CAST(ReleasedQuantityPacks AS BIGINT) AS ReleasedQuantityPacks,
               TRY_CAST(YieldPct AS DOUBLE) AS YieldPct,
               TRY_CAST(CostPerReleasedPackUSD AS DOUBLE) AS CostPerReleasedPackUSD,
               BatchStatus, QualityTestStatus, DeviationFlag, DeviationCategory
        FROM stg_manufacturing
        """)
        con.execute("""
        CREATE OR REPLACE TABLE FactDeliveryLine AS
        SELECT ShipmentID, ShipmentLineNumber,
               concat(ShipmentID, '-', ShipmentLineNumber) AS DeliveryLineKey,
               ManufacturingOrderID, ProductionBatchID, MedicineID,
               DestinationWarehouseID AS WarehouseID,
               TRY_CAST(DispatchDate AS DATE) AS DispatchDate,
               TRY_CAST(PromisedDeliveryDate AS DATE) AS PromisedDeliveryDate,
               TRY_CAST(ActualDeliveryDate AS DATE) AS ActualDeliveryDate,
               TRY_CAST(ShippedQuantityPacks AS BIGINT) AS ShippedQuantityPacks,
               TRY_CAST(ReceivedQuantityPacks AS BIGINT) AS ReceivedQuantityPacks,
               TRY_CAST(DamagedQuantityPacks AS BIGINT) AS DamagedQuantityPacks,
               TRY_CAST(ShortQuantityPacks AS BIGINT) AS ShortQuantityPacks,
               TRY_CAST(FreightCostUSD AS DOUBLE) AS FreightCostUSD,
               OnTimeDeliveryFlag, InFullDeliveryFlag, OTIFFlag, ShipmentStatus
        FROM stg_delivery
        """)

        con.execute("""
        CREATE OR REPLACE TABLE FactBatchExpirySnapshot AS
        SELECT w.InventorySnapshotID, TRY_CAST(w.SnapshotDate AS DATE) AS SnapshotDate,
               w.WarehouseID, w.MedicineID, w.ProductionBatchID, w.WarehouseLotID,
               TRY_CAST(w.BatchExpiryDate AS DATE) AS BatchExpiryDate,
               date_diff('day', TRY_CAST(w.SnapshotDate AS DATE), TRY_CAST(w.BatchExpiryDate AS DATE)) AS DaysRemainingShelfLife,
               CASE WHEN date_diff('day', TRY_CAST(w.SnapshotDate AS DATE), TRY_CAST(w.BatchExpiryDate AS DATE)) < 0 THEN 'Expired'
                    WHEN date_diff('day', TRY_CAST(w.SnapshotDate AS DATE), TRY_CAST(w.BatchExpiryDate AS DATE)) <= 30 THEN '0-30 days'
                    WHEN date_diff('day', TRY_CAST(w.SnapshotDate AS DATE), TRY_CAST(w.BatchExpiryDate AS DATE)) <= 60 THEN '31-60 days'
                    WHEN date_diff('day', TRY_CAST(w.SnapshotDate AS DATE), TRY_CAST(w.BatchExpiryDate AS DATE)) <= 90 THEN '61-90 days'
                    ELSE 'Over 90 days' END AS ExpiryBucket,
               TRY_CAST(w.ClosingQuantityPacks AS BIGINT) AS ClosingQuantityPacks,
               TRY_CAST(w.AvailableQuantityPacks AS BIGINT) AS AvailableQuantityPacks,
               TRY_CAST(w.ExpiredQuantityPacks AS BIGINT) AS ExpiredQuantityPacks,
               coalesce(TRY_CAST(m.CostPerReleasedPackUSD AS DOUBLE), TRY_CAST(d.UnitManufacturingCostUSD AS DOUBLE)) AS CostPerPackUSD,
               CASE WHEN date_diff('day', TRY_CAST(w.SnapshotDate AS DATE), TRY_CAST(w.BatchExpiryDate AS DATE)) <= 90
                         AND TRY_CAST(w.ClosingQuantityPacks AS BIGINT) > 0
                    THEN TRY_CAST(w.ClosingQuantityPacks AS BIGINT) ELSE 0 END AS AtRiskPacks,
               CASE WHEN date_diff('day', TRY_CAST(w.SnapshotDate AS DATE), TRY_CAST(w.BatchExpiryDate AS DATE)) <= 90
                         AND TRY_CAST(w.ClosingQuantityPacks AS BIGINT) > 0
                    THEN TRY_CAST(w.ClosingQuantityPacks AS DOUBLE) * coalesce(TRY_CAST(m.CostPerReleasedPackUSD AS DOUBLE), TRY_CAST(d.UnitManufacturingCostUSD AS DOUBLE), 0)
                    ELSE 0 END AS FinancialAtRiskValueUSD,
               w.InventoryStatus, w.StockoutFlag, w.NearExpiryFlag, w.FEFOComplianceFlag,
               coalesce(w.SnapshotSimulationFlag, 'N') AS SnapshotSimulationFlag
        FROM stg_warehouse w
        LEFT JOIN FactManufacturingOrder m ON w.ProductionBatchID=m.ProductionBatchID
        LEFT JOIN DimMedicine d ON w.MedicineID=d.MedicineID
        WHERE TRY_CAST(w.SnapshotDate AS DATE) IS NOT NULL
        """)

        con.execute("""
        CREATE OR REPLACE TABLE daily_outbound AS
        SELECT TRY_CAST(SnapshotDate AS DATE) AS SnapshotDate, WarehouseID, MedicineID,
               sum(coalesce(TRY_CAST(ShippedQuantityPacks AS DOUBLE),0)) AS OutboundPacks
        FROM stg_warehouse WHERE TRY_CAST(SnapshotDate AS DATE) IS NOT NULL
        GROUP BY 1,2,3
        """)
        con.execute("""
        CREATE OR REPLACE TABLE rolling_outbound AS
        WITH date_axis AS (
          SELECT unnest(generate_series((SELECT min(SnapshotDate) FROM daily_outbound),
                                        (SELECT max(SnapshotDate) FROM daily_outbound),
                                        INTERVAL 1 DAY))::DATE AS SnapshotDate
        ), pairs AS (SELECT DISTINCT WarehouseID, MedicineID FROM daily_outbound),
        grid AS (SELECT p.WarehouseID, p.MedicineID, d.SnapshotDate FROM pairs p CROSS JOIN date_axis d),
        filled AS (
          SELECT g.SnapshotDate, g.WarehouseID, g.MedicineID,
                 coalesce(o.OutboundPacks,0) AS OutboundPacks
          FROM grid g LEFT JOIN daily_outbound o USING (SnapshotDate, WarehouseID, MedicineID)
        )
        SELECT SnapshotDate, WarehouseID, MedicineID,
               sum(OutboundPacks) OVER (PARTITION BY WarehouseID, MedicineID ORDER BY SnapshotDate
                                         ROWS BETWEEN 29 PRECEDING AND CURRENT ROW)/30.0 AS AvgDailyOutboundPacks30d
        FROM filled
        """)
        con.execute("""
        CREATE OR REPLACE TABLE FactInventorySnapshot AS
        WITH stock AS (
          SELECT TRY_CAST(SnapshotDate AS DATE) AS SnapshotDate, WarehouseID, MedicineID,
                 sum(TRY_CAST(OpeningQuantityPacks AS DOUBLE)) AS OpeningQuantityPacks,
                 sum(TRY_CAST(ReceivedQuantityPacks AS DOUBLE)) AS ReceivedQuantityPacks,
                 sum(TRY_CAST(AvailableQuantityPacks AS DOUBLE)) AS AvailableQuantityPacks,
                 sum(TRY_CAST(ReservedQuantityPacks AS DOUBLE)) AS ReservedQuantityPacks,
                 sum(TRY_CAST(ShippedQuantityPacks AS DOUBLE)) AS ShippedQuantityPacks,
                 sum(TRY_CAST(ClosingQuantityPacks AS DOUBLE)) AS ClosingQuantityPacks,
                 sum(TRY_CAST(DamagedQuantityPacks AS DOUBLE)) AS DamagedQuantityPacks,
                 sum(TRY_CAST(ExpiredQuantityPacks AS DOUBLE)) AS ExpiredQuantityPacks,
                 sum(TRY_CAST(AllocatedBinCapacityPacks AS DOUBLE)) AS AllocatedBinCapacityPacks,
                 max(TRY_CAST(WarehouseTotalCapacityPacks AS DOUBLE)) AS WarehouseTotalCapacityPacks,
                 count(*) AS LotCount,
                 count(*) FILTER (WHERE StockoutFlag='Y') AS StockoutLotCount,
                 count(*) FILTER (WHERE FEFOComplianceFlag IN ('Y','N')) AS FEFOObservedLotCount,
                 count(*) FILTER (WHERE FEFOComplianceFlag='Y') AS FEFOCompliantLotCount,
                 count(*) FILTER (WHERE coalesce(SnapshotSimulationFlag,'N')='Y') AS SimulatedCarryForwardLotCount
          FROM stg_warehouse WHERE TRY_CAST(SnapshotDate AS DATE) IS NOT NULL
          GROUP BY 1,2,3
        ), enriched AS (
          SELECT s.*, coalesce(r.AvgDailyOutboundPacks30d,0) AS AvgDailyOutboundPacks30d,
                 coalesce(TRY_CAST(m.ManufacturingLeadTimeDays AS DOUBLE),0) AS ManufacturingLeadTimeDays,
                 coalesce(TRY_CAST(m.ReorderReviewCycleDays AS DOUBLE),0) AS ReorderReviewCycleDays,
                 coalesce(TRY_CAST(m.SafetyStockDays AS DOUBLE),0) AS SafetyStockDays
          FROM stock s
          LEFT JOIN rolling_outbound r USING (SnapshotDate, WarehouseID, MedicineID)
          LEFT JOIN DimMedicine m USING (MedicineID)
        ), calc AS (
          SELECT *, AvgDailyOutboundPacks30d * SafetyStockDays AS SafetyStockPacks,
                 AvgDailyOutboundPacks30d * (ManufacturingLeadTimeDays + ReorderReviewCycleDays + SafetyStockDays) AS ReorderPointPacks,
                 CASE WHEN AllocatedBinCapacityPacks>0 THEN ClosingQuantityPacks/AllocatedBinCapacityPacks*100 ELSE NULL END AS AllocatedCapacityUtilizationPct,
                 CASE WHEN WarehouseTotalCapacityPacks>0 THEN ClosingQuantityPacks/WarehouseTotalCapacityPacks*100 ELSE NULL END AS WarehouseCapacityUtilizationPct
          FROM enriched
        )
        SELECT *, greatest(0, ReorderPointPacks-AvailableQuantityPacks) AS SuggestedReplenishmentPacks,
               concat(WarehouseID, '|', MedicineID) AS WarehouseMedicineKey,
               CASE WHEN StockoutLotCount>0 THEN 'Stockout'
                    WHEN AvailableQuantityPacks<=ReorderPointPacks THEN 'Reorder now'
                    WHEN AvailableQuantityPacks<=ReorderPointPacks*1.25 THEN 'Watch'
                    ELSE 'Healthy' END AS StockoutRiskBand,
               CASE WHEN AllocatedBinCapacityPacks>0 AND ClosingQuantityPacks>AllocatedBinCapacityPacks THEN TRUE ELSE FALSE END AS OverAllocatedFlag,
               CASE WHEN FEFOObservedLotCount>0 THEN FEFOCompliantLotCount*100.0/FEFOObservedLotCount ELSE NULL END AS FEFOCompliancePct
        FROM calc
        """)

        counts = {}
        for name in ("DimMedicine", "DimWarehouse", "DimDate", "FactManufacturingOrder", "FactDeliveryLine", "FactBatchExpirySnapshot", "FactInventorySnapshot"):
            counts[name] = con.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
        latest = con.execute("SELECT max(SnapshotDate) FROM FactInventorySnapshot").fetchone()[0]
        qa = con.execute("""
          SELECT count(*) FILTER (WHERE MedicineID IS NULL OR WarehouseID IS NULL) AS MissingKeys,
                 count(*) FILTER (WHERE ClosingQuantityPacks IS NULL OR ClosingQuantityPacks<0) AS BadClosingQuantity,
                 count(*) FILTER (WHERE AvailableQuantityPacks IS NULL OR AvailableQuantityPacks<0) AS BadAvailableQuantity,
                 count(*) FILTER (WHERE SnapshotDate IS NULL) AS BadSnapshotDate,
                 count(*) FILTER (WHERE BatchExpiryDate IS NULL) AS MissingExpiryDate
          FROM FactBatchExpirySnapshot
        """).fetchone()
        quality = dict(zip(("missing_keys", "bad_closing_quantity", "bad_available_quantity", "bad_snapshot_date", "missing_expiry_date"), qa))
        summary = {
            "database": str(db_path), "source_files": {k: str(v) for k, v in paths.items()},
            "latest_snapshot_date": str(latest), "table_counts": counts, "quality_counts": quality,
            "snapshot_partitioning": "Parquet Hive folders by SnapshotDate",
        }
        write_json(runtime_dir / "IER_Mart_Run_Summary.json", summary)

        for table in ("FactInventorySnapshot", "FactBatchExpirySnapshot"):
            out_dir = runtime_dir / "parquet" / table
            out_dir.mkdir(parents=True, exist_ok=True)
            # Remove only the generated table partition directory being rebuilt.
            for child in out_dir.iterdir():
                if child.is_dir():
                    import shutil
                    shutil.rmtree(child)
                elif child.is_file():
                    child.unlink()
            con.execute(f"COPY {table} TO {sql_path(out_dir)} (FORMAT PARQUET, PARTITION_BY (SnapshotDate))")
        return summary
    finally:
        con.close()


def validate_mart(runtime_dir: Path) -> dict:
    db_path = runtime_dir / "ier_mart.duckdb"
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        latest = con.execute("SELECT max(SnapshotDate) FROM FactInventorySnapshot").fetchone()[0]
        result = {
            "latest_snapshot_date": str(latest),
            "latest_inventory_rows": con.execute("SELECT count(*) FROM FactInventorySnapshot WHERE SnapshotDate=?", [latest]).fetchone()[0],
            "latest_lot_rows": con.execute("SELECT count(*) FROM FactBatchExpirySnapshot WHERE SnapshotDate=?", [latest]).fetchone()[0],
            "latest_closing_packs": con.execute("SELECT coalesce(sum(ClosingQuantityPacks),0) FROM FactInventorySnapshot WHERE SnapshotDate=?", [latest]).fetchone()[0],
            "latest_available_packs": con.execute("SELECT coalesce(sum(AvailableQuantityPacks),0) FROM FactInventorySnapshot WHERE SnapshotDate=?", [latest]).fetchone()[0],
            "latest_stockout_medicine_warehouse_pairs": con.execute("SELECT count(*) FROM FactInventorySnapshot WHERE SnapshotDate=? AND StockoutRiskBand='Stockout'", [latest]).fetchone()[0],
            "latest_reorder_now_pairs": con.execute("SELECT count(*) FROM FactInventorySnapshot WHERE SnapshotDate=? AND StockoutRiskBand='Reorder now'", [latest]).fetchone()[0],
            "latest_over_allocated_pairs": con.execute("SELECT count(*) FROM FactInventorySnapshot WHERE SnapshotDate=? AND OverAllocatedFlag", [latest]).fetchone()[0],
            "latest_expired_value_usd": con.execute("SELECT coalesce(sum(FinancialAtRiskValueUSD),0) FROM FactBatchExpirySnapshot WHERE SnapshotDate=? AND ExpiryBucket='Expired'", [latest]).fetchone()[0],
            "latest_expiring_90d_value_usd": con.execute("SELECT coalesce(sum(FinancialAtRiskValueUSD),0) FROM FactBatchExpirySnapshot WHERE SnapshotDate=? AND ExpiryBucket IN ('0-30 days','31-60 days','61-90 days')", [latest]).fetchone()[0],
            "latest_fefo_compliance_pct": con.execute("SELECT CASE WHEN sum(FEFOObservedLotCount)=0 THEN NULL ELSE 100.0*sum(FEFOCompliantLotCount)/sum(FEFOObservedLotCount) END FROM FactInventorySnapshot WHERE SnapshotDate=?", [latest]).fetchone()[0],
            "database_snapshot_dates": con.execute("SELECT count(DISTINCT SnapshotDate) FROM FactInventorySnapshot").fetchone()[0],
        }
        write_json(runtime_dir / "IER_Latest_Snapshot_Validation.json", result)
        return result
    finally:
        con.close()


def export_bi_data(runtime_dir: Path, export_dir: Path) -> dict:
    from build_ier_dashboard import build_dashboard, write_workbook_content

    export_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(runtime_dir / "ier_mart.duckdb",), read_only=True)
    try:
        tables = ("DimMedicine", "DimWarehouse", "DimDate", "FactManufacturingOrder", "FactDeliveryLine", "FactInventorySnapshot", "FactBatchExpirySnapshot")
        counts = {}
        for table in tables:
            path = export_dir / f"{table}.csv"
            con.execute(f"COPY {table} TO {sql_path(path)} (HEADER, DELIMITER ',')")
            counts[table] = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        database = runtime_dir / "ier_mart.duckdb"
        dashboard = build_dashboard(database, PACKAGE / "bi_dashboard")
        workbook_content = write_workbook_content(database, runtime_dir, export_dir / "workbook_content.json")
        return {"export_dir": str(export_dir), "exported_rows": counts, "dashboard": str(dashboard), "latest_snapshot_date": workbook_content["latestDate"]}
    finally:
        con.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Build and refresh the IER inventory data mart.")
    parser.add_argument("action", choices=("prepare-snapshot", "build", "validate", "export", "refresh"))
    parser.add_argument("--source-dir", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--runtime-dir", type=Path, default=DEFAULT_RUNTIME)
    parser.add_argument("--export-dir", type=Path, default=PACKAGE / "data" / "exports")
    parser.add_argument("--snapshot-date", help="ISO date for a demo carry-forward snapshot; omitted means next day.")
    parser.add_argument("--demo-carry-forward", action="store_true", help="Create an explicitly simulated snapshot from latest source stock.")
    args = parser.parse_args()
    if args.action == "prepare-snapshot":
        result = prepare_snapshot(args.source_dir, args.runtime_dir, args.snapshot_date)
    elif args.action == "build":
        result = build_mart(args.source_dir, args.runtime_dir)
    elif args.action == "validate":
        result = validate_mart(args.runtime_dir)
    elif args.action == "export":
        result = export_bi_data(args.runtime_dir, args.export_dir)
    else:
        if args.demo_carry_forward:
            generated = prepare_snapshot(args.source_dir, args.runtime_dir, args.snapshot_date)
            print(json.dumps({"prepared_snapshot": generated}, indent=2))
        built = build_mart(args.source_dir, args.runtime_dir)
        validation = validate_mart(args.runtime_dir)
        exports = export_bi_data(args.runtime_dir, args.export_dir)
        result = {"build": built, "validation": validation, "exports": exports}
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
