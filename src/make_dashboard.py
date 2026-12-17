"""Build docs/index.html: one file with the data, maps and fonts inside. Every number on the page comes from the build."""
import base64
import json
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
R = json.loads((ROOT / "data/results.json").read_text())
maps = json.loads((ROOT / "data/maps.json").read_text())
con = duckdb.connect(str(ROOT / "data/field.duckdb"), read_only=True)
q = lambda s: con.execute(s).fetchall()
short = lambda s, n=46: s if len(s) <= n else s[:n].rsplit(",", 1)[0] + " and others"

trace = [dict(lot=r["lot"], farm=r["farm"].replace("Kelompok Tani Hutang Margo Kopi Harmoni (Subkhi)", "Margo Kopi Harmoni"), place=r["district"], lat=r["lat"], lon=r["lon"], score=r["score"], process=r["process"],
              lb=round(r["weight_lb"]), price=r["price_usd_lb"], total=round(r["total_usd"]), buyer=short(r["buyer_raw"]), est=r["estimate_usd_lb"],
              km=round(r["station_km"]), slat=r["station_lat"], slon=r["station_lon"], idr=r["total_idr"], pays=r["payments_as_large"]) for r in R["q_trace"]]
key = lambda lot: (int("".join(c for c in lot if c.isdigit())), lot)
trace.sort(key=lambda r: key(r["lot"]))

past = [[r["buyer"], r["home_country"] or "", ["Came back", "Buys elsewhere", "Not seen"].index(r["status"]), r["spend_since_2025"], r["last_bought"], r["spent_2021_23"], r["usual_price"] or 0, r["origins"] or "", r["lots"]] for r in R["q_past_buyers"]]
new = [[r["buyer"], r["home_country"] or "", 3, r["spend_2025_26"], 0, 0, r["usual_price_usd_lb"], r["origin_list"], r["lots"]] for r in R["q_prospects"]]

lots = q("SELECT score, price_usd_lb, weight_lb, (country = 'Indonesia' AND year = 2026)::INT FROM lots WHERE auction = 'Cup of Excellence' AND score IS NOT NULL ORDER BY lot_id")

crops = [r["crop"] for r in R["q_crop_summary"]]
trade, names, eu = {}, {}, set()
for crop, year, iso, name, is_eu, usd in q("SELECT crop, period, partner_iso3, partner, is_eu, fob_usd / 1e6 FROM exports WHERE partner <> 'World' ORDER BY 1, 2, 6 DESC, 3"):
    trade.setdefault(crop, {}).setdefault(str(year), {})[iso] = usd
    names[iso] = {"USA": "USA", "GBR": "UK", "RUS": "Russia", "ARE": "UAE", "KOR": "South Korea", "VNM": "Vietnam", "TWN": "Taiwan", "IRN": "Iran"}.get(iso, name)
    if is_eu:
        eu.add(iso)
keep = {i for c in trade.values() for y in c.values() for i, v in y.items() if v >= max(y.values()) * 0.004}
for c in trade.values():
    for y in c:
        total = round(sum(c[y].values()), 2)
        c[y] = {i: round(v, 2) for i, v in c[y].items() if i in keep and i in maps["centre"] and v >= 0.05} | {"_": total}
used = {i for c in trade.values() for y in c.values() for i in y} - {"_"}

hours = q("SELECT line, epoch(hour)::BIGINT // 3600, moisture FROM soil_hourly ORDER BY 1, 2")
h0, h1 = min(h for _, h, _ in hours), max(h for _, h, _ in hours)
soil = [[-1] * (h1 - h0 + 1) for _ in range(3)]
for line, h, m in hours:
    soil[line - 1][h - h0] = round(m * 10)
fault = q("SELECT epoch(min(ts))::BIGINT // 3600 FROM soil WHERE line = 1 AND moisture < 2 AND conductivity = 0 AND ts >= '2023-09-29'")[0][0] - h0

