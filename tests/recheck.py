"""Recompute the headline numbers straight from the raw files, with no SQL, no pandas and none of the project code.

If this agrees with data/results.json, the parsing and the SQL are both doing what they claim.
"""
import csv
import gzip
import json
import math
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
R = json.loads((ROOT / "data/results.json").read_text())
bad = []


def same(name, mine, theirs, tol=0.0006):
    ok = abs(mine - theirs) <= abs(theirs) * tol
    print(f"{'ok  ' if ok else 'DIFF'} {name}: recheck {mine:,.4f}, project {theirs:,.4f}")
    if not ok:
        bad.append(name)


num = lambda s: float(re.sub(r"[^0-9.]", "", s))

# 1. The December 2026 sale, read line by line from the saved page
page = (RAW / "auctions/indonesia-2026.md").read_text()
lots = {}
for line in page.splitlines():
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    money = [c for c in cells if "$" in c]
    if len(money) == 2 and re.match(r"^\d+[A-C]?$", cells[0]) and "lb" in line:
        weight = next(num(c) for c in cells if re.search(r"\dlbs?$", c.replace(" ", "")))
        lots[cells[0]] = (weight, num(money[0].split("/")[0]), num(money[1]), cells[-1])
trend = {r["year"]: r for r in R["q_indonesia_trend"]}[2026]
same("lots on 1 December 2026", len(lots), trend["lots"])
same("value, US$", sum(v[2] for v in lots.values()), trend["value_usd"])
same("average price per pound", sum(v[2] for v in lots.values()) / sum(v[0] for v in lots.values()), trend["avg_usd_lb"])
same("top price per pound", max(v[1] for v in lots.values()), trend["top_usd_lb"])

# 2. The first names on the call list: in an Indonesian page before 2026, not in the 2026 page, in other pages since 2025
for key, who in [("sarutahiko", "Sarutahiko"), ("honu", "Honu Kato"), ("sulalat", "Sulalat"), ("marukai", "Marukai"), ("momos", "Momos"), ("nozy", "Nozy"), ("fadie", "Fadie"), ("terarosa", "Terarosa")]:
    text = {p.stem: p.read_text().lower() for p in (RAW / "auctions").glob("*.md")}
    before = any(key in text[f"indonesia-{y}"] for y in (2021, 2022, 2023))
    now = key in text["indonesia-2026"]
    other = [k for k, t in text.items() if k.endswith(("2025", "2026")) and not k.startswith("indonesia") and key in t]
    ok = before and not now and other
    print(f"{'ok  ' if ok else 'DIFF'} {who}: bought Indonesia before {before}, in December sale {now}, other sales since 2025: {len(other)}")
    if not ok:
        bad.append(who)

# 3. Exports
eu = set("AUT BEL BGR HRV CYP CZE DNK EST FIN FRA DEU GRC HUN IRL ITA LVA LTU LUX MLT NLD POL PRT ROU SVK SVN ESP SWE".split())
coffee = defaultdict(lambda: [0.0, 0.0])
cocoa = {}
for r in csv.DictReader(open(RAW / "trade/comtrade_indonesia_exports.csv")):
    v = float(r["fob_usd"] or 0)
    if r["hs_code"] == "090111":
        coffee[int(r["period"])][0] += v * (r["partner_code"] == "0")
        coffee[int(r["period"])][1] += v * (r["partner_iso3"] in eu)
    if r["hs_code"] == "1801" and r["period"] == "2025":
        cocoa[r["partner"]] = v
e = {r["year"]: r for r in R["q_eu_rule"] if r["crop"] == "Coffee"}
same("coffee exports 2025, US$ m", coffee[2025][0] / 1e6, R["q_crop_summary"][0]["usd_m_2025"])
same("coffee to the EU 2025, US$ m", coffee[2025][1] / 1e6, e[2025]["eu_usd_m"])
same("EU growth on 2024", coffee[2025][1] / coffee[2024][1], e[2025]["eu_usd_m"] / e[2024]["eu_usd_m"], 0.001)
same("cocoa to Malaysia", cocoa["Malaysia"] / cocoa["World"], next(r for r in R["q_crop_summary"] if r["crop"] == "Cocoa beans")["top_buyer_share"])

# 4. The failing soil sensor
with gzip.open(RAW / "sensors/soil2023.csv.gz", "rt") as f:
    rows = list(csv.DictReader(f))
