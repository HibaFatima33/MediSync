"""Build an offline interactive IER dashboard from the DuckDB mart."""
from __future__ import annotations

import json
from pathlib import Path

import duckdb


def _records(con, query: str) -> list[dict]:
    cur = con.execute(query)
    names = [d[0] for d in cur.description]
    rows = []
    for record in cur.fetchall():
        item = {}
        for key, value in zip(names, record):
            if hasattr(value, "isoformat"):
                value = value.isoformat()
            elif value is not None and not isinstance(value, (str, int, float, bool)):
                value = float(value)
            item[key] = value
        rows.append(item)
    return rows


def build_dashboard(database: Path, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(database), read_only=True)
    try:
        inventory = _records(con, """
          SELECT f.SnapshotDate, f.WarehouseID, w.WarehouseName, w.State,
                 f.MedicineID, m.GenericName, m.TherapeuticClass, m.ColdChainFlag,
                 f.ClosingQuantityPacks, f.AvailableQuantityPacks, f.ReorderPointPacks,
                 f.SuggestedReplenishmentPacks, f.StockoutRiskBand,
                 f.AllocatedCapacityUtilizationPct, f.WarehouseCapacityUtilizationPct,
                 f.OverAllocatedFlag, f.FEFOCompliantLotCount, f.FEFOObservedLotCount,
                 f.SimulatedCarryForwardLotCount, w.WarehouseCapacityPacks
          FROM FactInventorySnapshot f
          LEFT JOIN DimMedicine m USING (MedicineID)
          LEFT JOIN DimWarehouse w USING (WarehouseID)
          WHERE f.SnapshotDate IN (SELECT DISTINCT SnapshotDate FROM FactInventorySnapshot ORDER BY SnapshotDate DESC LIMIT 14)
        """)
        expiry = _records(con, """
          SELECT f.SnapshotDate, f.WarehouseID, w.WarehouseName, w.State,
                 f.MedicineID, m.GenericName, m.TherapeuticClass, m.ColdChainFlag,
                 f.ProductionBatchID, f.WarehouseLotID, f.BatchExpiryDate,
                 f.DaysRemainingShelfLife, f.ExpiryBucket, f.ClosingQuantityPacks,
                 f.AtRiskPacks, f.CostPerPackUSD, f.FinancialAtRiskValueUSD,
                 f.FEFOComplianceFlag, f.SnapshotSimulationFlag
          FROM FactBatchExpirySnapshot f
          LEFT JOIN DimMedicine m USING (MedicineID)
          LEFT JOIN DimWarehouse w USING (WarehouseID)
          WHERE f.SnapshotDate IN (SELECT DISTINCT SnapshotDate FROM FactBatchExpirySnapshot ORDER BY SnapshotDate DESC LIMIT 14)
        """)
        dates = [r[0] for r in con.execute("SELECT DISTINCT SnapshotDate FROM FactInventorySnapshot ORDER BY SnapshotDate DESC LIMIT 14").fetchall()][::-1]
        medicines = _records(con, "SELECT DISTINCT MedicineID, GenericName, TherapeuticClass FROM DimMedicine ORDER BY GenericName")
        warehouses = _records(con, "SELECT WarehouseID, WarehouseName, State, WarehouseCapacityPacks FROM DimWarehouse ORDER BY WarehouseName")
        source_range = con.execute("SELECT min(SnapshotDate), max(SnapshotDate) FROM stg_warehouse").fetchone()
    finally:
        con.close()

    data = {
        "snapshotDates": [str(d) for d in dates],
        "medicines": medicines,
        "warehouses": warehouses,
        "inventory": inventory,
        "expiry": expiry,
        "sourceSnapshotRange": [str(source_range[0]), str(source_range[1])],
    }
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>IER | Inventory, Expiry & Replenishment</title>
<style>
:root{--navy:#13283f;--teal:#147d80;--mint:#dff3ef;--ink:#203145;--muted:#66788a;--line:#dce5ea;--paper:#f4f7f8;--white:#fff;--amber:#e9a23b;--coral:#d86b59;--green:#3c8d72;--blue:#527da6;--shadow:0 8px 24px rgba(19,40,63,.07)}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:14px/1.45 Segoe UI,Arial,sans-serif}header{background:var(--navy);color:white;padding:24px clamp(18px,4vw,56px);display:flex;justify-content:space-between;gap:20px;align-items:center}h1{font-size:24px;margin:0 0 4px;letter-spacing:.1px}header p{margin:0;color:#c9d7e2}.brand{font-size:12px;text-transform:uppercase;letter-spacing:1.8px;color:#8ed6ca;font-weight:700}.stamp{border:1px solid #547088;border-radius:10px;padding:10px 14px;color:#e1edf4;min-width:190px}.wrap{max-width:1500px;margin:auto;padding:22px clamp(14px,3vw,42px) 40px}.filters{display:grid;grid-template-columns:repeat(4,minmax(150px,1fr));gap:12px;background:#fff;border:1px solid var(--line);border-radius:14px;padding:15px;box-shadow:var(--shadow);margin-bottom:16px}.filter label{display:block;font-size:11px;text-transform:uppercase;letter-spacing:.7px;color:var(--muted);margin:0 0 6px;font-weight:700}.filter select{width:100%;padding:10px 12px;border:1px solid #cfdbe2;border-radius:8px;background:#fff;color:var(--ink);font-size:13px}.notice{padding:10px 13px;margin:0 0 16px;background:#fff7e8;border:1px solid #f0d5a7;border-radius:10px;color:#71501b}.cards{display:grid;grid-template-columns:repeat(6,minmax(130px,1fr));gap:12px;margin-bottom:16px}.card,.panel{background:var(--white);border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow)}.card{padding:14px 16px;min-height:100px}.card .label{font-size:11px;color:var(--muted);font-weight:700;text-transform:uppercase;letter-spacing:.55px}.card .value{font-size:25px;line-height:1.15;font-weight:700;margin:10px 0 4px;color:var(--navy)}.card .sub{font-size:11px;color:var(--muted)}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.panel{padding:16px 18px;min-height:300px}.panel h2{font-size:15px;margin:0 0 3px;color:var(--navy)}.panel .hint{font-size:11px;color:var(--muted);margin:0 0 12px}.chart{width:100%;height:230px;display:block}.axis{stroke:#dbe4e9;stroke-width:1}.bar{fill:var(--teal)}.bar2{fill:var(--amber)}.line{fill:none;stroke:var(--teal);stroke-width:3}.tablepanel{grid-column:1/-1;overflow:hidden}.tablewrap{overflow:auto;max-height:330px}table{width:100%;border-collapse:collapse;font-size:12px}th{position:sticky;top:0;background:#eef4f6;color:#476071;text-align:left;font-size:10px;text-transform:uppercase;letter-spacing:.5px;padding:9px;border-bottom:1px solid var(--line)}td{padding:9px;border-bottom:1px solid #edf1f3;white-space:nowrap}.pill{display:inline-block;border-radius:30px;padding:3px 8px;font-size:10px;font-weight:700;background:#e8f3ee;color:#24634c}.pill.warn{background:#fff0db;color:#81520f}.pill.bad{background:#fde9e5;color:#963d31}.empty{color:var(--muted);padding:24px;text-align:center}.legend{display:flex;gap:12px;flex-wrap:wrap;color:var(--muted);font-size:11px;margin:8px 0}.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:5px;background:var(--teal)}.dot.amber{background:var(--amber)}footer{padding-top:16px;color:var(--muted);font-size:11px;text-align:center}@media(max-width:1050px){.cards{grid-template-columns:repeat(3,1fr)}}@media(max-width:700px){header{align-items:flex-start;flex-direction:column}.filters{grid-template-columns:repeat(2,1fr)}.grid{grid-template-columns:1fr}.tablepanel{grid-column:auto}.cards{grid-template-columns:repeat(2,1fr)}}
</style></head><body>
<header><div><div class="brand">MediSync | Phase 2</div><h1>Inventory, Expiry &amp; Replenishment</h1><p>See what is available, what may run low, and which batches need attention.</p></div><div class="stamp">Selected snapshot<br><strong id="stampDate">-</strong></div></header>
<main class="wrap">
<section class="filters">
 <div class="filter"><label for="dateFilter">Snapshot date</label><select id="dateFilter"></select></div>
 <div class="filter"><label for="warehouseFilter">Warehouse</label><select id="warehouseFilter"><option value="">All warehouses</option></select></div>
 <div class="filter"><label for="medicineFilter">Medicine</label><select id="medicineFilter"><option value="">All medicines</option></select></div>
 <div class="filter"><label for="classFilter">Therapeutic class</label><select id="classFilter"><option value="">All classes</option></select></div>
</section>
<div class="notice" id="simNotice" hidden>Demo carry-forward snapshot: stock quantities were carried forward from the last source date. Expiry days were recalculated; no receipts or shipments were invented.</div>
<section class="cards" id="cards"></section>
<section class="grid">
 <article class="panel"><h2>Available stock vs. reorder point</h2><p class="hint">Packs by warehouse. A reorder point includes recent outbound rate, lead time, review cycle and safety stock.</p><div id="stockChart"></div><div class="legend"><span><i class="dot"></i>Available packs</span><span><i class="dot amber"></i>Reorder point</span></div></article>
 <article class="panel"><h2>Expiry exposure by window</h2><p class="hint">Closing packs valued at batch manufacturing cost when expiry is within 90 days or already passed.</p><div id="expiryChart"></div></article>
 <article class="panel"><h2>FEFO compliance by warehouse</h2><p class="hint">Uses the compliance flags supplied in the warehouse snapshot.</p><div id="fefoChart"></div></article>
 <article class="panel"><h2>Inventory risk mix</h2><p class="hint">Medicine and warehouse pairs categorized by source stockout flag and calculated reorder point.</p><div id="riskChart"></div></article>
 <article class="panel tablepanel"><h2>Replenishment actions</h2><p class="hint">Prioritize stockout and reorder-now pairs with the largest suggested pack quantity.</p><div class="tablewrap"><table><thead><tr><th>Warehouse</th><th>Medicine</th><th>Available</th><th>Reorder point</th><th>Suggested packs</th><th>Risk</th></tr></thead><tbody id="replenishmentRows"></tbody></table></div></article>
 <article class="panel tablepanel"><h2>Batch expiry detail</h2><p class="hint">Inspect expiry date, remaining shelf life and inventory value by lot.</p><div class="tablewrap"><table><thead><tr><th>Warehouse</th><th>Medicine</th><th>Batch</th><th>Expiry date</th><th>Days left</th><th>Closing packs</th><th>At-risk value</th><th>Bucket</th></tr></thead><tbody id="expiryRows"></tbody></table></div></article>
</section>
<footer>Source warehouse snapshots: <span id="sourceRange"></span>. Use a single snapshot date when interpreting on-hand inventory.</footer>
</main>
<script>
const DATA=__DATA__;
const $=id=>document.getElementById(id), fmt=n=>new Intl.NumberFormat('en-US',{maximumFractionDigits:0}).format(Number(n)||0), usd=n=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0}).format(Number(n)||0), pct=n=>n==null?'—':(Number(n)||0).toFixed(1)+'%';
function fill(id,items,label,key,value){const e=$(id);for(const it of items){const o=document.createElement('option');o.value=it[key];o.textContent=it[label];e.appendChild(o)}}
fill('warehouseFilter',DATA.warehouses,'WarehouseName','WarehouseID');fill('medicineFilter',DATA.medicines,'GenericName','MedicineID');
const classes=[...new Set(DATA.medicines.map(x=>x.TherapeuticClass).filter(Boolean))].sort();for(const c of classes){const o=document.createElement('option');o.value=c;o.textContent=c;$('classFilter').appendChild(o)}
for(const d of DATA.snapshotDates){const o=document.createElement('option');o.value=d;o.textContent=d;$('dateFilter').appendChild(o)}$('dateFilter').value=DATA.snapshotDates.at(-1)||'';$('sourceRange').textContent=DATA.sourceSnapshotRange.join(' to ');
function filterData(rows){const d=$('dateFilter').value,w=$('warehouseFilter').value,m=$('medicineFilter').value,c=$('classFilter').value;return rows.filter(x=>x.SnapshotDate===d&&(!w||x.WarehouseID===w)&&(!m||x.MedicineID===m)&&(!c||x.TherapeuticClass===c))}
function sum(a,k){return a.reduce((s,x)=>s+(Number(x[k])||0),0)}function group(a,k){const m=new Map();for(const x of a){const key=x[k]||'Unknown';if(!m.has(key))m.set(key,[]);m.get(key).push(x)}return m}
function cards(inv,exp){const fefoN=sum(inv,'FEFOObservedLotCount'),fefoY=sum(inv,'FEFOCompliantLotCount');const near=sum(exp.filter(x=>['0-30 days','31-60 days','61-90 days','Expired'].includes(x.ExpiryBucket)),'FinancialAtRiskValueUSD');const expired=sum(exp.filter(x=>x.ExpiryBucket==='Expired'),'FinancialAtRiskValueUSD');const stockouts=new Set(inv.filter(x=>x.StockoutRiskBand==='Stockout').map(x=>x.WarehouseID+'|'+x.MedicineID)).size;const reorder=new Set(inv.filter(x=>x.StockoutRiskBand==='Reorder now').map(x=>x.WarehouseID+'|'+x.MedicineID)).size;const arr=[['Available packs',fmt(sum(inv,'AvailableQuantityPacks')),'Current selected snapshot'],['Stockout pairs',fmt(stockouts),'Warehouse and medicine combinations'],['Reorder now',fmt(reorder),'At or below calculated reorder point'],['Suggested replenishment',fmt(sum(inv,'SuggestedReplenishmentPacks')),'Packs to reach the reorder point'],['Expiry risk value',usd(near),'Expired + batches expiring within 90 days'],['FEFO compliance',pct(fefoN?100*fefoY/fefoN:null),`${fmt(fefoY)} of ${fmt(fefoN)} flagged lots compliant`]];$('cards').innerHTML=arr.map((x,i)=>`<article class="card"><div class="label">${x[0]}</div><div class="value">${x[1]}</div><div class="sub">${x[2]}</div></article>`).join('');$('simNotice').hidden=!inv.some(x=>Number(x.SimulatedCarryForwardLotCount)>0)||!exp.some(x=>x.SnapshotSimulationFlag==='Y');$('stampDate').textContent=$('dateFilter').value||'No snapshot';}
function svgBars(target,rows,labelKey,aKey,bKey,format=fmt){if(!rows.length){$(target).innerHTML='<div class="empty">No records match these filters.</div>';return}const w=700,h=230,left=180,top=10,right=38,bottom=22,rowH=Math.min(30,(h-top-bottom)/rows.length),max=Math.max(1,...rows.flatMap(x=>[Number(x[aKey])||0,Number(x[bKey])||0]));let s=`<svg class="chart" viewBox="0 0 ${w} ${h}" role="img">`;rows.slice(0,7).forEach((r,i)=>{const y=top+i*rowH,lab=String(r[labelKey]||'').slice(0,24),wa=(w-left-right)*(Number(r[aKey])||0)/max,wb=(w-left-right)*(Number(r[bKey])||0)/max;s+=`<text x="0" y="${y+12}" font-size="11" fill="#526677">${lab}</text><rect class="bar" x="${left}" y="${y}" width="${wa}" height="9" rx="4"><title>${format(r[aKey])}</title></rect><rect class="bar2" x="${left}" y="${y+12}" width="${wb}" height="9" rx="4"><title>${format(r[bKey])}</title></rect>`});return s+'</svg>'}
function simpleBars(target,rows,labelKey,valKey,format=fmt,color='bar'){if(!rows.length){$(target).innerHTML='<div class="empty">No records match these filters.</div>';return}const w=700,h=230,left=180,top=10,right=45,bottom=20,rowH=Math.min(31,(h-top-bottom)/rows.length),max=Math.max(1,...rows.map(x=>Number(x[valKey])||0));let s=`<svg class="chart" viewBox="0 0 ${w} ${h}">`;rows.slice(0,7).forEach((r,i)=>{const y=top+i*rowH,v=Number(r[valKey])||0,bw=(w-left-right)*v/max;s+=`<text x="0" y="${y+13}" font-size="11" fill="#526677">${String(r[labelKey]||'').slice(0,25)}</text><rect class="${color}" x="${left}" y="${y}" width="${bw}" height="18" rx="6"><title>${format(v)}</title></rect><text x="${left+bw+5}" y="${y+13}" font-size="10" fill="#526677">${format(v)}</text>`});$(target).innerHTML=s+'</svg>'}
function update(){const inv=filterData(DATA.inventory),exp=filterData(DATA.expiry);cards(inv,exp);const wh=[...group(inv,'WarehouseName')].map(([k,v])=>({name:k,available:sum(v,'AvailableQuantityPacks'),rop:sum(v,'ReorderPointPacks')})).sort((a,b)=>b.available-a.available);$('stockChart').innerHTML=svgBars('stockChart',wh,'name','available','rop');const buckets=['Expired','0-30 days','31-60 days','61-90 days','Over 90 days'].map(k=>({name:k,value:sum(exp.filter(x=>x.ExpiryBucket===k),'FinancialAtRiskValueUSD')}));simpleBars('expiryChart',buckets,'name','value',usd,'bar2');const fefo=[...group(inv,'WarehouseName')].map(([k,v])=>({name:k,pct:sum(v,'FEFOObservedLotCount')?100*sum(v,'FEFOCompliantLotCount')/sum(v,'FEFOObservedLotCount'):0})).sort((a,b)=>a.pct-b.pct);simpleBars('fefoChart',fefo,'name','pct',pct,'bar');const risk=['Stockout','Reorder now','Watch','Healthy'].map(k=>({name:k,value:new Set(inv.filter(x=>x.StockoutRiskBand===k).map(x=>x.WarehouseID+'|'+x.MedicineID)).size}));simpleBars('riskChart',risk,'name','value',fmt,risk.some(x=>x.value)?'bar':'bar2');
const action=inv.filter(x=>Number(x.SuggestedReplenishmentPacks)>0||x.StockoutRiskBand==='Stockout').sort((a,b)=>Number(b.SuggestedReplenishmentPacks)-Number(a.SuggestedReplenishmentPacks)).slice(0,15);$('replenishmentRows').innerHTML=action.length?action.map(x=>`<tr><td>${x.WarehouseName}</td><td>${x.GenericName}</td><td>${fmt(x.AvailableQuantityPacks)}</td><td>${fmt(x.ReorderPointPacks)}</td><td>${fmt(x.SuggestedReplenishmentPacks)}</td><td><span class="pill ${x.StockoutRiskBand==='Stockout'?'bad':x.StockoutRiskBand==='Reorder now'?'warn':''}">${x.StockoutRiskBand}</span></td></tr>`).join(''):'<tr><td colspan="6" class="empty">No reorder action in this selection.</td></tr>';
const expRows=exp.filter(x=>Number(x.AtRiskPacks)>0||x.ExpiryBucket==='Expired').sort((a,b)=>Number(a.DaysRemainingShelfLife)-Number(b.DaysRemainingShelfLife)).slice(0,20);$('expiryRows').innerHTML=expRows.length?expRows.map(x=>`<tr><td>${x.WarehouseName}</td><td>${x.GenericName}</td><td>${x.ProductionBatchID}</td><td>${x.BatchExpiryDate||'—'}</td><td>${fmt(x.DaysRemainingShelfLife)}</td><td>${fmt(x.ClosingQuantityPacks)}</td><td>${usd(x.FinancialAtRiskValueUSD)}</td><td><span class="pill ${x.ExpiryBucket==='Expired'?'bad':x.ExpiryBucket==='0-30 days'?'warn':''}">${x.ExpiryBucket}</span></td></tr>`).join(''):'<tr><td colspan="8" class="empty">No batches expire within 90 days for this selection.</td></tr>'}
document.querySelectorAll('select').forEach(e=>e.addEventListener('change',update));update();
</script></body></html>'''.replace("__DATA__", payload)
    target = output_dir / "IER.Inventory.Expiry.Replenishment.Dashboard.html"
    target.write_text(html, encoding="utf-8")
    return target


def write_workbook_content(database: Path, runtime_dir: Path, output_path: Path) -> dict:
    """Refresh the concise snapshot inputs used by the two Excel deliverables."""
    con = duckdb.connect(str(database), read_only=True)
    try:
        latest = con.execute("SELECT max(SnapshotDate) FROM FactInventorySnapshot").fetchone()[0]
        def rows(query: str) -> list[dict]:
            cursor = con.execute(query)
            names = [item[0] for item in cursor.description]
            result = []
            for record in cursor.fetchall():
                result.append({key: value.isoformat() if hasattr(value, "isoformat") else value for key, value in zip(names, record)})
            return result

        def qdate(value) -> str:
            return "DATE '" + str(value) + "'"

        day = qdate(latest)
        source_counts = {
            "01_master_data.csv": con.execute("SELECT count(*) FROM stg_medicine").fetchone()[0],
            "02_manufacturing_data.csv": con.execute("SELECT count(*) FROM stg_manufacturing").fetchone()[0],
            "03_manufacturer_delivery_data.csv": con.execute("SELECT count(*) FROM stg_delivery").fetchone()[0],
            "04_warehouse_data.csv": con.execute("SELECT count(*) FROM stg_warehouse WHERE coalesce(SnapshotSimulationFlag,'N')='N'").fetchone()[0],
        }
        summary = rows(f"""
          SELECT count(*) AS InventoryPairs,
                 sum(ClosingQuantityPacks) AS ClosingPacks,
                 sum(AvailableQuantityPacks) AS AvailablePacks,
                 count(*) FILTER (WHERE StockoutRiskBand='Stockout') AS StockoutPairs,
                 count(*) FILTER (WHERE StockoutRiskBand='Reorder now') AS ReorderNowPairs,
                 sum(SuggestedReplenishmentPacks) AS SuggestedPacks,
                 100.0*sum(FEFOCompliantLotCount)/nullif(sum(FEFOObservedLotCount),0) AS FEFOPct
          FROM FactInventorySnapshot WHERE SnapshotDate={day}
        """)[0]
        warehouses = rows(f"""
          SELECT w.WarehouseName,w.State,w.WarehouseCapacityPacks,
                 sum(f.ClosingQuantityPacks) AS ClosingPacks,
                 sum(f.AvailableQuantityPacks) AS AvailablePacks,
                 sum(f.ReorderPointPacks) AS ReorderPointPacks,
                 sum(f.SuggestedReplenishmentPacks) AS SuggestedPacks,
                 count(*) FILTER (WHERE f.StockoutRiskBand='Stockout') AS StockoutPairs,
                 count(*) FILTER (WHERE f.StockoutRiskBand='Reorder now') AS ReorderNowPairs,
                 100.0*sum(f.FEFOCompliantLotCount)/nullif(sum(f.FEFOObservedLotCount),0) AS FEFOPct
          FROM FactInventorySnapshot f JOIN DimWarehouse w USING (WarehouseID)
          WHERE f.SnapshotDate={day}
          GROUP BY w.WarehouseName,w.State,w.WarehouseCapacityPacks ORDER BY w.WarehouseName
        """)
        expiry_buckets = rows(f"""
          SELECT ExpiryBucket,sum(AtRiskPacks) AS AtRiskPacks,
                 sum(FinancialAtRiskValueUSD) AS AtRiskValueUSD
          FROM FactBatchExpirySnapshot WHERE SnapshotDate={day}
          GROUP BY ExpiryBucket
          ORDER BY CASE ExpiryBucket WHEN 'Expired' THEN 0 WHEN '0-30 days' THEN 1
                    WHEN '31-60 days' THEN 2 WHEN '61-90 days' THEN 3 ELSE 4 END
        """)
        inventory_latest = rows(f"""
          SELECT f.SnapshotDate,w.WarehouseName,w.State,m.MedicineID,m.GenericName,
                 m.TherapeuticClass,m.ColdChainFlag,f.ClosingQuantityPacks,
                 f.AvailableQuantityPacks,f.ReorderPointPacks,f.SuggestedReplenishmentPacks,
                 f.StockoutRiskBand,f.AllocatedCapacityUtilizationPct,f.FEFOCompliancePct
          FROM FactInventorySnapshot f JOIN DimWarehouse w USING (WarehouseID)
          JOIN DimMedicine m USING (MedicineID)
          WHERE f.SnapshotDate={day} ORDER BY f.SuggestedReplenishmentPacks DESC
        """)
        expiry_latest = rows(f"""
          SELECT w.WarehouseName,m.GenericName,m.TherapeuticClass,f.ProductionBatchID,
                 f.WarehouseLotID,f.BatchExpiryDate,f.DaysRemainingShelfLife,f.ExpiryBucket,
                 f.ClosingQuantityPacks,f.AtRiskPacks,f.CostPerPackUSD,
                 f.FinancialAtRiskValueUSD,f.FEFOComplianceFlag
          FROM FactBatchExpirySnapshot f JOIN DimWarehouse w USING (WarehouseID)
          JOIN DimMedicine m USING (MedicineID)
          WHERE f.SnapshotDate={day} ORDER BY f.DaysRemainingShelfLife
        """)
        table_counts = {}
        for name in ("DimMedicine","DimWarehouse","DimDate","FactManufacturingOrder","FactDeliveryLine","FactBatchExpirySnapshot","FactInventorySnapshot"):
            table_counts[name] = con.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
        source_range = con.execute("SELECT min(TRY_CAST(SnapshotDate AS DATE)), max(TRY_CAST(SnapshotDate AS DATE)) FROM stg_warehouse WHERE coalesce(SnapshotSimulationFlag,'N')='N'").fetchone()
    finally:
        con.close()

    run_summary_path = runtime_dir / "IER_Mart_Run_Summary.json"
    run_summary = json.loads(run_summary_path.read_text(encoding="utf-8")) if run_summary_path.exists() else {}
    content = {
        "latestDate": str(latest), "sourceCounts": source_counts, "summary": summary,
        "warehouses": warehouses, "expiryBuckets": expiry_buckets,
        "inventoryLatest": inventory_latest, "expiryLatest": expiry_latest,
        "quality": run_summary.get("quality_counts", {}), "tableCounts": table_counts,
        "freshness": {"sourceMin": str(source_range[0]), "sourceMax": str(source_range[1])},
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(content, indent=2, default=str) + "\n", encoding="utf-8")
    return content
