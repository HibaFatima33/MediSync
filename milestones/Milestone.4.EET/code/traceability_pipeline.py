"""Phase 3 traceability and cold-chain mart builder.

Official IoT CSV rows are ingested unchanged. When the source is unavailable,
the demo generator creates explicitly labeled synthetic telemetry micro-batches.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb

PACKAGE = Path(__file__).resolve().parents[1]
SOURCE = PACKAGE / "data" / "source"
RUNTIME = PACKAGE / "data" / "runtime"
EXPORTS = PACKAGE / "data" / "exports"


def qpath(path: Path) -> str:
    return "'" + str(path.resolve()).replace("'", "''") + "'"


def read_rows(path: Path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        return list(reader), list(reader.fieldnames or [])


def generate_microbatch(rows: int = 100, seed: int | None = None) -> dict:
    """Create a small synthetic IoT batch for demonstration when source isn't supplied."""
    randomizer = random.Random(seed)
    master, _ = read_rows(SOURCE / "01_master_data.csv")
    delivery, _ = read_rows(SOURCE / "03_manufacturer_delivery_data.csv")
    warehouse, _ = read_rows(SOURCE / "04_warehouse_data.csv")
    medicines = {r["MedicineID"]: r for r in master}
    latest_by_wh = {}
    for r in warehouse:
        d = r.get("SnapshotDate", "")
        if d and (r.get("WarehouseID") or r.get("WarehouseGLN")):
            key = r.get("WarehouseID") or r.get("WarehouseGLN")
            if key not in latest_by_wh or d > latest_by_wh[key]["SnapshotDate"]:
                latest_by_wh[key] = r
    shipments = delivery[-min(len(delivery), max(1, rows)):]
    shipment_by_wh = {}
    for r in shipments:
        shipment_by_wh.setdefault(r["DestinationWarehouseID"], []).append(r)
    now = datetime.now(timezone.utc)
    batch_id = f"SIM-{now:%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:6]}"
    output = RUNTIME / "iot_microbatches"
    output.mkdir(parents=True, exist_ok=True)
    path = output / f"{batch_id}.csv"
    fields = ["SensorReadingID", "EventTimestampUTC", "DeviceID", "VehicleID", "WarehouseID", "WarehouseZoneID", "ShipmentID", "MedicineID", "TemperatureC", "HumidityPct", "Latitude", "Longitude", "ShockG", "ThresholdBreachFlag", "SourceSystem", "SimulationFlag", "MicroBatchID"]
    records = []
    for i in range(rows):
        wh = randomizer.choice(list(latest_by_wh.values()))
        warehouse_id = wh.get("WarehouseID") or wh.get("WarehouseGLN")
        med = randomizer.choice(master)
        shipment = randomizer.choice(shipment_by_wh.get(warehouse_id, shipments))
        min_temp = float(med.get("StorageMinTempC") or 2)
        max_temp = float(med.get("StorageMaxTempC") or 8)
        # Most readings stay in range; a minority intentionally exercise alerting.
        excursion = randomizer.random() < 0.08
        temp = randomizer.uniform(max_temp + 0.3, max_temp + 4) if excursion else randomizer.uniform(min_temp, max_temp)
        event_time = now - timedelta(seconds=rows - i)
        records.append({
            "SensorReadingID": f"{batch_id}-{i+1:05d}", "EventTimestampUTC": event_time.isoformat(),
            "DeviceID": f"DEV-{warehouse_id}-01", "VehicleID": shipment.get("CarrierID", ""),
            "WarehouseID": warehouse_id, "WarehouseZoneID": wh.get("StorageZoneID", "UNKNOWN"),
            "ShipmentID": shipment.get("ShipmentID", ""), "MedicineID": med["MedicineID"],
            "TemperatureC": round(temp, 2), "HumidityPct": round(randomizer.uniform(30, 85), 2),
            "Latitude": "", "Longitude": "", "ShockG": round(randomizer.uniform(0, 1.5), 2),
            "ThresholdBreachFlag": "Y" if excursion else "N", "SourceSystem": "SIMULATED_DEMO",
            "SimulationFlag": "Y", "MicroBatchID": batch_id,
        })
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader(); writer.writerows(records)
    manifest_path = RUNTIME / "microbatch_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {"batches": []}
    manifest["batches"].append({"microbatch_id": batch_id, "file": str(path), "rows": rows, "simulation": True, "created_utc": now.isoformat()})
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {"microbatch_id": batch_id, "rows": rows, "file": str(path), "simulation": True}


