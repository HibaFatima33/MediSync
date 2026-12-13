# Phase 3 data assumptions and limits

1. The shared medicine master is the source of allowed storage temperature and humidity limits. A reading is flagged against the selected medicine's limits, not against one global range.
2. The provided delivery file is line-level. OTIF is calculated per line: actual arrival is on or before promised arrival and received packs are at least shipped packs. Source OTIF is retained separately for comparison.
3. IoT readings and hourly summaries remain separate from delivery lines. Join them by shipment/device only for focused analysis; do not sum both fact tables in one raw joined visual.
4. Hourly temperature exposure is a summary, not a continuous measurement of exposure between sensor readings. It does not estimate degree-hours unless a future requirement defines that calculation.
5. The workspace copy lacks the official `07_iot_streaming_data.csv`. Demo micro-batches are synthetic, generated locally and marked `SimulationFlag=Y`; they must not be described as real sensor events.
6. The demo generator links readings to example medicine and warehouse/shipments so visuals can be built. Its GPS values are blank because no trusted route coordinates were available in the provided files.
7. Micro-batches are append-only local CSVs under `data/runtime/iot_microbatches/`. The mart is rebuilt from the source file plus all batch files, so previous readings remain available.

## Expected IoT columns

The adapter expects `SensorReadingID`, `EventTimestampUTC`, `DeviceID`, `VehicleID`, `WarehouseID`, `WarehouseZoneID`, `ShipmentID`, `MedicineID`, `TemperatureC`, `HumidityPct`, `Latitude`, `Longitude`, `ShockG`, and optionally `ThresholdBreachFlag`, `SimulationFlag`, `MicroBatchID`. If the supplied IoT file uses different headers, map them to these names before running the mart. Numeric readings and event times must be parseable.
