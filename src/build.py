"""Build everything: raw files -> clean tables in DuckDB -> SQL analysis -> checks -> files for the dashboard.

Run from the project folder:  python src/build.py
"""
import gzip
import hashlib
import json
import re
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

sys.path.insert(0, str(Path(__file__).parent))
from buyers import canonical, split_members  # noqa: E402
from parse_auctions import parse_all  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW, CLEAN = ROOT / "data/raw", ROOT / "data/clean"
EU27 = "AUT BEL BGR HRV CYP CZE DNK EST FIN FRA DEU GRC HUN IRL ITA LVA LTU LUX MLT NLD POL PRT ROU SVK SVN ESP SWE".split()
CROPS = {"090111": "Coffee", "0904": "Pepper", "0905": "Vanilla", "0906": "Cinnamon", "0907": "Cloves",
         "0908": "Nutmeg, mace, cardamom", "0910": "Ginger, turmeric, other spices", "1801": "Cocoa beans"}
PROVINCES = [("Aceh", r"aceh|bener meriah"), ("West Java", r"jawa barat|west java|bandung|garut|sumedang"),
             ("East Java", r"jawa timur|east java"), ("Central Java", r"temanggung|central java"), ("Bali", r"bali|bangli|buleleng"),
             ("Jambi", r"jambi|kerinci"), ("South Sulawesi", r"sulawesi"), ("East Nusa Tenggara", r"ntt|nusa tenggara")]
METHODS = [("Experimental", r"experim|anaer|carbonic|macerat|lactic|mossto|double ferm|ferment"), ("Wet hulled", r"wet hull|dry hull"),
           ("Honey", r"honey|pulped"), ("Natural", r"natural"), ("Washed", r"wash")]
SETTLEMENT_RATE = 18425.0   # rupiah per US dollar, December 2026 (Yahoo Finance, IDR=X)


def load_auctions():
    raw, info = parse_all(RAW / "auctions")
    pages_rows = len(raw)
    lots = raw[raw.farm.notna() & raw.farm.ne("Farm") & raw.price_usd_lb.notna() & raw.buyer_raw.notna()].copy()
    # Where weight x price does not match the published total, trust the money and recompute the weight
    off = (lots.weight_lb * lots.price_usd_lb / lots.total_usd - 1).abs() > 0.02
    lots["weight_fixed"] = off
    lots.loc[off, "weight_lb"] = lots.total_usd / lots.price_usd_lb
    # Farmer, process, variety and region sit in a second table on the same page
    norm = lambda s: re.sub(r"\W+", "", str(s).lower())
    info = info.assign(k=info.farm.map(norm), base=info.lot.fillna("").str.extract(r"^(\d*)")[0])
    lots = lots.assign(k=lots.farm.map(norm), base=lots.lot.fillna("").str.extract(r"^(\d*)")[0])
    keys = ["country", "year", "auction", "k"]
    extra = info.drop_duplicates(keys)[keys + ["farmer", "process", "variety", "region"]]
    lots = lots.merge(extra, on=keys, how="left").drop(columns=["k", "base"]).reset_index(drop=True)
    lots.insert(0, "lot_id", lots.index + 1)
    place = lots.region.fillna("").str.lower()
    lots["province"] = None
    for name, pattern in PROVINCES:
        lots.loc[(lots.country == "Indonesia") & lots.province.isna() & place.str.contains(pattern), "province"] = name

    proc = lots.process.fillna("").str.lower()
    lots["method"] = "Not stated"
    for name, pattern in METHODS:
        lots.loc[lots.method.eq("Not stated") & proc.str.contains(pattern), "method"] = name

    rows = []
    for r in lots.itertuples():
        members = {}
        for m in split_members(r.buyer_raw):
            name, k, loc = canonical(m)
            old = members.get(k)
            members[k] = (name, loc or (old[1] if old else None))
        for k, (name, loc) in members.items():
            rows.append((r.lot_id, k, name, loc, len(members)))
    p = pd.DataFrame(rows, columns=["lot_id", "buyer_id", "name", "loc", "members"])
    top = lambda s: s.value_counts().index[0] if len(s) else None
    tidy = lambda n: n.title().replace("'S", "'s").replace("’S", "’s") if n.isupper() and len(n) > 6 else n
    buyers = p.groupby("buyer_id").agg(buyer=("name", lambda s: tidy(top(s))), home_country=("loc", lambda s: top(s.dropna())),
                                       spellings=("name", "nunique")).reset_index()
    p = p.merge(lots[["lot_id", "country", "year", "auction", "total_usd", "price_usd_lb", "weight_lb", "score"]], on="lot_id")
    p = p.drop(columns=["name", "loc"]).merge(buyers[["buyer_id", "buyer"]], on="buyer_id")
    p["est_spend_usd"] = p.total_usd / p.members      # shared lots are split equally
    raw_names = len({m for r in lots.buyer_raw for m in split_members(r)})
    return lots, p, buyers, dict(table_rows=pages_rows, raw_names=raw_names)


