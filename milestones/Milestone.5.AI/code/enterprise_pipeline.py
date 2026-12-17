"""Build MediSync's enterprise fact constellation from the three existing marts.

The source marts are opened read-only. Enterprise dimensions use natural
business keys so each phase fact stays at its original grain. Simulated
operational events are stored separately and are always marked as simulated.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb

PACKAGE = Path(__file__).resolve().parents[1]
ROOT = PACKAGE.parents[1]
DEFAULT_SDI_DB = ROOT / "Project.Data.And.Results" / "data" / "sales_demand.duckdb"
DEFAULT_IER_DB = ROOT / "milestones" / "Milestone.3.IER" / "data" / "runtime" / "ier_mart.duckdb"
DEFAULT_EET_DB = ROOT / "milestones" / "Milestone.4.EET" / "data" / "runtime" / "traceability_mart.duckdb"
RUNTIME = PACKAGE / "data" / "runtime"
EXPORTS = PACKAGE / "data" / "exports"
EVENT_FILE = RUNTIME / "simulation_events.csv"

EVENT_FIELDS = [
    "EventID", "EventTimestampUTC", "EventType", "SourceMart", "SourceRecordID",
    "MedicineID", "WarehouseID", "VehicleID", "ShipmentID", "QuantityDeltaPacks",
    "QuantityPacks", "AmountUSD", "TemperatureC", "HumidityPct",
    "TemperatureExcursionFlag", "HumidityExcursionFlag", "SimulationFlag", "SimulationBatchID",
]


def sql_string(value: str | Path) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def json_write(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, default=str) + "\n", encoding="utf-8")


def db_paths(sdi_db: Path = DEFAULT_SDI_DB, ier_db: Path = DEFAULT_IER_DB,
             eet_db: Path = DEFAULT_EET_DB) -> dict[str, Path]:
    return {"sdi": Path(sdi_db), "ier": Path(ier_db), "eet": Path(eet_db)}


def connect_sources(target: Path, paths: dict[str, Path]) -> duckdb.DuckDBPyConnection:
    missing = [str(path) for path in paths.values() if not path.exists()]
    if missing:
        raise FileNotFoundError("Build the three phase marts first. Missing: " + ", ".join(missing))
    target.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(target))
    try:
        for alias, path in paths.items():
            con.execute(f"ATTACH {sql_string(path.resolve())} AS {alias} (READ_ONLY)")
    except Exception:
        con.close()
        raise
    return con


def _create_dimensions(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("""
    CREATE OR REPLACE TABLE DimEnterpriseMedicine AS
    WITH ids AS (
      SELECT MedicineID FROM sdi.DimMedicine WHERE IsCurrent=1
      UNION SELECT MedicineID FROM ier.DimMedicine
      UNION SELECT MedicineID FROM eet.DimMedicine
    ), s AS (SELECT * FROM sdi.DimMedicine WHERE IsCurrent=1),
         i AS (SELECT * FROM ier.DimMedicine), e AS (SELECT * FROM eet.DimMedicine)
    SELECT ids.MedicineID,
      coalesce(e.GenericName,i.GenericName,s.GenericName) AS GenericName,
      coalesce(e.TherapeuticClass,i.TherapeuticClass,s.TherapeuticClass) AS TherapeuticClass,
      coalesce(e.DiseaseCategory,i.DiseaseCategory,s.DiseaseCategory) AS DiseaseCategory,
      coalesce(e.DosageForm,i.DosageForm,s.DosageForm) AS DosageForm,
      coalesce(e.Strength,i.Strength,s.Strength) AS Strength,
      coalesce(e.PackSize,i.PackSize,s.PackSize) AS PackSize,
      coalesce(e.ColdChainFlag,i.ColdChainFlag,s.ColdChainFlag) AS ColdChainFlag,
      coalesce(e.StorageMinTempC,i.StorageMinTempC) AS StorageMinTempC,
      coalesce(e.StorageMaxTempC,i.StorageMaxTempC) AS StorageMaxTempC,
      coalesce(e.MaxHumidityPct,i.MaxHumidityPct) AS MaxHumidityPct,
      coalesce(e.ShelfLifeMonths,i.ShelfLifeMonths,s.ShelfLifeMonths) AS ShelfLifeMonths,
      coalesce(e.UnitManufacturingCostUSD,i.UnitManufacturingCostUSD,s.UnitManufacturingCostUSD) AS UnitManufacturingCostUSD,
      coalesce(e.WholesalePriceUSD,i.WholesalePriceUSD,s.WholesalePriceUSD) AS WholesalePriceUSD,
      coalesce(e.RecommendedRetailPriceUSD,s.RecommendedRetailPriceUSD) AS RecommendedRetailPriceUSD,
      coalesce(e.GTIN14,i.GTIN14,s.GTIN14) AS GTIN14,
      coalesce(e.InternalSKU,i.InternalSKU,s.InternalSKU) AS InternalSKU,
      CASE WHEN e.MedicineID IS NOT NULL THEN 'EET'
           WHEN i.MedicineID IS NOT NULL THEN 'IER' ELSE 'SDI' END AS PreferredAttributeSource
    FROM ids
    LEFT JOIN s USING(MedicineID) LEFT JOIN i USING(MedicineID) LEFT JOIN e USING(MedicineID)
    WHERE ids.MedicineID IS NOT NULL
    """)
    con.execute("""
    CREATE OR REPLACE TABLE DimEnterpriseWarehouse AS
    WITH all_wh AS (
      SELECT CAST(WarehouseID AS VARCHAR) WarehouseID, WarehouseName, City, State, CountryCode,
             WarehouseCapacityPacks, WarehouseActivityStatus, 'IER' SourceMart FROM ier.DimWarehouse
      UNION ALL
      SELECT CAST(WarehouseID AS VARCHAR), WarehouseName, City, State, CountryCode,
             NULL::DOUBLE, NULL::VARCHAR, 'EET' FROM eet.DimWarehouse
    )
    SELECT WarehouseID, any_value(WarehouseName) WarehouseName, any_value(City) City,
           any_value(State) State, any_value(CountryCode) CountryCode,
           max(WarehouseCapacityPacks) WarehouseCapacityPacks,
           any_value(WarehouseActivityStatus) WarehouseActivityStatus,
           string_agg(DISTINCT SourceMart, ', ' ORDER BY SourceMart) AvailableInMarts
    FROM all_wh WHERE WarehouseID IS NOT NULL GROUP BY WarehouseID
    """)
    con.execute("""
    CREATE OR REPLACE TABLE DimEnterpriseVehicle AS
    SELECT VehicleID, CarrierName, TransportMode, TemperatureMonitoringRequiredFlag
    FROM eet.DimVehicle WHERE VehicleID IS NOT NULL
    """)
    con.execute("""
    CREATE OR REPLACE TABLE DimEnterpriseDevice AS
    SELECT DeviceID, WarehouseID, WarehouseZoneID, DeviceType
    FROM eet.DimDevice WHERE DeviceID IS NOT NULL
    """)
    con.execute("""
    CREATE OR REPLACE TABLE DimEnterprisePharmacy AS
    SELECT PharmacyID, PharmacyName, PharmacyType, HospitalID, PharmacyGLN, LocationKey
    FROM sdi.DimPharmacy WHERE IsCurrent=1 AND PharmacyID IS NOT NULL
    """)
    con.execute("""
    CREATE OR REPLACE TABLE DimEnterpriseHospital AS
    SELECT HospitalID, HospitalName, HospitalType, TraumaLevel, LicensedBeds, ICUBeds,
           BedSizeBand, AverageOccupancyRatePct, LocationKey
    FROM sdi.DimHospital WHERE IsCurrent=1 AND HospitalID IS NOT NULL
    """)
    con.execute("""
    CREATE OR REPLACE TABLE DimEnterpriseLocation AS
    SELECT LocationKey, City, State, CountryCode FROM sdi.DimLocation
    """)
    con.execute("""
    CREATE OR REPLACE TABLE DimEnterpriseSalesProfile AS
    SELECT * FROM sdi.DimSalesProfile
    """)
    con.execute("""
    CREATE OR REPLACE TABLE DimEnterpriseDemandStatus AS
    SELECT * FROM sdi.DimDemandStatus
    """)
    con.execute("""
    CREATE OR REPLACE TABLE DimEnterpriseDate AS
    WITH all_dates AS (
      SELECT CAST(FullDate AS DATE) d FROM sdi.DimDate
      UNION ALL SELECT CAST(DateKey AS DATE) FROM ier.DimDate
      UNION ALL SELECT SnapshotDate FROM ier.FactInventorySnapshot
      UNION ALL SELECT SnapshotDate FROM ier.FactBatchExpirySnapshot
      UNION ALL SELECT OrderDate FROM ier.FactManufacturingOrder
      UNION ALL SELECT DispatchDate FROM ier.FactDeliveryLine
      UNION ALL SELECT CAST(EventTimestampUTC AS DATE) FROM eet.FactTelemetryReading
      UNION ALL SELECT CAST(EventHourUTC AS DATE) FROM eet.FactHourlyThermalExposure
      UNION ALL SELECT DispatchDate FROM eet.FactDeliveryPerformance
      UNION ALL SELECT PromisedDeliveryDate FROM eet.FactDeliveryPerformance
      UNION ALL SELECT ActualDeliveryDate FROM eet.FactDeliveryPerformance
    ), bounds AS (SELECT min(d) first_day, greatest(max(d), current_date) last_day FROM all_dates WHERE d IS NOT NULL AND d>DATE '1900-01-01')
    SELECT CAST(d AS DATE) DateKey, year(d) CalendarYear, quarter(d) CalendarQuarter,
           month(d) MonthNumber, strftime(d,'%B') MonthName,
           strftime(d,'%Y-%m') YearMonth, day(d) DayOfMonth, strftime(d,'%A') DayOfWeek
    FROM bounds, generate_series(first_day,last_day,INTERVAL 1 DAY) t(d)
    """)


def _create_facts(con: duckdb.DuckDBPyConnection) -> None:
    # The SDI surrogate keys are translated back to shared natural medicine/date keys.
    con.execute("""
    CREATE OR REPLACE TABLE FactPharmacySales AS
    SELECT f.SalesKey, m.MedicineID, p.PharmacyID, f.SourceWarehouseID WarehouseID,
      sd.FullDate SalesDate, ed.FullDate BatchExpiryDate, f.SalesTransactionID,
      f.PharmacyDeliveryID, f.WarehouseLotID, f.ProductionBatchID,
      f.SalesTimestampUTC, f.QuantitySoldPacks, f.ReturnedQuantityPacks,
      f.GrossSalesAmountUSD, f.DiscountAmountUSD, f.NetSalesAmountUSD, f.SalesTaxUSD,
      f.CostOfGoodsSoldUSD, f.GrossMarginUSD, f.UnitRetailPriceUSD,
      sp.SalesProfileKey, sp.SalesChannel, sp.SaleStatus,
      'SDI' SourceMart, 'NotFlagged' SimulationFlag
    FROM sdi.FactPharmacySales f
    LEFT JOIN sdi.DimMedicine m USING(MedicineKey)
    LEFT JOIN sdi.DimPharmacy p USING(PharmacyKey)
    LEFT JOIN sdi.DimSalesProfile sp USING(SalesProfileKey)
    LEFT JOIN sdi.DimDate sd ON sd.DateKey=f.SalesDateKey
    LEFT JOIN sdi.DimDate ed ON ed.DateKey=f.ExpiryDateKey
    """)
    con.execute("""
    CREATE OR REPLACE TABLE FactHospitalDemand AS
    SELECT f.DemandKey, m.MedicineID, h.HospitalID, h.LocationKey,
      d.FullDate DemandDate, f.HospitalDemandRecordID, ds.MedicationRequestStatus,
      ds.FormularyStatus, f.ForecastDemandPacks, f.RequestedQuantityPacks,
      f.ApprovedQuantityPacks, f.ReceivedQuantityPacks, f.EmergencyRequestQuantityPacks,
      f.DispensedQuantityPacks, f.ConsumedQuantityPacks, f.WastageQuantityPacks,
      f.UnfulfilledDemandPacks, f.EstimatedDiseaseCases, f.DiseaseRelatedAdmissions,
      f.OutpatientEncounters, f.StockoutDays, f.OpeningStockPacks, f.ClosingStockPacks,
      f.ServiceLevelPct, f.AverageLeadTimeDays, f.DemandTrendIndex,
      'SDI' SourceMart, 'NotFlagged' SimulationFlag
    FROM sdi.FactHospitalDemand f
    LEFT JOIN sdi.DimMedicine m USING(MedicineKey)
    LEFT JOIN sdi.DimHospital h USING(HospitalKey)
    LEFT JOIN sdi.DimDemandStatus ds USING(DemandStatusKey)
    LEFT JOIN sdi.DimDate d ON d.DateKey=f.DemandDateKey
    """)
    for table in ("FactInventorySnapshot", "FactBatchExpirySnapshot", "FactDeliveryLine", "FactManufacturingOrder"):
        con.execute(f"CREATE OR REPLACE TABLE {table} AS SELECT *, 'IER' SourceMart FROM ier.{table}")
    con.execute("CREATE OR REPLACE TABLE FactTelemetryReading AS SELECT *, CAST(EventTimestampUTC AS DATE) EventDate, 'EET' SourceMart FROM eet.FactTelemetryReading")
    con.execute("CREATE OR REPLACE TABLE FactHourlyThermalExposure AS SELECT *, CAST(EventHourUTC AS DATE) EventDate, 'EET' SourceMart FROM eet.FactHourlyThermalExposure")
    con.execute("CREATE OR REPLACE TABLE FactDeliveryPerformance AS SELECT *, 'EET' SourceMart FROM eet.FactDeliveryPerformance")


def _read_simulation_events() -> list[dict[str, str]]:
    if not EVENT_FILE.exists():
        return []
    legacy_fields = [field for field in EVENT_FIELDS if field != "HumidityExcursionFlag"]
    with EVENT_FILE.open("r", newline="", encoding="utf-8-sig") as stream:
        reader = csv.reader(stream)
        header = next(reader, [])
        if header not in (EVENT_FIELDS, legacy_fields):
            raise ValueError("Unrecognized simulation CSV header.")
        events = []
        for line_number, row in enumerate(reader, start=2):
            if not row:
                continue
            if len(row) == len(EVENT_FIELDS):
                fields = EVENT_FIELDS
            elif len(row) == len(legacy_fields):
                fields = legacy_fields
            else:
                raise ValueError(f"Invalid simulation CSV row at line {line_number}.")
            event = dict(zip(fields, row))
            event.setdefault("HumidityExcursionFlag", "")
            events.append(event)
        return events


def _normalize_simulation_file() -> None:
    if not EVENT_FILE.exists():
        return
    with EVENT_FILE.open("r", newline="", encoding="utf-8-sig") as stream:
        header = next(csv.reader(stream), [])
    if header == EVENT_FIELDS:
        return
    events = _read_simulation_events()
    temporary = EVENT_FILE.with_suffix(".csv.tmp")
    with temporary.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=EVENT_FIELDS)
        writer.writeheader()
        writer.writerows(events)
    temporary.replace(EVENT_FILE)


def _create_simulation_facts(con: duckdb.DuckDBPyConnection) -> None:
    events = _read_simulation_events()
    if events:
        con.execute("""
          CREATE OR REPLACE TEMP TABLE _simulation_events (
            EventID VARCHAR, EventTimestampUTC VARCHAR, EventType VARCHAR, SourceMart VARCHAR,
            SourceRecordID VARCHAR, MedicineID VARCHAR, WarehouseID VARCHAR, VehicleID VARCHAR,
            ShipmentID VARCHAR, QuantityDeltaPacks DOUBLE, QuantityPacks DOUBLE, AmountUSD DOUBLE,
            TemperatureC DOUBLE, HumidityPct DOUBLE, TemperatureExcursionFlag VARCHAR, HumidityExcursionFlag VARCHAR,
            SimulationFlag VARCHAR, SimulationBatchID VARCHAR)
        """)
        numeric = {"QuantityDeltaPacks", "QuantityPacks", "AmountUSD", "TemperatureC", "HumidityPct"}
        prepared_rows = []
        for row in events:
            prepared_rows.append(tuple(
                (None if row.get(field) in (None, "") else row.get(field)) if field in numeric
                else (None if row.get(field) == "" else row.get(field))
                for field in EVENT_FIELDS
            ))
        con.executemany("INSERT INTO _simulation_events VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", prepared_rows)
        con.execute("""
          CREATE OR REPLACE TABLE FactEnterpriseSimulationEvent AS
          SELECT EventID, try_cast(EventTimestampUTC AS TIMESTAMP) EventTimestampUTC,
            CAST(EventTimestampUTC AS DATE) EventDate, EventType, SourceMart, SourceRecordID,
            MedicineID,WarehouseID,VehicleID,ShipmentID,QuantityDeltaPacks,QuantityPacks,
            AmountUSD,TemperatureC,HumidityPct,
            CASE WHEN TemperatureExcursionFlag='Y' THEN TRUE WHEN TemperatureExcursionFlag='N' THEN FALSE ELSE NULL END TemperatureExcursionFlag,
            CASE WHEN HumidityExcursionFlag='Y' THEN TRUE WHEN HumidityExcursionFlag='N' THEN FALSE ELSE NULL END HumidityExcursionFlag,
            SimulationFlag,SimulationBatchID
          FROM _simulation_events
        """)
    else:
        con.execute("""
          CREATE OR REPLACE TABLE FactEnterpriseSimulationEvent (
            EventID VARCHAR, EventTimestampUTC TIMESTAMP, EventDate DATE, EventType VARCHAR, SourceMart VARCHAR,
            SourceRecordID VARCHAR, MedicineID VARCHAR, WarehouseID VARCHAR, VehicleID VARCHAR,
            ShipmentID VARCHAR, QuantityDeltaPacks DOUBLE, QuantityPacks DOUBLE, AmountUSD DOUBLE,
            TemperatureC DOUBLE, HumidityPct DOUBLE, TemperatureExcursionFlag BOOLEAN, HumidityExcursionFlag BOOLEAN,
            SimulationFlag VARCHAR, SimulationBatchID VARCHAR)
        """)
    con.execute("""
    CREATE OR REPLACE TABLE FactEnterpriseStockPosition AS
    WITH latest AS (
      SELECT * FROM FactInventorySnapshot
      QUALIFY SnapshotDate=max(SnapshotDate) OVER ()
    ), delta AS (
      SELECT MedicineID, WarehouseID,
             sum(try_cast(QuantityDeltaPacks AS DOUBLE)) SimulationNetChangePacks,
             count(*) SimulationEventCount
      FROM FactEnterpriseSimulationEvent
      WHERE SimulationFlag='Y' AND MedicineID IS NOT NULL AND WarehouseID IS NOT NULL
      GROUP BY MedicineID,WarehouseID
    )
    SELECT l.SnapshotDate BaselineSnapshotDate, l.WarehouseID, l.MedicineID,
      l.AvailableQuantityPacks BaselineAvailablePacks,
      coalesce(d.SimulationNetChangePacks,0) SimulationNetChangePacks,
      l.AvailableQuantityPacks+coalesce(d.SimulationNetChangePacks,0) AvailablePacksAfterSimulation,
      l.SafetyStockPacks, l.ReorderPointPacks, l.SuggestedReplenishmentPacks,
      l.StockoutRiskBand BaselineStockoutRiskBand,
      CASE WHEN l.AvailableQuantityPacks+coalesce(d.SimulationNetChangePacks,0)<=0 THEN 'Stockout'
           WHEN l.AvailableQuantityPacks+coalesce(d.SimulationNetChangePacks,0)<coalesce(l.ReorderPointPacks,0) THEN 'Reorder now'
           WHEN l.WarehouseTotalCapacityPacks IS NOT NULL AND l.AvailableQuantityPacks+coalesce(d.SimulationNetChangePacks,0)>l.WarehouseTotalCapacityPacks THEN 'Over capacity'
           ELSE 'Healthy' END InventoryRiskBand,
      l.FEFOCompliancePct, l.WarehouseCapacityUtilizationPct,
      coalesce(d.SimulationEventCount,0) SimulationEventCount,
      CASE WHEN coalesce(d.SimulationEventCount,0)>0 THEN 'Y' ELSE 'N' END SimulationFlag
    FROM latest l LEFT JOIN delta d USING(MedicineID,WarehouseID)
    """)


def _create_observability(con: duckdb.DuckDBPyConnection, run_id: str, started: datetime) -> dict:
    observed = [
        ("Phase 1 SDI", "sdi", "FactPharmacySales"),
        ("Phase 1 SDI", "sdi", "FactHospitalDemand"),
        ("Phase 2 IER", "ier", "FactInventorySnapshot"),
        ("Phase 2 IER", "ier", "FactBatchExpirySnapshot"),
        ("Phase 2 IER", "ier", "FactDeliveryLine"),
        ("Phase 3 EET", "eet", "FactTelemetryReading"),
        ("Phase 3 EET", "eet", "FactHourlyThermalExposure"),
        ("Phase 3 EET", "eet", "FactDeliveryPerformance"),
    ]
    rows = []
    for phase, alias, table in observed:
        query_started = time.perf_counter()
        count = con.execute(f"SELECT count(*) FROM {alias}.{table}").fetchone()[0]
        elapsed = round(time.perf_counter() - query_started, 4)
        rows.append((run_id, phase, table, "Success", count, started, datetime.now(timezone.utc), elapsed, "Read-only mart integration"))
    con.execute("""
    CREATE TABLE IF NOT EXISTS FactPipelineRun (
      RunID VARCHAR, PhaseName VARCHAR, TableName VARCHAR, RunStatus VARCHAR,
      RowCount BIGINT, StartedAtUTC TIMESTAMP, FinishedAtUTC TIMESTAMP,
      CountQuerySeconds DOUBLE, Notes VARCHAR)
    """)
    # A new enterprise refresh replaces its run snapshot while preserving prior run history.
    con.executemany("INSERT INTO FactPipelineRun VALUES (?,?,?,?,?,?,?,?,?)", rows)
    return {"rows_observed": len(rows), "pipeline_counts": {r[2]: r[4] for r in rows}}


def build_mart(sdi_db: Path = DEFAULT_SDI_DB, ier_db: Path = DEFAULT_IER_DB,
               eet_db: Path = DEFAULT_EET_DB, run_id: str | None = None) -> dict:
    run_id = run_id or f"ENT-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:6]}"
    started = datetime.now(timezone.utc)
    db_path = RUNTIME / "enterprise_mart.duckdb"
    con = connect_sources(db_path, db_paths(sdi_db, ier_db, eet_db))
    try:
        _create_dimensions(con)
        _create_facts(con)
        _create_simulation_facts(con)
        monitoring = _create_observability(con, run_id, started)
        con.execute("""
        CREATE TABLE IF NOT EXISTS FactEnterpriseRun (
          RunID VARCHAR, StartedAtUTC TIMESTAMP, FinishedAtUTC TIMESTAMP,
          DurationSeconds DOUBLE, RunStatus VARCHAR, SLATargetSeconds DOUBLE,
          SLAStatus VARCHAR, SimulationEvents BIGINT, SourceMarts VARCHAR)
        """)
        simulation_events = con.execute("SELECT count(*) FROM FactEnterpriseSimulationEvent").fetchone()[0]
        finished = datetime.now(timezone.utc)
        elapsed = round((finished - started).total_seconds(), 4)
        con.execute("INSERT INTO FactEnterpriseRun VALUES (?,?,?,?,?,?,?,?,?)", [
            run_id, started, finished, elapsed, "Success", 2700.0,
            "Within SLA" if elapsed <= 2700 else "Over SLA", simulation_events,
            "Phase 1 SDI, Phase 2 IER, Phase 3 EET",
        ])
        table_names = [r[0] for r in con.execute("SHOW TABLES").fetchall() if r[0].startswith(("DimEnterprise", "Fact"))]
        counts = {name: con.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0] for name in table_names}
        summary = {"run_id": run_id, "database": str(db_path), "started_at_utc": started.isoformat(),
                   "finished_at_utc": finished.isoformat(), "build_seconds": elapsed, "counts": counts,
                   "simulation_events": counts.get("FactEnterpriseSimulationEvent", 0), **monitoring}
        json_write(RUNTIME / "enterprise_run_summary.json", summary)
        return summary
    finally:
        con.close()


def validate_mart(sdi_db: Path = DEFAULT_SDI_DB, ier_db: Path = DEFAULT_IER_DB,
                  eet_db: Path = DEFAULT_EET_DB) -> dict:
    db_path = RUNTIME / "enterprise_mart.duckdb"
    if not db_path.exists():
        raise FileNotFoundError("Enterprise mart has not been built yet.")
    con = connect_sources(db_path, db_paths(sdi_db, ier_db, eet_db))
    try:
        checks = {
            "duplicate_medicine_keys": con.execute("SELECT count(*) FROM (SELECT MedicineID FROM DimEnterpriseMedicine GROUP BY 1 HAVING count(*)>1)").fetchone()[0],
            "duplicate_warehouse_keys": con.execute("SELECT count(*) FROM (SELECT WarehouseID FROM DimEnterpriseWarehouse GROUP BY 1 HAVING count(*)>1)").fetchone()[0],
            "sales_without_medicine": con.execute("SELECT count(*) FROM FactPharmacySales f LEFT JOIN DimEnterpriseMedicine d USING(MedicineID) WHERE f.MedicineID IS NOT NULL AND d.MedicineID IS NULL").fetchone()[0],
            "inventory_without_medicine": con.execute("SELECT count(*) FROM FactInventorySnapshot f LEFT JOIN DimEnterpriseMedicine d USING(MedicineID) WHERE f.MedicineID IS NOT NULL AND d.MedicineID IS NULL").fetchone()[0],
            "inventory_without_warehouse": con.execute("SELECT count(*) FROM FactInventorySnapshot f LEFT JOIN DimEnterpriseWarehouse d USING(WarehouseID) WHERE f.WarehouseID IS NOT NULL AND d.WarehouseID IS NULL").fetchone()[0],
            "simulated_rows_not_marked": con.execute("SELECT count(*) FROM FactEnterpriseSimulationEvent WHERE SimulationFlag IS DISTINCT FROM 'Y'").fetchone()[0],
            "stock_positions": con.execute("SELECT count(*) FROM FactEnterpriseStockPosition").fetchone()[0],
            "pipeline_runs": con.execute("SELECT count(*) FROM FactPipelineRun").fetchone()[0],
            "enterprise_runs": con.execute("SELECT count(*) FROM FactEnterpriseRun").fetchone()[0],
        }
        failed = {k: v for k, v in checks.items() if k not in {"stock_positions", "pipeline_runs", "enterprise_runs"} and v != 0}
        missing_outputs = {k: checks[k] for k in ("stock_positions", "pipeline_runs", "enterprise_runs") if checks[k] <= 0}
        if failed or missing_outputs:
            raise ValueError("Enterprise validation failed: " + json.dumps({**failed, **missing_outputs}))
        result = {"status": "passed", **checks, "validated_at_utc": datetime.now(timezone.utc).isoformat()}
        json_write(RUNTIME / "enterprise_validation.json", result)
        return result
    finally:
        con.close()


def export_tables(sdi_db: Path = DEFAULT_SDI_DB, ier_db: Path = DEFAULT_IER_DB,
                  eet_db: Path = DEFAULT_EET_DB) -> dict:
    db_path = RUNTIME / "enterprise_mart.duckdb"
    if not db_path.exists():
        raise FileNotFoundError("Enterprise mart has not been built yet.")
    EXPORTS.mkdir(parents=True, exist_ok=True)
    con = connect_sources(db_path, db_paths(sdi_db, ier_db, eet_db))
    try:
        tables = sorted(r[0] for r in con.execute("SHOW TABLES").fetchall()
                        if r[0].startswith(("DimEnterprise", "Fact")))
        result = {}
        for name in tables:
            dest = EXPORTS / f"{name}.csv"
            con.execute(f"COPY (SELECT * FROM \"{name}\") TO {sql_string(dest)} (HEADER, DELIMITER ',')")
            result[name] = {"rows": con.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0], "file": str(dest)}
        json_write(RUNTIME / "enterprise_export_summary.json", result)
        return {"export_dir": str(EXPORTS), "tables": result}
    finally:
        con.close()


def _catalog(sdi_db: Path, ier_db: Path, eet_db: Path) -> dict[str, list[dict[str, Any]]]:
    paths = db_paths(sdi_db, ier_db, eet_db)
    con = duckdb.connect(":memory:")
    try:
        for alias, path in paths.items():
            if not path.exists():
                raise FileNotFoundError(f"Missing {alias.upper()} mart: {path}")
            con.execute(f"ATTACH {sql_string(path.resolve())} AS {alias} (READ_ONLY)")
        meds = con.execute("""SELECT MedicineID, any_value(GenericName), any_value(StorageMinTempC),
          any_value(StorageMaxTempC), any_value(MaxHumidityPct), any_value(UnitManufacturingCostUSD)
          FROM (SELECT MedicineID,GenericName,StorageMinTempC,StorageMaxTempC,MaxHumidityPct,UnitManufacturingCostUSD FROM ier.DimMedicine
                UNION ALL SELECT MedicineID,GenericName,StorageMinTempC,StorageMaxTempC,MaxHumidityPct,UnitManufacturingCostUSD FROM eet.DimMedicine)
          GROUP BY MedicineID""").fetchall()
        wh = con.execute("SELECT WarehouseID, any_value(WarehouseName) FROM ier.DimWarehouse GROUP BY WarehouseID").fetchall()
        if not wh:
            wh = con.execute("SELECT WarehouseID, any_value(WarehouseName) FROM eet.DimWarehouse GROUP BY WarehouseID").fetchall()
        vehicles = con.execute("SELECT VehicleID, any_value(CarrierName) FROM eet.DimVehicle GROUP BY VehicleID").fetchall()
        ships = con.execute("SELECT ShipmentID, MedicineID, WarehouseID, VehicleID, ReceivedQuantityPacks FROM eet.FactDeliveryPerformance").fetchall()
        stocks = con.execute("""SELECT WarehouseID, MedicineID, max_by(AvailableQuantityPacks,SnapshotDate), max_by(WarehouseTotalCapacityPacks,SnapshotDate)
          FROM ier.FactInventorySnapshot GROUP BY WarehouseID,MedicineID""").fetchall()
        sales = con.execute("""SELECT f.SalesTransactionID, m.MedicineID, f.SourceWarehouseID,
          f.QuantitySoldPacks, f.NetSalesAmountUSD
          FROM sdi.FactPharmacySales f LEFT JOIN sdi.DimMedicine m USING(MedicineKey)""").fetchall()
        manufacturing = con.execute("SELECT ManufacturingOrderID, ProductionBatchID, MedicineID, ReleasedQuantityPacks, CostPerReleasedPackUSD FROM ier.FactManufacturingOrder").fetchall()
        return {
            "medicines": [dict(zip(["MedicineID", "GenericName", "StorageMinTempC", "StorageMaxTempC", "MaxHumidityPct", "UnitCost"], r)) for r in meds if r[0]],
            "warehouses": [{"WarehouseID": r[0], "WarehouseName": r[1]} for r in wh if r[0]],
            "vehicles": [{"VehicleID": r[0], "CarrierName": r[1]} for r in vehicles if r[0]],
            "shipments": [dict(zip(["ShipmentID", "MedicineID", "WarehouseID", "VehicleID", "ReceivedQuantityPacks"], r)) for r in ships],
            "stocks": [dict(zip(["WarehouseID", "MedicineID", "AvailableQuantityPacks", "CapacityPacks"], r)) for r in stocks],
            "sales": [dict(zip(["SalesTransactionID", "MedicineID", "WarehouseID", "QuantitySoldPacks", "NetSalesAmountUSD"], r)) for r in sales],
            "manufacturing": [dict(zip(["ManufacturingOrderID", "ProductionBatchID", "MedicineID", "ReleasedQuantityPacks", "CostPerReleasedPackUSD"], r)) for r in manufacturing],
        }
    finally:
        con.close()


def simulate_batch(events_per_stream: int = 1, seed: int | None = None,
                   sdi_db: Path = DEFAULT_SDI_DB, ier_db: Path = DEFAULT_IER_DB,
                   eet_db: Path = DEFAULT_EET_DB) -> dict:
    """Generate concurrent, labeled demo events for five supply-chain streams."""
    if isinstance(events_per_stream, bool) or not 1 <= events_per_stream <= 1000:
        raise ValueError("events_per_stream must be between 1 and 1000")
    catalog = _catalog(sdi_db, ier_db, eet_db)
    if not catalog["medicines"] or not catalog["warehouses"]:
        raise ValueError("The enterprise source marts contain no medicine/warehouse rows.")
    now = datetime.now(timezone.utc)
    batch_id = f"SIM-{now:%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:6]}"
    base_seed = seed if seed is not None else random.randrange(1, 2**31)
    lock = threading.Lock()
    output_rows: list[dict[str, Any]] = []

    def worker(event_type: str, stream_index: int) -> list[dict[str, Any]]:
        rng = random.Random(base_seed + stream_index)
        rows: list[dict[str, Any]] = []
        for i in range(events_per_stream):
            med = rng.choice(catalog["medicines"])
            warehouse = rng.choice(catalog["warehouses"])
            vehicle = rng.choice(catalog["vehicles"]) if catalog["vehicles"] else {"VehicleID": ""}
            quantity = rng.randint(5, 200)
            event_time = datetime.now(timezone.utc)
            temp_min = float(med.get("StorageMinTempC") or 2)
            temp_max = float(med.get("StorageMaxTempC") or 8)
            temp = round(rng.uniform(temp_min, temp_max + 3), 2)
            humidity_limit = float(med.get("MaxHumidityPct") or 75)
            humidity = round(rng.uniform(35, min(100, humidity_limit + 15)), 2)
            event_id = f"{batch_id}-{stream_index}-{i+1:05d}"
            source_id = ""
            shipment_id = ""
            delta = 0
            amount = None
            t_exc = ""
            h_exc = ""
            temp_out = None
            humidity_out = None
            src = "Enterprise simulation"
            if event_type == "Manufacturing release":
                sample = rng.choice(catalog["manufacturing"]) if catalog["manufacturing"] else {}
                source_id = sample.get("ManufacturingOrderID", "")
                delta = quantity
                amount = round(quantity * float(med.get("UnitCost") or 0), 2)
                src = "IER"
            elif event_type == "Shipment receipt":
                sample = rng.choice(catalog["shipments"]) if catalog["shipments"] else {}
                source_id = sample.get("ShipmentID", "")
                shipment_id = f"SIM-SHIP-{batch_id}-{i+1}"
                warehouse["WarehouseID"] = sample.get("WarehouseID") or warehouse["WarehouseID"]
                vehicle["VehicleID"] = sample.get("VehicleID") or vehicle["VehicleID"]
                delta = quantity
                src = "IER/EET"
            elif event_type == "Warehouse snapshot":
                sample = rng.choice(catalog["stocks"]) if catalog["stocks"] else {}
                source_id = f"{sample.get('WarehouseID','')}/{sample.get('MedicineID','')}"
                warehouse["WarehouseID"] = sample.get("WarehouseID") or warehouse["WarehouseID"]
                med["MedicineID"] = sample.get("MedicineID") or med["MedicineID"]
                quantity = max(0, int(float(sample.get("AvailableQuantityPacks") or 0) + rng.randint(-30, 30)))
                src = "IER"
            elif event_type == "Sales transaction":
                sample = rng.choice(catalog["sales"]) if catalog["sales"] else {}
                source_id = sample.get("SalesTransactionID", "")
                warehouse["WarehouseID"] = sample.get("WarehouseID") or warehouse["WarehouseID"]
                med["MedicineID"] = sample.get("MedicineID") or med["MedicineID"]
                quantity = int(sample.get("QuantitySoldPacks") or quantity)
                delta = -quantity
                amount = float(sample.get("NetSalesAmountUSD") or 0)
                src = "SDI"
            else:  # sensor event
                temp_out = temp < temp_min or temp > temp_max
                t_exc = "Y" if temp_out else "N"
                h_exc = "Y" if humidity > humidity_limit else "N"
                source_id = f"SIM-SENSOR-{event_id}"
                src = "EET"
            rows.append({
                "EventID": event_id, "EventTimestampUTC": event_time.isoformat(),
                "EventType": event_type, "SourceMart": src, "SourceRecordID": source_id,
                "MedicineID": med["MedicineID"], "WarehouseID": warehouse["WarehouseID"],
                "VehicleID": vehicle.get("VehicleID", ""), "ShipmentID": shipment_id,
                "QuantityDeltaPacks": delta, "QuantityPacks": quantity, "AmountUSD": amount,
                "TemperatureC": temp if event_type == "IoT reading" else None,
                "HumidityPct": humidity if event_type == "IoT reading" else None,
                "TemperatureExcursionFlag": t_exc if event_type == "IoT reading" else "",
                "HumidityExcursionFlag": h_exc if event_type == "IoT reading" else "",
                "SimulationFlag": "Y", "SimulationBatchID": batch_id,
            })
        return rows

    event_types = ["Manufacturing release", "Shipment receipt", "Warehouse snapshot", "Sales transaction", "IoT reading"]
    with ThreadPoolExecutor(max_workers=len(event_types), thread_name_prefix="medisync-sim") as pool:
        futures = [pool.submit(worker, name, idx) for idx, name in enumerate(event_types)]
        for future in futures:
            output_rows.extend(future.result())
    RUNTIME.mkdir(parents=True, exist_ok=True)
    with lock:
        _normalize_simulation_file()
        new_file = not EVENT_FILE.exists()
        with EVENT_FILE.open("a", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=EVENT_FIELDS)
            if new_file:
                writer.writeheader()
            writer.writerows(output_rows)
    return {"batch_id": batch_id, "events": len(output_rows), "per_stream": events_per_stream,
            "threads": len(event_types), "simulation": True, "file": str(EVENT_FILE)}


def run_all(sdi_db: Path = DEFAULT_SDI_DB, ier_db: Path = DEFAULT_IER_DB,
            eet_db: Path = DEFAULT_EET_DB, simulate: bool = False,
            events_per_stream: int = 1) -> dict:
    sim = simulate_batch(events_per_stream, sdi_db=sdi_db, ier_db=ier_db, eet_db=eet_db) if simulate else None
    build = build_mart(sdi_db, ier_db, eet_db)
    validation = validate_mart(sdi_db, ier_db, eet_db)
    export = export_tables(sdi_db, ier_db, eet_db)
    return {"simulation": sim, "build": build, "validation": validation, "export": export}


def main() -> None:
    parser = argparse.ArgumentParser(description="Enterprise MediSync constellation pipeline")
    parser.add_argument("action", choices=["build", "validate", "export", "refresh", "simulate"])
    parser.add_argument("--sdi-db", type=Path, default=DEFAULT_SDI_DB)
    parser.add_argument("--ier-db", type=Path, default=DEFAULT_IER_DB)
    parser.add_argument("--eet-db", type=Path, default=DEFAULT_EET_DB)
    parser.add_argument("--events-per-stream", type=int, default=1)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--continuous", action="store_true", help="Keep generating five-stream demo events continuously")
    parser.add_argument("--interval-seconds", type=float, default=5.0)
    parser.add_argument("--duration-seconds", type=int, default=0, help="Stop continuous simulation after this duration; 0 runs until Ctrl+C")
    args = parser.parse_args()
    paths = {"sdi_db": args.sdi_db, "ier_db": args.ier_db, "eet_db": args.eet_db}
    if args.action == "simulate":
        if not args.continuous:
            result = simulate_batch(args.events_per_stream, args.seed, **paths)
        else:
            stop_at = time.monotonic() + args.duration_seconds if args.duration_seconds > 0 else None
            runs = []
            try:
                while stop_at is None or time.monotonic() < stop_at:
                    runs.append(simulate_batch(args.events_per_stream, args.seed, **paths))
                    time.sleep(max(0.25, args.interval_seconds))
            except KeyboardInterrupt:
                pass
            result = {"batches": len(runs), "events": sum(r["events"] for r in runs), "simulation": True}
    elif args.action == "build": result = build_mart(**paths)
    elif args.action == "validate": result = validate_mart(**paths)
    elif args.action == "export": result = export_tables(**paths)
    else: result = run_all(**paths, simulate=True, events_per_stream=args.events_per_stream)
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
