-- Inventory status and stockout/reorder pressure at a selected snapshot.
SELECT SnapshotDate, WarehouseID, MedicineID, ClosingQuantityPacks,
       AvailableQuantityPacks, ReorderPointPacks, SuggestedReplenishmentPacks,
       StockoutRiskBand, WarehouseCapacityUtilizationPct, OverAllocatedFlag
FROM FactInventorySnapshot
WHERE SnapshotDate = (SELECT max(SnapshotDate) FROM FactInventorySnapshot)
ORDER BY StockoutRiskBand, SuggestedReplenishmentPacks DESC;

-- Near-expiry exposure by warehouse and 30/60/90-day bucket.
SELECT SnapshotDate, WarehouseID, ExpiryBucket,
       sum(AtRiskPacks) AS AtRiskPacks,
       sum(FinancialAtRiskValueUSD) AS FinancialAtRiskValueUSD
FROM FactBatchExpirySnapshot
WHERE SnapshotDate = (SELECT max(SnapshotDate) FROM FactBatchExpirySnapshot)
GROUP BY SnapshotDate, WarehouseID, ExpiryBucket
ORDER BY WarehouseID, ExpiryBucket;

-- FEFO compliance from the source lot-level compliance flags.
SELECT SnapshotDate, WarehouseID,
       sum(FEFOCompliantLotCount) AS FEFOCompliantLots,
       sum(FEFOObservedLotCount) AS FEFOObservedLots,
       100.0 * sum(FEFOCompliantLotCount) / nullif(sum(FEFOObservedLotCount), 0) AS FEFOCompliancePct
FROM FactInventorySnapshot
WHERE SnapshotDate = (SELECT max(SnapshotDate) FROM FactInventorySnapshot)
GROUP BY SnapshotDate, WarehouseID
ORDER BY FEFOCompliancePct;