kinds = ["Payment", "Bot network", "Trading", "Issued or redeemed", "Copycat scam", "Empty or dust", "Passed on"]
tx = q("SELECT epoch(ts)::BIGINT // 60, usd, transfer_type FROM transfer_types ORDER BY ts, log_index")
t0 = tx[0][0]
import math  # noqa: E402
real = sorted(round(u, 2) for _, u, k in tx if k == "Payment")
chain = dict(t=[b[0] - a[0] for a, b in zip([tx[0]] + tx, tx)], v=[round(math.log10(max(u, 0.001)) * 100) for _, u, _ in tx], k="".join(str(min(kinds.index(k), 5)) for *_, k in tx), start=t0 * 60)

t = R["q_settlement_test"][0]
gap = R["q_sensor_gap"][0]
checks = R["checks"]
S = lambda n, u, w: dict(n=n, u=u, w=w)
data = dict(
    trace=trace, gap=gap, indo=maps["indo"], world=maps["world"], centre={k: v for k, v in maps["centre"].items() if k in used or k == "IDN"},
    past=past, fresh=new, lots=[[round(a * 100) for a in (r[0] for r in lots)], [r[1] for r in lots], [round(r[2]) for r in lots], "".join(str(r[3]) for r in lots)],
    model={k: R["model"][k] for k in ("level", "b_score", "b_o90", "b_size", "band_low", "band_high", "median_error", "holdout_error")},
    crops=crops, trade=trade, names={k: names[k] for k in sorted(used)}, eu=sorted(eu & used),
    soil=dict(h0=h0, lines=soil, fault=fault), chain=chain, real=real, kinds=kinds, pays=t["wallet_30d_transfers"], paid=round(t["wallet_30d_usd"]), bot=R["q_bot"][0], scams=R["q_copycat"][0], supply=round(t["idrx_in_circulation_usd"]),
    checks=dict(n=len(checks), ok=sum(c["result"] == "PASS" for c in checks)),
    sources=[S("Cup of Excellence", "https://allianceforcoffeeexcellence.org/competition-auction-results/", f"{R['counts']['lots']:,} coffee lots, {R['counts']['auctions']} auctions, 2021 to 2026"),
             S("UN Comtrade", "https://comtradeplus.un.org/", "Indonesian exports of 8 crops, 2021 to 2025"),
             S("University of Parma", "https://doi.org/10.17632/h8sfcf9487.2", f"{R['counts']['soil']:,} soil readings from a LoRaWAN farm, 2023 (CC BY 4.0)"),
             S("WeatherXM", "https://explorer.weatherxm.com/", f"{gap['live_stations_worldwide']:,.0f} live stations, 17 December 2026"),
             S("Blockscout, Base", "https://base.blockscout.com/token/0x18Bc5bcC660cf2B9cE3cd51a404aFe1a0cBD3C22", f"{R['counts']['transfers']:,} IDRX transfers, 17 November to 17 December 2026"),
             S("USDA and FRED", "https://www.fas.usda.gov/data/gain-report/2026/05/Coffee%20Annual_Jakarta_Indonesia_ID2026-0021.pdf", "Local and world coffee prices"),
             S("Yahoo Finance", "https://finance.yahoo.com/quote/IDR%3DX/history/", "18,425 rupiah to the US dollar"),
             S("Natural Earth", "https://www.naturalearthdata.com/", "Map shapes")])

font = lambda n: base64.b64encode((ROOT / f"src/fonts/{n}.woff2").read_bytes()).decode()
html = (ROOT / "src/template.html").read_text()
html = html.replace("/*DATA*/", json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")).replace("{{GEIST}}", font("geist")).replace("{{MONO}}", font("geist-mono"))
assert "{{" not in html
(ROOT / "docs").mkdir(exist_ok=True)
(ROOT / "docs/index.html").write_text(html)
print(f"docs/index.html, {len(html) / 1024:.0f} KB")