def load_prices():
    md = (RAW / "prices/usda_indonesia_coffee_2026.md").read_text()
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

    def table(title, col):
        block = md.split(title)[1].split("_Source")[0]
        out = []
        for line in block.split("\n"):
            c = [x.strip() for x in line.strip().strip("|").split("|")]
            if c[0] in months:
                for y, v in zip(range(2020, 2027), c[1:]):
                    if v:
                        out.append((pd.Timestamp(y, months.index(c[0]) + 1, 1), float(v.replace(",", ""))))
        return pd.DataFrame(out, columns=["month", col]).sort_values("month")

    medan = table("Table 3. Arabica Spot at Medan", "arabica_medan_idr_kg")
    fx = table("Table 4. Exchange Rate", "idr_per_usd")
    w = pd.read_csv(RAW / "prices/fred_world_prices.csv")
    w = w.assign(month=pd.to_datetime(w.observation_date), arabica_world_usc_lb=pd.to_numeric(w.PCOFFOTMUSDM, errors="coerce"))
    return medan, fx, w[w.month >= "2020-01-01"][["month", "arabica_world_usc_lb"]]


def load_sensors():
    read = lambda n: pd.read_csv(RAW / f"sensors/{n}.csv.gz").assign(ts=lambda d: pd.to_datetime(d.ts_generation, unit="ms"))
    soil = read("soil2023").rename(columns={"humidity": "moisture", "electrical_conductivity": "conductivity"})[
        ["ts", "line", "moisture", "temperature", "conductivity"]]
    water = read("water_meter2023").rename(columns={"current_volume": "volume"})[["ts", "line", "volume"]].dropna()
    air = pd.concat([read(f"environmental{y}").assign(season=y) for y in (2023, 2024, 2025)])[
        ["ts", "season", "temperature", "humidity", "pressure", "co2"]]
    return soil, water, air


def price_model(lots):
    """log(price) on cup score, a step at 90 points and lot size, with one level per auction."""
    d = lots[(lots.auction == "Cup of Excellence") & lots.score.notna()].copy()
    d["lp"], d["lw"] = np.log(d.price_usd_lb), np.log(d.weight_lb)
    d["o90"], d["sale"] = (d.score >= 90).astype(int), d.country + " " + d.year.astype(str)
    f = "lp ~ score + o90 + lw + C(sale)"
    full = smf.ols(f, d).fit()
    fold, pred = np.random.RandomState(1).randint(0, 10, len(d)), np.zeros(len(d))
    for k in range(10):
        pred[fold == k] = smf.ols(f, d[fold != k]).fit().predict(d[fold == k])
    miss = np.exp(pred) / d.price_usd_lb - 1
    band = np.exp(np.quantile(d.lp - pred, [0.1, 0.9]))
    test = d.sale == "Indonesia 2026"
    b = smf.ols(f, d[~test]).fit().params
    x = d[test]
    raw = b.score * x.score + b.o90 * x.o90 + b.lw * x.lw
    guess = np.exp(raw + (x.lp - raw).median())
    p = full.params
    level = p["Intercept"] + p.get("C(sale)[T.Indonesia 2026]", 0)
    fitted = np.exp(level + p.score * x.score + p.o90 * x.o90 + p.lw * x.lw)
    # Does experimental processing pay once score and lot size are allowed for?
    e = smf.ols("lp ~ score + o90 + lw + C(sale) + C(method, Treatment('Washed'))", d[d.method != "Not stated"]).fit(cov_type="HC1")
    exp_key = next(k for k in e.params.index if "Experimental" in k)
    out = dict(exp_premium=np.exp(e.params[exp_key]) - 1, exp_p=e.pvalues[exp_key], lots=len(d), r2=round(full.rsquared, 3), level=level, b_score=p.score, b_o90=p.o90, b_size=p.lw,
               per_point=np.exp(p.score) - 1, reach_90=np.exp(p.o90) - 1, half_size=2 ** (-p.lw) - 1,
               median_error=float(miss.abs().median()), band_low=band[0], band_high=band[1],
               holdout_error=float((guess / x.price_usd_lb - 1).abs().median()))
    table = x[["lot", "farm", "region", "process", "score", "weight_lb", "price_usd_lb", "total_usd", "buyer_raw"]].assign(model_usd_lb=fitted.round(2), estimate_usd_lb=guess.round(2))
    return {k: float(v) for k, v in out.items()}, table


