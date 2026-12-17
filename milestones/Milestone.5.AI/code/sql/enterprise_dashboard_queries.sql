-- MediSync Phase 4 bonus queries. Facts retain their original row grains.
-- Filter them through conformed dimensions; never join two fact tables directly.

-- 1. Non-multiplying per-medicine summary (aggregate each fact before joining).
WITH stock AS (
  SELECT MedicineID, sum(AvailablePacksAfterSimulation) AvailablePacks,
         sum(SuggestedReplenishmentPacks) SuggestedPacks,
         count(*) FILTER (WHERE InventoryRiskBand IN ('Stockout','Reorder now')) AtRiskPairs
  FROM FactEnterpriseStockPosition GROUP BY MedicineID
), sales AS (
  SELECT MedicineID, sum(NetSalesAmountUSD) NetSalesUSD,
         sum(QuantitySoldPacks) SoldPacks FROM FactPharmacySales GROUP BY MedicineID
), demand AS (
  SELECT MedicineID, sum(UnfulfilledDemandPacks) UnfulfilledPacks,
         sum(RequestedQuantityPacks) RequestedPacks FROM FactHospitalDemand GROUP BY MedicineID
)
SELECT m.MedicineID,m.GenericName,st.AvailablePacks,st.SuggestedPacks,st.AtRiskPairs,
       sa.NetSalesUSD,sa.SoldPacks,de.UnfulfilledPacks,de.RequestedPacks
FROM DimEnterpriseMedicine m
LEFT JOIN stock st USING(MedicineID)
LEFT JOIN sales sa USING(MedicineID)
LEFT JOIN demand de USING(MedicineID)
ORDER BY st.AtRiskPairs DESC NULLS LAST;

-- 2. Expiry financial risk by warehouse and expiry bucket (one row per lot/snapshot).
SELECT w.WarehouseName,e.ExpiryBucket,
       sum(e.FinancialAtRiskValueUSD) AS FinancialAtRiskValueUSD,
       sum(e.AtRiskPacks) AS AtRiskPacks
FROM FactBatchExpirySnapshot e
LEFT JOIN DimEnterpriseWarehouse w USING(WarehouseID)
GROUP BY w.WarehouseName,e.ExpiryBucket
ORDER BY FinancialAtRiskValueUSD DESC;

-- 3. Cold-chain quality at sensor-reading grain.
SELECT w.WarehouseName,m.TherapeuticClass,
       count(*) AS SensorReadings,
       count(*) FILTER (WHERE t.TemperatureExcursionFlag) AS TemperatureBreaches,
       count(*) FILTER (WHERE t.HumidityExcursionFlag) AS HumidityBreaches,
       count(DISTINCT t.ShipmentID) FILTER (WHERE t.TemperatureExcursionFlag OR t.HumidityExcursionFlag) AS AffectedShipments
FROM FactTelemetryReading t
LEFT JOIN DimEnterpriseWarehouse w USING(WarehouseID)
LEFT JOIN DimEnterpriseMedicine m USING(MedicineID)
GROUP BY w.WarehouseName,m.TherapeuticClass
ORDER BY TemperatureBreaches DESC,HumidityBreaches DESC;

-- 4. Delivery service and freight by carrier.
SELECT v.CarrierName,count(*) DeliveryLines,
       avg(CASE WHEN d.CalculatedOTIFFlag THEN 1.0 ELSE 0.0 END)*100 OTIFPct,
       sum(d.FreightCostUSD) FreightCostUSD,
       sum(d.ReceivedQuantityPacks) ReceivedPacks
FROM FactDeliveryPerformance d
LEFT JOIN DimEnterpriseVehicle v USING(VehicleID)
GROUP BY v.CarrierName ORDER BY FreightCostUSD DESC;

-- 5. Simulated live stock movement. Source events remain clearly labeled.
SELECT EventType,WarehouseID,MedicineID,count(*) EventCount,
       sum(QuantityDeltaPacks) NetPackChange,
       sum(AmountUSD) AmountUSD,
       count(*) FILTER (WHERE TemperatureExcursionFlag) TemperatureBreaches
FROM FactEnterpriseSimulationEvent
WHERE SimulationFlag='Y'
GROUP BY EventType,WarehouseID,MedicineID
ORDER BY EventCount DESC;

-- 6. Data-engineering health and SLA trend.
SELECT RunID,PhaseName,TableName,RunStatus,RowCount,StartedAtUTC,FinishedAtUTC,
       CountQuerySeconds
FROM FactPipelineRun ORDER BY StartedAtUTC DESC,PhaseName,TableName;

SELECT RunID,StartedAtUTC,FinishedAtUTC,DurationSeconds,RunStatus,
       SLATargetSeconds,SLAStatus,SimulationEvents,SourceMarts
FROM FactEnterpriseRun ORDER BY StartedAtUTC DESC;