def build_mart() -> dict:
    RUNTIME.mkdir(parents=True, exist_ok=True)
    db = RUNTIME / "traceability_mart.duckdb"
    con = duckdb.connect(str(db))
    started = time.perf_counter()
    try:
        master = SOURCE / "01_master_data.csv"
        delivery = SOURCE / "03_manufacturer_delivery_data.csv"
        warehouse = SOURCE / "04_warehouse_data.csv"
        for p in (master, delivery, warehouse):
            if not p.exists(): raise FileNotFoundError(p)
        con.execute(f"CREATE OR REPLACE TABLE DimMedicine AS SELECT * FROM read_csv_auto({qpath(master)}, header=true, sample_size=-1)")
        con.execute(f"CREATE OR REPLACE TABLE stg_delivery AS SELECT * FROM read_csv_auto({qpath(delivery)}, header=true, sample_size=-1)")
        con.execute(f"CREATE OR REPLACE TABLE stg_warehouse AS SELECT * FROM read_csv_auto({qpath(warehouse)}, header=true, sample_size=-1)")
        con.execute("""
          CREATE OR REPLACE TABLE DimWarehouse AS
          SELECT DestinationWarehouseID AS WarehouseID,
                 any_value(DestinationWarehouseName) AS WarehouseName,
                 any_value(DestinationCity) AS City, any_value(DestinationState) AS State,
                 any_value(DestinationCountryCode) AS CountryCode
          FROM stg_delivery GROUP BY DestinationWarehouseID
        """)
        con.execute("""
          CREATE OR REPLACE TABLE DimVehicle AS
          SELECT CarrierID AS VehicleID, any_value(CarrierName) AS CarrierName,
                 any_value(TransportMode) AS TransportMode,
                 any_value(TemperatureMonitoringRequiredFlag) AS TemperatureMonitoringRequiredFlag
          FROM stg_delivery GROUP BY CarrierID
        """)
        source_iot = SOURCE / "07_iot_streaming_data.csv"
        microbatches = sorted((RUNTIME / "iot_microbatches").glob("*.csv")) if (RUNTIME / "iot_microbatches").exists() else []
        if source_iot.exists():
            files = [source_iot, *microbatches]
        else:
            files = microbatches
        if not files: raise FileNotFoundError("No IoT data found. Add data/source/07_iot_streaming_data.csv or run generate-microbatch.")
        list_expr = "[" + ",".join(qpath(p) for p in files) + "]"
        con.execute(f"CREATE OR REPLACE TABLE stg_iot AS SELECT * FROM read_csv_auto({list_expr}, header=true, union_by_name=true, sample_size=-1)")
        # DimDevice depends on stg_iot, so create after staging.
        con.execute("""
          CREATE OR REPLACE TABLE DimDevice AS
          SELECT DISTINCT CAST(DeviceID AS VARCHAR) AS DeviceID,
                 CAST(WarehouseID AS VARCHAR) AS WarehouseID,
                 CAST(WarehouseZoneID AS VARCHAR) AS WarehouseZoneID,
                 'Telemetry sensor' AS DeviceType
          FROM stg_iot WHERE DeviceID IS NOT NULL
        """)
        con.execute("""
          CREATE OR REPLACE TABLE FactTelemetryReading AS
          WITH clean AS (
            SELECT CAST(SensorReadingID AS VARCHAR) AS SensorReadingID,
                   TRY_CAST(EventTimestampUTC AS TIMESTAMP) AS EventTimestampUTC,
                   CAST(DeviceID AS VARCHAR) AS DeviceID, CAST(VehicleID AS VARCHAR) AS VehicleID,
                   CAST(WarehouseID AS VARCHAR) AS WarehouseID, CAST(WarehouseZoneID AS VARCHAR) AS WarehouseZoneID,
                   CAST(ShipmentID AS VARCHAR) AS ShipmentID, CAST(MedicineID AS VARCHAR) AS MedicineID,
                   TRY_CAST(TemperatureC AS DOUBLE) AS TemperatureC, TRY_CAST(HumidityPct AS DOUBLE) AS HumidityPct,
                   TRY_CAST(Latitude AS DOUBLE) AS Latitude, TRY_CAST(Longitude AS DOUBLE) AS Longitude,
                   TRY_CAST(ShockG AS DOUBLE) AS ShockG,
                   CAST(ThresholdBreachFlag AS VARCHAR) AS SourceThresholdBreachFlag,
                   coalesce(CAST(SimulationFlag AS VARCHAR), 'N') AS SimulationFlag,
                   CAST(MicroBatchID AS VARCHAR) AS MicroBatchID
            FROM stg_iot
          )
          SELECT c.*, m.StorageMinTempC, m.StorageMaxTempC, m.MaxHumidityPct,
                 CASE WHEN c.TemperatureC < TRY_CAST(m.StorageMinTempC AS DOUBLE)
                            OR c.TemperatureC > TRY_CAST(m.StorageMaxTempC AS DOUBLE)
                      THEN TRUE ELSE FALSE END AS TemperatureExcursionFlag,
                 CASE WHEN c.HumidityPct > TRY_CAST(m.MaxHumidityPct AS DOUBLE) THEN TRUE ELSE FALSE END AS HumidityExcursionFlag,
                 date_trunc('hour', c.EventTimestampUTC) AS EventHourUTC,
                 CASE WHEN c.SensorReadingID IS NULL OR c.EventTimestampUTC IS NULL OR c.DeviceID IS NULL
                        OR c.TemperatureC IS NULL OR c.HumidityPct IS NULL THEN FALSE ELSE TRUE END AS ValidRecordFlag
          FROM clean c LEFT JOIN DimMedicine m USING (MedicineID)
        """)
        con.execute("""
          CREATE OR REPLACE TABLE FactHourlyThermalExposure AS
          SELECT EventHourUTC, WarehouseID, WarehouseZoneID, VehicleID, ShipmentID, MedicineID,
                 count(*) AS ReadingCount, avg(TemperatureC) AS AvgTemperatureC,
                 min(TemperatureC) AS MinTemperatureC, max(TemperatureC) AS MaxTemperatureC,
                 avg(HumidityPct) AS AvgHumidityPct, max(HumidityPct) AS MaxHumidityPct,
                 sum(CASE WHEN TemperatureExcursionFlag THEN 1 ELSE 0 END) AS TemperatureExcursionCount,
                 sum(CASE WHEN HumidityExcursionFlag THEN 1 ELSE 0 END) AS HumidityExcursionCount,
                 max(CASE WHEN TemperatureExcursionFlag OR HumidityExcursionFlag THEN 1 ELSE 0 END) > 0 AS AnyExcursionFlag,
                 max(SimulationFlag) AS SimulationFlag
          FROM FactTelemetryReading WHERE ValidRecordFlag
          GROUP BY ALL
        """)
        con.execute("""
          CREATE OR REPLACE TABLE FactDeliveryPerformance AS
          SELECT ShipmentID, ShipmentLineNumber AS LineNumber, ManufacturingOrderID, ProductionBatchID,
                 MedicineID, DestinationWarehouseID AS WarehouseID, CarrierID AS VehicleID,
                 TRY_CAST(DispatchDate AS DATE) AS DispatchDate,
                 TRY_CAST(PromisedDeliveryDate AS DATE) AS PromisedDeliveryDate,
                 TRY_CAST(ActualDeliveryDate AS DATE) AS ActualDeliveryDate,
                 TRY_CAST(ShippedQuantityPacks AS DOUBLE) AS ShippedQuantityPacks,
                 TRY_CAST(ReceivedQuantityPacks AS DOUBLE) AS ReceivedQuantityPacks,
                 TRY_CAST(FreightCostUSD AS DOUBLE) AS FreightCostUSD,
                 CAST(OTIFFlag AS VARCHAR) AS SourceOTIFFlag,
                 CASE WHEN TRY_CAST(ActualDeliveryDate AS DATE) <= TRY_CAST(PromisedDeliveryDate AS DATE)
                           AND TRY_CAST(ReceivedQuantityPacks AS DOUBLE) >= TRY_CAST(ShippedQuantityPacks AS DOUBLE)
                      THEN TRUE ELSE FALSE END AS CalculatedOTIFFlag
          FROM stg_delivery
        """)
        counts = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ["DimMedicine","DimWarehouse","DimVehicle","DimDevice","FactTelemetryReading","FactHourlyThermalExposure","FactDeliveryPerformance"]}
        latest = con.execute("SELECT max(EventTimestampUTC) FROM FactTelemetryReading").fetchone()[0]
        quality = con.execute("SELECT count(*) FILTER (WHERE NOT ValidRecordFlag), count(*) FILTER (WHERE TemperatureExcursionFlag), count(*) FILTER (WHERE HumidityExcursionFlag), count(*) FILTER (WHERE SimulationFlag='Y') FROM FactTelemetryReading").fetchone()
        summary = {"database": str(db), "tables": counts, "latest_event_utc": str(latest), "invalid_readings": quality[0], "temperature_excursions": quality[1], "humidity_excursions": quality[2], "simulated_readings": quality[3], "build_seconds": round(time.perf_counter()-started, 3)}
        (RUNTIME / "traceability_run_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        return summary
    finally:
        con.close()


def validate() -> dict:
    db = RUNTIME / "traceability_mart.duckdb"
    con = duckdb.connect(str(db), read_only=True)
    try:
        result = {
            "telemetry_rows": con.execute("SELECT count(*) FROM FactTelemetryReading").fetchone()[0],
            "valid_rows": con.execute("SELECT count(*) FROM FactTelemetryReading WHERE ValidRecordFlag").fetchone()[0],
            "temperature_excursions": con.execute("SELECT count(*) FROM FactTelemetryReading WHERE TemperatureExcursionFlag").fetchone()[0],
            "humidity_excursions": con.execute("SELECT count(*) FROM FactTelemetryReading WHERE HumidityExcursionFlag").fetchone()[0],
            "hourly_exposure_rows": con.execute("SELECT count(*) FROM FactHourlyThermalExposure").fetchone()[0],
            "ot_days": con.execute("SELECT count(*) FROM FactDeliveryPerformance WHERE CalculatedOTIFFlag").fetchone()[0],
            "delivery_lines": con.execute("SELECT count(*) FROM FactDeliveryPerformance").fetchone()[0],
            "avg_freight_cost_usd": con.execute("SELECT avg(FreightCostUSD) FROM FactDeliveryPerformance").fetchone()[0],
            "simulated_telemetry_rows": con.execute("SELECT count(*) FROM FactTelemetryReading WHERE SimulationFlag='Y'").fetchone()[0],
        }
        result["calculated_otif_pct"] = 100 * result["ot_days"] / result["delivery_lines"] if result["delivery_lines"] else None
        (RUNTIME / "traceability_validation.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
        return result
    finally: con.close()


def export() -> dict:
    EXPORTS.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(RUNTIME / "traceability_mart.duckdb"), read_only=True)
    try:
        tables = ["DimMedicine","DimWarehouse","DimVehicle","DimDevice","FactTelemetryReading","FactHourlyThermalExposure","FactDeliveryPerformance"]
        counts = {}
        for table in tables:
            target = EXPORTS / f"{table}.csv"
            con.execute(f"COPY {table} TO {qpath(target)} (HEADER, DELIMITER ',')")
            counts[table] = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        return {"export_dir": str(EXPORTS), "rows": counts}
    finally: con.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["generate-microbatch", "build", "validate", "export", "refresh"])
    parser.add_argument("--rows", type=int, default=100)
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    if args.action == "generate-microbatch": result = generate_microbatch(args.rows, args.seed)
    elif args.action == "build": result = build_mart()
    elif args.action == "validate": result = validate()
    elif args.action == "export": result = export()
    else:
        result = {"build": build_mart(), "validation": validate(), "export": export()}
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__": main()