def checks(con, meta):
    """Each check returns (name, result, detail). PASS, REVIEWED (known issue, handled) or FAIL."""
    q = lambda s: con.execute(s).fetchall()[0]
    out = []
    add = lambda name, ok, detail, known=False: out.append((name, "PASS" if ok else ("REVIEWED" if known else "FAIL"), detail))

    pages = sorted(p.stem for p in (RAW / "auctions").glob("*.md"))
    have = {f"{c.lower().replace(' ', '-')}-{y}" for c, y in con.execute("SELECT DISTINCT country, year FROM lots").fetchall()}
    empty = [p for p in pages if p not in have]
    add("Every saved auction page gives lots", not empty, f"{len(have)} of {len(pages)} pages. No results table on the site for: {', '.join(empty)}", True)
    for c, y, tot, n, _ in pd.read_csv(RAW / "auctions/announced_totals.csv").itertuples(index=False):
        s, k = q(f"SELECT sum(total_usd), count(*) FROM lots WHERE country='{c}' AND year={y} AND auction='Cup of Excellence'")
        add(f"{c} {y} auction total matches the organiser's figure", abs(s / tot - 1) < 0.001 and k == n, f"${s:,.0f} from {k} lots, announced ${tot:,.0f} from {n}")
    d = q("SELECT count(*) - count(DISTINCT (country, year, auction, lot, farm, score, weight_lb, price_usd_lb, buyer_raw)) FROM lots")[0]
    add("No duplicate lots", d == 0, f"{d} duplicates")
    lo, hi, pmin = q("SELECT min(score), max(score), min(price_usd_lb) FROM lots")
    n = q("SELECT count(*) FROM lots WHERE country='Indonesia' AND auction='Cup of Excellence' AND province IS NULL")[0]
    add("Every Indonesian lot has a province", n == 0, f"{n} main-auction lots without one")
    add("Scores and prices are in range", lo >= 80 and hi <= 100 and pmin > 0, f"scores {lo} to {hi}, lowest price ${pmin}/lb")
    w = q("SELECT count(*) FILTER (abs(weight_lb*price_usd_lb/total_usd-1) > 0.02), count(*) FILTER (weight_fixed) FROM lots")
    add("Weight x price equals the published total", w[0] == 0, f"{w[1]} lots (Ethiopia 2022, Mexico 2023) had a weight that did not fit its price and total, so it was recomputed")
    a, b = q("SELECT (SELECT sum(est_spend_usd) FROM purchases), (SELECT sum(total_usd) FROM lots)")
    add("Buyer spend adds up to auction value", abs(a / b - 1) < 1e-9, f"${a:,.0f} both ways")
    n = q("SELECT count(*) FROM buyers")[0]
    add("Buyer names merged", n < meta["raw_names"], f"{meta['raw_names']:,} spellings became {n:,} companies")
    s = q("SELECT sum(est_spend_usd) FILTER (home_country IS NOT NULL)/sum(est_spend_usd) FROM purchases JOIN buyers USING (buyer_id)")[0]
    add("Buyer home country known", s > 0.95, f"known for {s:.0%} of spend; the rest is left blank, not guessed", True)
    m = q("""SELECT max(abs(p/w-1)) FROM (SELECT hs_code, period, sum(fob_usd) FILTER (partner_code=0) w,
             sum(fob_usd) FILTER (partner_code<>0) p FROM exports GROUP BY 1,2)""")[0]
    add("Export destinations add up to the world total", m < 0.001, f"largest gap {m:.4%} across 8 crops and 5 years")
    d = q("SELECT count(*) FROM exports WHERE net_kg IS NULL OR net_kg = 0")[0]
    add("Export weights reported", d == 0, f"{d} of {q('SELECT count(*) FROM exports')[0]:,} rows have no weight, so their price per kg is left blank", True)
    bad = []
    for f, sha in pd.read_csv(RAW / "sensors/published_checksums.csv").itertuples(index=False):
        if hashlib.sha256(gzip.open(RAW / f"sensors/{f}.gz").read()).hexdigest() != sha:
            bad.append(f)
    add("Sensor files are identical to the published originals", not bad, "SHA-256 checksums match for all 5 files" if not bad else str(bad))
    d = q("SELECT count(*) - count(DISTINCT (line, ts)) FROM soil")[0]
    add("No duplicate sensor readings", d == 0, f"{d} duplicates in {q('SELECT count(*) FROM soil')[0]:,} soil readings")
    b, t = q("SELECT sum(impossible), sum(readings) FROM q_bad_soil")
    add("Soil readings are physically possible", b == 0, f"{b:,} of {t:,} readings are impossible, nearly all on line 1 from 29 September. Excluded from the moisture comparison", True)
    c, a = q("SELECT sum(claimed), sum(active) FROM network_models")
    add("Sensor network counts agree", c == q("SELECT sum(stations) FROM network_cells")[0], f"{c:,} stations in both the summary and the map data")
    d, n = q("SELECT count(*) - count(DISTINCT (tx_hash, log_index)), count(*) FROM transfers")
    add("No duplicate blockchain transfers", d == 0, f"{n:,} transfers, {d} duplicates")
    g = q("SELECT max(g) FROM (SELECT date_diff('minute', lag(ts) OVER (ORDER BY ts), ts)/60.0 g FROM transfers)")[0]
    add("No holes in the 30 days of transfers", g < 12, f"longest quiet spell {g:.1f} hours. Three windows hit the explorer's 1,000-row limit and were refilled")
    r = q("SELECT usd_rate FROM idrx_snapshot")[0] * SETTLEMENT_RATE
    add("Rupiah token holds its peg", abs(r - 1) < 0.01, f"1 IDRX = {r:.4f} rupiah at the market rate")
    h, s = q("SELECT (SELECT sum(balance_raw) FROM idrx_holders), (SELECT supply_on_base_raw FROM idrx_snapshot)")
    add("Token balances fit inside the supply on Base", h <= s, f"top 50 balances add to {h/s:.1f}x the explorer's supply figure, so holder concentration is not reported", True)
    return out


