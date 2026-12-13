-- 1. Temperature and humidity excursion counts by warehouse zone and hour.
SELECT EventHourUTC, WarehouseID, WarehouseZoneID, MedicineID,
       sum(TemperatureExcursionCount) AS TemperatureExcursions,
       sum(HumidityExcursionCount) AS HumidityExcursions,
       max(MaxTemperatureC) AS HighestTemperatureC
FROM FactHourlyThermalExposure
GROUP BY ALL ORDER BY EventHourUTC DESC, TemperatureExcursions DESC;

-- 2. Shipments needing cold-chain investigation.
SELECT ShipmentID, WarehouseID, MedicineID, count(*) AS Readings,
       sum(CASE WHEN TemperatureExcursionFlag THEN 1 ELSE 0 END) AS TempBreaches,
       min(TemperatureC) AS MinTempC, max(TemperatureC) AS MaxTempC
FROM FactTelemetryReading
GROUP BY ALL HAVING TempBreaches > 0 ORDER BY TempBreaches DESC;

-- 3. OTIF and freight by carrier.
SELECT VehicleID AS CarrierID, count(*) AS DeliveryLines,
       sum(CASE WHEN CalculatedOTIFFlag THEN 1 ELSE 0 END) AS OTIFLines,
       round(100.0 * OTIFLines / nullif(DeliveryLines, 0), 2) AS OTIFPct,
       round(sum(FreightCostUSD), 2) AS FreightCostUSD,
       round(sum(FreightCostUSD) / nullif(sum(ShippedQuantityPacks), 0), 4) AS FreightCostPerPackUSD
FROM FactDeliveryPerformance GROUP BY VehicleID ORDER BY OTIFPct;