when = lambda r: datetime.fromtimestamp(int(r["ts_generation"]) / 1000, timezone.utc)
one = [(when(r), float(r["humidity"]), float(r["electrical_conductivity"])) for r in rows if r["line"] == "1" and r["humidity"] and r["electrical_conductivity"]]
wrong = [t for t, a, b in one if a < 2 and b == 0 and t >= datetime(2023, 9, 29, tzinfo=timezone.utc)]
q = next(r for r in R["q_bad_soil"] if r["line"] == 1)
same("soil readings", len(rows), R["counts"]["soil"])
same("impossible readings during the fault", len(wrong), q["impossible_in_fault"])
same("line 1 average with them left in", sum(a for _, a, _ in one) / len(one), q["average_all"], 0.005)
days = (max(wrong) - min(wrong)).days
print(f"ok   the fault lasted {days} days")

# 5. Real token payments. Same rules as sql/05_settlement.sql, written again from scratch.
T, B, rate = R["q_settlement_test"][0], R["q_bot"][0], 18425
labels = {r["address"].lower(): r["kind"] for r in csv.DictReader(open(RAW / "onchain/address_labels.csv"))}
rows = sorted(csv.DictReader(open(RAW / "onchain/idrx_base_transfers.csv")), key=lambda r: int(r["ts_unix"]))
for r in rows:
    r["a"], r["b"], r["usd"], r["t"] = r["from_addr"].lower(), r["to_addr"].lower(), int(r["amount_raw"]) / 100 / rate, int(r["ts_unix"])
tx = defaultdict(list)
for r in rows:
    tx[r["tx_hash"]].append(r)
paid = [r for r in rows if r["usd"] > 0]
plain = {(r["a"], r["b"]) for r in paid if sum(x["usd"] > 0 for x in tx[r["tx_hash"]]) == 1 and r["a"] not in labels and r["b"] not in labels}
trips = defaultdict(int)
for x, y in plain:
    trips[x] += (y, x) in plain
hubs = {w for w, n in trips.items() if n >= 50}
bots = hubs | {w for r in paid if r["a"] not in labels and r["b"] not in labels and (r["a"] in hubs or r["b"] in hubs) for w in (r["a"], r["b"])}
friends = defaultdict(set)
for r in paid:
    friends[r["a"]].add(r["b"])
    friends[r["b"]].add(r["a"])
kind = {}
for i, r in enumerate(rows):
    legs, sides = tx[r["tx_hash"]], {labels.get(r["a"]), labels.get(r["b"])}
    if r["usd"] == 0 and any(f != r["b"] and f[:5] == r["b"][:5] and f[-3:] == r["b"][-3:] for f in friends[r["a"]]):
        kind[i] = "scam"
    elif r["usd"] < 0.01:
        kind[i] = "dust"
    elif any(x["a"] in bots or x["b"] in bots for x in legs):
        kind[i] = "bot"
    elif "issuer" in sides:
        kind[i] = "issued"
    elif sides & {"trading", "exchange"} or len(legs) > 1:
        kind[i] = "trading"
    else:
        kind[i] = "payment"
pay = [rows[i] for i, k in kind.items() if k == "payment"]
real = [p for p in pay if not any(q["b"] == p["a"] and 0 < p["t"] - q["t"] < 86400 and abs(q["usd"] / p["usd"] - 1) < 0.02 for q in pay)]
same("transfers", len(rows), R["counts"]["transfers"])
same("bot wallets", len(bots), B["wallets"])
same("bot transfers", sum(k == "bot" for k in kind.values()), B["transfers"])
same("copycat scams", sum(k == "scam" for k in kind.values()), R["q_copycat"][0]["transfers"])
same("real payments", len(real), T["wallet_30d_transfers"])
same("their value, US$", sum(r["usd"] for r in real), T["wallet_30d_usd"])

# 6. Nearest live weather station to each winning farm, and how many farms have one within 25 km
places = list(csv.DictReader(open(RAW / "places/farm_districts.csv")))
live = [(float(c["lat"]), float(c["lon"])) for c in csv.DictReader(open(RAW / "network/weatherxm_cells.csv")) if int(c["active_stations"] or 0) > 0]


def km(a, b, c, d):
    a, b, c, d = map(math.radians, (a, b, c, d))
    return 6371 * math.acos(min(1, math.sin(a) * math.sin(c) + math.cos(a) * math.cos(c) * math.cos(b - d)))


near = {p["match"]: min(km(float(p["lat"]), float(p["lon"]), *s) for s in live) for p in places}
G = R["q_sensor_gap"][0]
same("closest live station to any farm, km", min(near.values()), G["nearest_km"], 0.02)
same("live stations in Indonesia", sum(-11 < a < 6.5 and 95 < b < 141 for a, b in live), G["live_stations_in_indonesia"])

print(f"\n{len(bad)} differences")
raise SystemExit(1 if bad else 0)