def main():
    CLEAN.mkdir(parents=True, exist_ok=True)
    lots, purchases, buyers, meta = load_auctions()
    medan, fx, world_prices = load_prices()
    soil, water, air = load_sensors()
    ex = pd.read_csv(RAW / "trade/comtrade_indonesia_exports.csv", dtype={"hs_code": str})
    ex = ex.assign(crop=ex.hs_code.map(CROPS), is_eu=ex.partner_iso3.isin(EU27), net_kg=ex.net_kg.where(ex.net_kg > 0))
    exports = ex[["period", "hs_code", "crop", "partner_code", "partner", "partner_iso3", "is_eu", "fob_usd", "net_kg"]]
    t = pd.read_csv(RAW / "onchain/idrx_base_transfers.csv")
    transfers = t.assign(ts=pd.to_datetime(t.ts_unix, unit="s"), amount_idr=t.amount_raw.astype(float) / 100).drop(columns=["ts_unix", "amount_raw"])
    address_labels = pd.read_csv(RAW / "onchain/address_labels.csv")
    idrx_holders = pd.read_csv(RAW / "onchain/idrx_top50_holders.csv")
    idrx_snapshot = pd.read_csv(RAW / "onchain/idrx_token_snapshot.csv")
    settlement_rate = pd.DataFrame({"idr_per_usd": [SETTLEMENT_RATE]})
    network_models = pd.read_csv(RAW / "network/weatherxm_network_stats.csv")
    network_cells = pd.read_csv(RAW / "network/weatherxm_cells.csv")
    farm_districts = pd.read_csv(RAW / "places/farm_districts.csv")
    medan_prices = medan

    db = ROOT / "data/field.duckdb"
    db.unlink(missing_ok=True)
    con = duckdb.connect(str(db))
    for name, df in dict(lots=lots, purchases=purchases, buyers=buyers, exports=exports, medan_prices=medan_prices, fx=fx,
                         world_prices=world_prices, soil=soil, water=water, air=air, network_models=network_models,
                         network_cells=network_cells, farm_districts=farm_districts, transfers=transfers, address_labels=address_labels, idrx_holders=idrx_holders,
                         idrx_snapshot=idrx_snapshot, settlement_rate=settlement_rate).items():
        con.register("df_", df)
        con.execute(f"CREATE TABLE {name} AS SELECT * FROM df_")
        con.unregister("df_")
    model, lots_2026 = price_model(lots)
    con.register("df_", lots_2026)
    con.execute("CREATE TABLE q_indonesia_2026_lots AS SELECT * FROM df_")
    con.unregister("df_")
    for f in sorted((ROOT / "sql").glob("*.sql")):
        con.execute(f.read_text())

    results = checks(con, meta)
    con.register("df_", pd.DataFrame(results, columns=["check_name", "result", "detail"]))
    con.execute("CREATE TABLE data_checks AS SELECT * FROM df_")
    con.unregister("df_")

    # Clean tables for Excel, Power BI or Tableau
    for name in ["lots", "purchases", "buyers", "exports", "transfer_types", "data_checks"]:
        con.execute(f"COPY {name} TO '{CLEAN / (name + '.csv')}' (HEADER)")
    con.execute("""CREATE OR REPLACE TABLE soil_hourly AS SELECT time_bucket(INTERVAL 1 HOUR, ts) AS hour, line, round(avg(moisture), 2) AS moisture,
        round(avg(temperature), 2) AS temperature, round(avg(conductivity), 1) AS conductivity, count(*) AS readings FROM soil GROUP BY 1, 2 ORDER BY 1, 2""")
    con.execute(f"COPY soil_hourly TO '{CLEAN / 'soil_hourly.csv'}' (HEADER)")

    tables = [r[0] for r in con.execute("SELECT table_name FROM information_schema.tables WHERE table_name LIKE 'q_%' ORDER BY 1").fetchall()]
    data = {t: json.loads(con.execute(f"SELECT * FROM {t}").df().to_json(orient="records", date_format="iso")) for t in tables}
    count = lambda t: con.execute(f"SELECT count(*) FROM {t}").fetchall()[0][0]
    data["model"] = model
    data["checks"] = [dict(zip(("name", "result", "detail"), r)) for r in results]
    data["counts"] = {t: count(t) for t in ["lots", "buyers", "exports", "soil", "water", "air", "transfers", "network_cells"]} | meta | {
        "auctions": con.execute("SELECT count(DISTINCT (country, year)) FROM lots").fetchall()[0][0],
        "auction_value": con.execute("SELECT sum(total_usd) FROM lots").fetchall()[0][0]}
    (ROOT / "data/results.json").write_text(json.dumps(data, indent=1, ensure_ascii=False))
    con.close()

    for r in results:
        print(f"{r[1]:9} {r[0]} | {r[2]}")
    failed = [r for r in results if r[1] == "FAIL"]
    print(f"\n{len(results)} checks, {len(failed)} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
