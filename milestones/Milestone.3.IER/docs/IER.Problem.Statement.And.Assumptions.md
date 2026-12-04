# IER problem and metric assumptions

## Problem

The project needs one dated view of warehouse medicine stock, incoming supply,
batch expiry and replenishment pressure. The goal is to help identify stockout
risk, over-allocation, near-expiry exposure, and medicines that may need a
replenishment review.

## Source grain and scope

- Warehouse source: one inventory lot at one warehouse on a snapshot date.
- Inventory fact: one snapshot date + warehouse + medicine after aggregation.
- Expiry fact: one inventory lot at one snapshot date.
- Delivery fact: one shipment line.
- Manufacturing fact: one manufacturing order / batch.
- Shared dimensions: medicine, warehouse and date.

## Assumptions

1. The source `ShippedQuantityPacks` field is used as warehouse outbound volume
   for the recent 30-calendar-day rate. It is a planning proxy, not a forecast.
2. Reorder point packs equal average daily outbound packs for the previous 30
   calendar days multiplied by manufacturing lead time + reorder review cycle
   + safety-stock days from the medicine master.
3. Suggested replenishment is `max(0, reorder point - available packs)`.
4. The source stockout flag takes precedence. Otherwise the calculated stock
   level is labeled Reorder now, Watch (within 25% above reorder point), or
   Healthy.
5. Over-allocation compares closing packs to allocated bin capacity. Warehouse
   capacity utilization is reported separately. No unsupported commercial
   overstock target is invented.
6. FEFO compliance uses the supplied warehouse `FEFOComplianceFlag`. The
   project does not infer the actual pick sequence from this flag.
7. At-risk value is closing quantity times production batch cost per pack. If
   that cost is missing, medicine standard manufacturing cost is used. The
   value is an inventory-cost estimate, not sales revenue or lost profit.
8. `DaysRemainingShelfLife` is recalculated from batch expiry date minus the
   selected snapshot date. Buckets are Expired, 0-30, 31-60, 61-90 and over 90
   days.
9. For a two-refresh demo with static input, the latest source stock is carried
   forward to the next date, and the rows are marked simulated. Quantities do
   not change; only the as-of date and expiry aging change. Replace this demo
   mode with new actual warehouse extracts for operational use.
10. Daily inventory is a snapshot. Never sum stock across dates as if it were
    flow. Choose one snapshot date for on-hand KPI cards.
