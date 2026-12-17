"""Write excel/field_to_ledger.xlsx. Data goes in as values, every result is a live Excel formula."""
import json
from pathlib import Path

import duckdb
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
D = json.loads((ROOT / "data/results.json").read_text())
con = duckdb.connect(str(ROOT / "data/field.duckdb"), read_only=True)
m = D["model"]

DEEP, GREEN, AMBER, PALE, LINE = "05180D", "1E7A4C", "D08A2E", "E6EEE9", "C9D6CE"
F = lambda **k: Font(name="Arial", size=k.pop("size", 10), **k)
fill = lambda c: PatternFill("solid", fgColor=c)
thin = Side(style="thin", color=LINE)
wb = Workbook()
wb.remove(wb.active)


def sheet(name, title, sub, widths, tab=GREEN):
    ws = wb.create_sheet(name)
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = tab
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[L(i)].width = w
    ws["A1"], ws["A2"] = title, sub
    ws["A1"].font, ws["A2"].font = F(size=16, bold=True, color=DEEP), F(color="5A665F")
    ws.row_dimensions[1].height = 26
    return ws


def head(ws, row, names, col=1, right=()):
    for i, n in enumerate(names):
        c = ws.cell(row, col + i, n)
        c.font, c.fill = F(bold=True, color="FFFFFF"), fill(DEEP)
        c.alignment = Alignment(horizontal="right" if i in right else "left", vertical="center", wrap_text=True, indent=0 if i in right or col + i == 1 else 1)
    ws.row_dimensions[row].height = 30


def put(ws, row, col, v, fmt=None, bold=False, inp=False, link=False, wrap=False, rule=True):
    c = ws.cell(row, col, v)
    c.font = F(bold=bold, color="0000FF" if inp else "008000" if link else "000000")
    if inp:
        c.fill = fill("FFF8DC")
    if fmt:
        c.number_format = fmt
    if rule:
        c.border = Border(bottom=thin)
    text = isinstance(v, str) and (not v.startswith("=") or v.startswith("=INDEX(d_purchases")) or (isinstance(v, str) and v.startswith('=IF(') and '"' in v[-20:] and fmt is None)
    c.alignment = Alignment(horizontal="left" if text else None, vertical="center", wrap_text=wrap, indent=1 if text and col > 1 else 0)
    return c


def data_sheet(name, sql, fmts={}, widths={}):
    cur = con.execute(sql)
    cols, rows = [d[0] for d in cur.description], cur.fetchall()
    ws = wb.create_sheet(name)
    ws.sheet_properties.tabColor = "A9B4AC"
    head(ws, 1, cols)
    for r in rows:
        ws.append(list(r))
    for i, c in enumerate(cols, 1):
        ws.column_dimensions[L(i)].width = widths.get(c, 15)
        for row in ws.iter_rows(min_row=2, min_col=i, max_col=i):
            row[0].font = F()
            if isinstance(row[0].value, str):
                row[0].data_type = "s"  # some buyer names start with = or +
            if c in fmts:
                row[0].number_format = fmts[c]
    ws.freeze_panes, ws.auto_filter.ref = "A2", f"A1:{L(len(cols))}{len(rows) + 1}"
    last = len(rows) + 1
    return ws, {c: f"{name}!${L(i)}$2:${L(i)}${last}" for i, c in enumerate(cols, 1)}, last


order = ["Start", "Price a lot", "Call list", "Indonesia sales", "Exports", "Sensors", "Settlement", "KPI dictionary", "Checks"]

# ---------------------------------------------------------------- data tabs
_, LO, n_lots = data_sheet("d_lots", "SELECT lot_id, country, year, auction, lot, farm, farmer, province, process, method, score, weight_lb, price_usd_lb, total_usd, buyer_raw FROM lots ORDER BY lot_id",
                           dict(score="0.00", weight_lb="#,##0.0", price_usd_lb="$#,##0.00", total_usd="$#,##0"), dict(farm=30, farmer=26, process=26, buyer_raw=44))
_, PU, n_pur = data_sheet("d_purchases", "SELECT p.lot_id, p.buyer, coalesce(b.home_country, 'Not published') AS home_country, p.country, p.year, p.auction, p.members, p.price_usd_lb, p.est_spend_usd FROM purchases p JOIN buyers b USING (buyer_id) ORDER BY p.lot_id, p.buyer",
                          dict(price_usd_lb="$#,##0.00", est_spend_usd="$#,##0"), dict(buyer=38, home_country=18))
wx, EX, n_exp = data_sheet("d_exports", "SELECT period AS year, crop, partner, CASE WHEN is_eu THEN 'EU' WHEN partner = 'World' THEN 'World' ELSE 'Other' END AS region, fob_usd, net_kg FROM exports ORDER BY period, crop, fob_usd DESC",
                           dict(fob_usd="$#,##0", net_kg="#,##0"), dict(crop=30, partner=28))
wsoil, SO, n_soil = data_sheet("d_soil", "SELECT strftime(hour, '%Y-%m-%d %H:00') AS hour, line, moisture, temperature, conductivity, readings FROM soil_hourly ORDER BY line, hour", dict(moisture="0.0", temperature="0.0", conductivity="0"), dict(hour=18))
_, PA, n_pay = data_sheet("d_payments", "SELECT strftime(ts, '%Y-%m-%d') AS day, amount_idr, usd, tx_hash FROM transfer_types WHERE transfer_type = 'Payment' ORDER BY ts, log_index", dict(amount_idr="#,##0", usd="$#,##0.00"), dict(tx_hash=70))
assert n_pay - 1 == D['q_settlement_test'][0]['wallet_30d_transfers'], n_pay

# ---------------------------------------------------------------- price a lot
ws = sheet("Price a lot", "What would this lot have sold for on 1 December 2026?", "Change the two yellow cells. Built from 1,651 scored lots in 56 sales.", [34, 16, 16, 16, 16, 16, 16, 4])
head(ws, 4, ["Your lot", "Value"], right=(1,))
put(ws, 5, 1, "Cup score (87 to 92)"); put(ws, 5, 2, 88.5, "0.00", inp=True)
put(ws, 6, 1, "Lot size, pounds (33 to 1,500)"); put(ws, 6, 2, 330, "#,##0", inp=True)
price = lambda s, w: f"EXP($B$17+$B$18*{s}+IF({s}>=90,$B$19,0)+$B$20*LN({w}))"
head(ws, 8, ["Estimate", "US$"], right=(1,))
put(ws, 9, 1, "Price per pound", bold=True); put(ws, 9, 2, "=" + price("B5", "B6"), "$#,##0.00", bold=True)
put(ws, 10, 1, "Value of the whole lot"); put(ws, 10, 2, "=B9*B6", "$#,##0")
put(ws, 11, 1, "Low end of the usual range"); put(ws, 11, 2, "=B9*$B$21", "$#,##0.00")
put(ws, 12, 1, "High end of the usual range"); put(ws, 12, 2, "=B9*$B$22", "$#,##0.00")
put(ws, 13, 1, "Lot size in kilograms"); put(ws, 13, 2, "=B6/2.20462", "#,##0")
ws["C11"] = "Eight lots in ten fall between these two prices."
ws["C11"].font, ws["C11"].alignment = F(color="5A665F", italic=True), Alignment(indent=1)
head(ws, 16, ["Model numbers (from src/build.py)", "Value"], right=(1,))
for r, (n, v, f) in enumerate([("Price level of the 1 December sale", m["level"], "0.0000"), ("Effect of one cup point (log)", m["b_score"], "0.0000"), ("Extra for reaching 90 points (log)", m["b_o90"], "0.0000"),
                               ("Effect of lot size (log)", m["b_size"], "0.0000"), ("Low end, times the estimate", m["band_low"], "0.00"), ("High end, times the estimate", m["band_high"], "0.00")], 17):
    put(ws, r, 1, n); put(ws, r, 2, v, f, inp=True).fill = PatternFill()
put(ws, 24, 1, "In plain numbers", bold=True, rule=False)
put(ws, 25, 1, "One more cup point adds"); put(ws, 25, 2, "=EXP(B18)-1", "0%")
put(ws, 26, 1, "Reaching 90 points adds"); put(ws, 26, 2, "=EXP(B19)-1", "0%")
put(ws, 27, 1, "Halving the lot size adds"); put(ws, 27, 2, "=0.5^B20-1", "0%")
put(ws, 30, 1, "Price per pound by score and lot size", bold=True, rule=False)
head(ws, 31, ["Cup score", 33, 100, 200, 330, 600, 1000], right=range(1, 7))
for i in range(2, 8):
    ws.cell(31, i).number_format = '#,##0" lb"'
for r, s in enumerate((87, 88, 89, 90, 91), 32):
    put(ws, r, 1, s, "0").alignment = Alignment(horizontal="left")
    for c in range(2, 8):
        put(ws, r, c, "=" + price(f"$A{r}", f"{L(c)}$31"), "$#,##0.00")
dv = DataValidation(type="decimal", operator="between", formula1="87", formula2="92", showErrorMessage=True, error="The model was built on scores from 87 to 92.")
dw = DataValidation(type="decimal", operator="between", formula1="33", formula2="1500", showErrorMessage=True, error="The model was built on lots from 33 to 1,500 pounds.")
ws.add_data_validation(dv); ws.add_data_validation(dw); dv.add("B5"); dw.add("B6")

# ---------------------------------------------------------------- call list
win = D["q_winback"]
ws = sheet("Call list", f"{len(win)} past buyers of Indonesian coffee to call first", "Bought Indonesian lots in 2021 to 2023, missed the December 2026 sale, still buying other origins. Yellow columns are for your team.",
           [32, 17, 13, 15, 12, 17, 16, 12, 42, 16, 16, 30], AMBER)
put(ws, 3, 1, "Count spend from year", bold=True, rule=False); put(ws, 3, 2, 2025, "0", inp=True, rule=False)
head(ws, 5, ["Buyer", "Home country", "Last bought Indonesia", "Spent on Indonesia (US$)", "Lots elsewhere", "Spend elsewhere (US$)", "Average price per lb", "Share of list", "Buys from", "Owner", "Status", "Notes"], right=(2, 3, 4, 5, 6, 7))
a, z = 6, 5 + len(win)
for r, b in enumerate(win, a):
    put(ws, r, 1, b["buyer"], bold=True)
    put(ws, r, 2, f"=INDEX({PU['home_country']},MATCH(A{r},{PU['buyer']},0))")
    put(ws, r, 3, f'=_xlfn.MAXIFS({PU["year"]},{PU["buyer"]},A{r},{PU["country"]},"Indonesia")', "0")
    put(ws, r, 4, f'=SUMIFS({PU["est_spend_usd"]},{PU["buyer"]},A{r},{PU["country"]},"Indonesia")', "$#,##0")
    q = f'{PU["buyer"]},A{r},{PU["country"]},"<>Indonesia",{PU["year"]},">="&$B$3'
    put(ws, r, 5, f"=COUNTIFS({q})", "0")
    put(ws, r, 6, f"=SUMIFS({PU['est_spend_usd']},{q})", "$#,##0")
    put(ws, r, 7, f"=IFERROR(AVERAGEIFS({PU['price_usd_lb']},{q}),0)", "$#,##0.00")
    put(ws, r, 8, f"=IF($F${z + 1}=0,0,F{r}/$F${z + 1})", "0.0%")
    put(ws, r, 9, b["origin_list"], wrap=True)
    ws.row_dimensions[r].height = 27
    for c in (10, 11, 12):
        put(ws, r, c, None, inp=True)
for c, f in ((1, "Total"), (4, f"=SUM(D{a}:D{z})"), (5, f"=SUM(E{a}:E{z})"), (6, f"=SUM(F{a}:F{z})"), (8, f"=SUM(H{a}:H{z})")):
    put(ws, z + 1, c, f, {4: "$#,##0", 5: "0", 6: "$#,##0", 8: "0.0%"}.get(c), bold=True)
put(ws, z + 3, 1, "When several companies share a lot the split is not published, so the value is divided equally. Spend is an estimate.", rule=False).font = F(color="5A665F", italic=True)
dv = DataValidation(type="list", formula1='"To call,Contacted,Sample sent,Order placed,Not interested"', allow_blank=True)
ws.add_data_validation(dv); dv.add(f"K{a}:K{z}")
ws.freeze_panes = "B6"
ws.conditional_formatting.add(f"K{a}:K{z}", CellIsRule(operator="equal", formula=['"Order placed"'], fill=fill("CFE6D9")))

# ---------------------------------------------------------------- Indonesia sales
ws = sheet("Indonesia sales", "The four Indonesian Cup of Excellence sales", "Main sale only, without the smaller National Winner lots. The organiser lists no sale for 2024 or 2025.", [34, 14, 14, 14, 14, 4])
head(ws, 4, ["Measure", "2021", "2022", "2023", "2026"], right=(1, 2, 3, 4))
years = {2: 2021, 3: 2022, 4: 2023, 5: 2026}
I = lambda y: f'{LO["country"]},"Indonesia",{LO["year"]},{y},{LO["auction"]},"Cup of Excellence"'
rows = [("Lots sold", lambda c, y: f"=COUNTIFS({I(y)})", "0"), ("Pounds sold", lambda c, y: f"=SUMIFS({LO['weight_lb']},{I(y)})", "#,##0"),
        ("Value, US$", lambda c, y: f"=SUMIFS({LO['total_usd']},{I(y)})", "$#,##0"), ("Average price per pound", lambda c, y: f"={c}7/{c}6", "$#,##0.00"),
        ("Top price per pound", lambda c, y: f"=_xlfn.MAXIFS({LO['price_usd_lb']},{I(y)})", "$#,##0.00"),
        ("West Java share of value", lambda c, y: f'=SUMIFS({LO["total_usd"]},{I(y)},{LO["province"]},"West Java")/{c}7', "0%"),
        ("Aceh share of value", lambda c, y: f'=SUMIFS({LO["total_usd"]},{I(y)},{LO["province"]},"Aceh")/{c}7', "0%"),
        ("Lots with experimental processing", lambda c, y: f'=COUNTIFS({I(y)},{LO["method"]},"Experimental")', "0"),
        ("Share bought by Wataru & Co.", lambda c, y: f'=SUMIFS({PU["est_spend_usd"]},{PU["country"]},"Indonesia",{PU["year"]},{y},{PU["auction"]},"Cup of Excellence",{PU["buyer"]},"Wataru & Co.")/{c}7', "0%"),
        ("Share bought by Indonesian companies", lambda c, y: f'=SUMIFS({PU["est_spend_usd"]},{PU["country"]},"Indonesia",{PU["year"]},{y},{PU["auction"]},"Cup of Excellence",{PU["home_country"]},"Indonesia")/{c}7', "0%")]
for r, (n, fn, f) in enumerate(rows, 5):
    put(ws, r, 1, n)
    for c, y in years.items():
        put(ws, r, c, fn(L(c), y), f)
put(ws, 16, 1, "Indonesian companies are those whose home country is published. Some buyers have no known home.", rule=False).font = F(color="5A665F", italic=True)
ch = BarChart(); ch.title, ch.width, ch.height, ch.roundedCorners, ch.legend, ch.gapWidth = "Average price per pound, US$", 17, 8, False, None, 60
ch.add_data(Reference(ws, min_col=1, max_col=5, min_row=8), from_rows=True, titles_from_data=True); ch.set_categories(Reference(ws, min_col=2, max_col=5, min_row=4))
ch.series[0].graphicalProperties = GraphicalProperties(solidFill=GREEN); ch.title = "Average price per pound, US$"; ch.title.overlay = False
ch.y_axis.majorGridlines.spPr = GraphicalProperties(); ch.y_axis.majorGridlines.spPr.line.solidFill = "DDE5E0"; ch.x_axis.delete = ch.y_axis.delete = False; ch.y_axis.number_format = "$0"; ws.add_chart(ch, "A18")

# ---------------------------------------------------------------- exports
crops = [r["crop"] for r in D["q_crop_summary"]]
ws = sheet("Exports", "Indonesian exports by crop and destination", "Source: UN Comtrade, as reported by Indonesia. Choose a crop in the yellow cell to see where it goes.", [34, 15, 15, 15, 15, 15, 14, 14])
head(ws, 4, ["Exports, US$ million", "2021", "2022", "2023", "2024", "2025", "Since 2021", "EU share 2025"], right=range(1, 8))
E = lambda crop, y, extra: f'SUMIFS({EX["fob_usd"]},{EX["crop"]},{crop},{EX["year"]},{y},{extra})'
for r, c in enumerate(crops, 5):
    put(ws, r, 1, c)
    for k, y in enumerate(range(2021, 2026), 2):
        put(ws, r, k, "=" + E(f"$A{r}", y, f'{EX["partner"]},"World"') + "/1000000", "#,##0.0")
    put(ws, r, 7, f"=IF(B{r}=0,0,F{r}/B{r}-1)", "+0%;-0%;0%")
    put(ws, r, 8, f'=IF(F{r}=0,0,{E(f"$A{r}", 2025, EX["region"] + chr(44) + chr(34) + "EU" + chr(34))}/1000000/F{r})', "0%")
e = 5 + len(crops)
put(ws, e, 1, "All eight crops", bold=True)
for k in range(2, 7):
    put(ws, e, k, f"=SUM({L(k)}5:{L(k)}{e - 1})", "#,##0.0", bold=True)
put(ws, e, 7, f"=F{e}/B{e}-1", "+0%;-0%;0%", bold=True)
t = e + 3
put(ws, t, 1, "Crop to look at", bold=True, rule=False); put(ws, t, 2, "Coffee", inp=True, rule=False)
ws.merge_cells(start_row=t, start_column=2, end_row=t, end_column=4)
dv = DataValidation(type="list", formula1=f"=$A$5:$A${e - 1}", allow_blank=False); ws.add_data_validation(dv); dv.add(f"B{t}")
head(ws, t + 1, ["Top 10 destinations in 2025", "US$ million", "Share", "2021, US$ m", "Region", "US$ per kg"], right=(1, 2, 3, 5))
# helper column on the data tab ranks the chosen crop
wx["G1"] = "rank_value"; wx["G1"].font, wx["G1"].fill = F(bold=True, color="FFFFFF"), fill(DEEP)
for r in range(2, n_exp + 1):
    wx[f"G{r}"] = f"=IF(AND(A{r}=2025,B{r}=Exports!$B${t},C{r}<>\"World\"),E{r}+ROW()/1000000,0)"
    wx[f"G{r}"].font, wx[f"G{r}"].number_format = F(), "#,##0"
RV = f"d_exports!$G$2:$G${n_exp}"
for k in range(1, 11):
    r = t + 1 + k
    hit = f"MATCH(LARGE({RV},{k}),{RV},0)"
    put(ws, r, 1, f"=IF(LARGE({RV},{k})=0,\"\",INDEX({EX['partner']},{hit}))")
    put(ws, r, 2, f'=IF(A{r}="",0,INDEX({EX["fob_usd"]},{hit})/1000000)', "#,##0.0;-#,##0.0;-")
    put(ws, r, 3, f"=IF(A{r}=\"\",0,B{r}/INDEX($F$5:$F${e - 1},MATCH($B${t},$A$5:$A${e - 1},0)))", "0%;-0%;-")
    put(ws, r, 4, f'=IF(A{r}="",0,{E(f"$B${t}", 2021, EX["partner"] + f",A{r}")}/1000000)', "#,##0.0;-#,##0.0;-")
    put(ws, r, 5, f'=IF(A{r}="","",INDEX({EX["region"]},{hit}))')
    put(ws, r, 6, f'=IF(A{r}="",0,IFERROR(INDEX({EX["fob_usd"]},{hit})/INDEX({EX["net_kg"]},{hit}),0))', "$#,##0.00;-$#,##0.00;-")
v = t + 14
head(ws, v, ["Coffee, US$ million", "2021", "2022", "2023", "2024", "2025"], right=range(1, 6))
put(ws, v + 1, 1, "EU countries"); put(ws, v + 2, 1, "Rest of the world"); put(ws, v + 3, 1, "EU share")
for k, y in enumerate(range(2021, 2026), 2):
    put(ws, v + 1, k, "=" + E('"Coffee"', y, f'{EX["region"]},"EU"') + "/1000000", "#,##0.0")
    put(ws, v + 2, k, f"={L(k)}5-{L(k)}{v + 1}", "#,##0.0")
    put(ws, v + 3, k, f"={L(k)}{v + 1}/{L(k)}5", "0%")
ch = BarChart(); ch.grouping, ch.overlap, ch.gapWidth, ch.width, ch.height, ch.roundedCorners = "stacked", 100, 60, 19, 8.5, False
ch.add_data(Reference(ws, min_col=1, max_col=6, min_row=v + 1, max_row=v + 2), from_rows=True, titles_from_data=True); ch.set_categories(Reference(ws, min_col=2, max_col=6, min_row=v))
for s, c in zip(ch.series, (AMBER, GREEN)):
    s.graphicalProperties = GraphicalProperties(solidFill=c)
ch.title = "Indonesian coffee exports, US$ million"; ch.title.overlay = False; ch.legend.position, ch.legend.overlay = "b", False
ch.y_axis.majorGridlines.spPr = GraphicalProperties(); ch.y_axis.majorGridlines.spPr.line.solidFill = "DDE5E0"; ch.x_axis.delete = ch.y_axis.delete = False; ch.y_axis.number_format = "#,##0"; ws.add_chart(ch, f"A{v + 6}")

# ---------------------------------------------------------------- sensors
ws = sheet("Sensors", "Is the sensor telling the truth, or only online?", "Change the yellow limits to see how many hours the rule would hold back. Hourly averages from a farm with LoRaWAN soil sensors, 2023.", [36, 15, 15, 15, 15, 16])
put(ws, 4, 1, "Hold a reading if moisture is under (%)"); put(ws, 4, 2, 2, "0.0", inp=True)
put(ws, 5, 1, "and conductivity is at or under"); put(ws, 5, 2, 0, "0", inp=True)
wsoil["G1"] = "held"; wsoil["G1"].font, wsoil["G1"].fill = F(bold=True, color="FFFFFF"), fill(DEEP)
for r in range(2, n_soil + 1):
    wsoil[f"G{r}"] = f"=IF(AND(C{r}<Sensors!$B$4,E{r}<=Sensors!$B$5),1,0)"
    wsoil[f"G{r}"].font = F()
H = f"d_soil!$G$2:$G${n_soil}"
head(ws, 7, ["Soil sensor", "Hours reported", "Hours held", "Share passing", "Average moisture, all", "Average moisture, passed"], right=range(1, 6))
for r, ln in enumerate((1, 2, 3), 8):
    put(ws, r, 1, f"Line {ln}")
    put(ws, r, 2, f"=COUNTIFS({SO['line']},{ln})", "#,##0"); put(ws, r, 3, f"=SUMIFS({H},{SO['line']},{ln})", "#,##0;-#,##0;-")
    put(ws, r, 4, f"=IF(B{r}=0,0,1-C{r}/B{r})", "0.0%")
    put(ws, r, 5, f"=AVERAGEIFS({SO['moisture']},{SO['line']},{ln})", "0.0"); put(ws, r, 6, f"=IFERROR(AVERAGEIFS({SO['moisture']},{SO['line']},{ln},{H},0),0)", "0.0")
put(ws, 11, 1, "All lines", bold=True); put(ws, 11, 2, "=SUM(B8:B10)", "#,##0", bold=True); put(ws, 11, 3, "=SUM(C8:C10)", "#,##0", bold=True); put(ws, 11, 4, "=1-C11/B11", "0.0%", bold=True)
put(ws, 12, 1, "Without the rule, line 1 looks much drier than it was. Counts here are hours; the dashboard counts single readings.", rule=False).font = F(color="5A665F", italic=True)
head(ws, 15, ["Device uptime (from SQL)", "Season", "Readings", "Uptime", "Longest gap, hours", "Status"], right=(1, 2, 3, 4))
put(ws, 14, 1, "Uptime target"); put(ws, 14, 2, 0.95, "0%", inp=True)
for r, h in enumerate(D["q_device_health"], 16):
    put(ws, r, 1, h["kind"] + (f" line {h['line']}" if h["line"] else "")); put(ws, r, 2, str(h["season"])).alignment = Alignment(horizontal="right")
    put(ws, r, 3, h["readings"], "#,##0"); put(ws, r, 4, h["uptime"], "0.0%"); put(ws, r, 5, h["longest_gap_h"], "#,##0.0")
    put(ws, r, 6, f'=IF(D{r}>=$B$14,"On target","Below target")')
g = 16 + len(D["q_device_health"])
ws.conditional_formatting.add(f"F16:F{g - 1}", CellIsRule(operator="equal", formula=['"Below target"'], font=Font(name="Arial", size=10, color="8A5310", bold=True)))
head(ws, g + 2, ["Irrigation line, 2023", "Water planned", "Water delivered", "Gap, points", "Median moisture %"], right=range(1, 5))
for r, w in enumerate(D["q_water_plan"], g + 3):
    put(ws, r, 1, f"Line {w['line']}"); put(ws, r, 2, w["planned"], "0%"); put(ws, r, 3, w["delivered"], "0%"); put(ws, r, 4, f"=(C{r}-B{r})*100", "0;-0;-"); put(ws, r, 5, w["median_moisture"], "0.0")

# ---------------------------------------------------------------- settlement
tst = D["q_settlement_test"][0]
ws = sheet("Settlement", "Could a rupiah token pay for a coffee lot today?", "Real IDRX payments on the Base network, 17 November to 17 December 2026. Bots, trading, scams and dust are already left out.", [44, 18, 18, 18, 4])
put(ws, 4, 1, "Lot value to test (US$)"); put(ws, 4, 2, 4797.01, "$#,##0", inp=True)
put(ws, 5, 1, "The smallest lot in the December sale was US$4,797 and the largest US$30,349.", rule=False).font = F(color="5A665F", italic=True)
head(ws, 7, ["Measure", "Value"], right=(1,))
S = [("Payments in the period", f"=COUNT({PA['usd']})", "#,##0"), ("Total value, US$", f"=SUM({PA['usd']})", "$#,##0"), ("Largest payment, US$", f"=MAX({PA['usd']})", "$#,##0"),
     ("Median payment, US$", f"=MEDIAN({PA['usd']})", "$#,##0.00"), ("Payments at least as large as your lot", f'=COUNTIFS({PA["usd"]},">="&B4)', "0"), ("Share of payments", "=B12/B8", "0.0%")]
for r, (n, f, x) in enumerate(S, 8):
    put(ws, r, 1, n); put(ws, r, 2, f, x)
put(ws, 14, 1, "IDRX in circulation on all chains, US$"); put(ws, 14, 2, tst["idrx_in_circulation_usd"], "$#,##0")
put(ws, 15, 1, "Value of the 1 December coffee sale, US$"); put(ws, 15, 2, "='Indonesia sales'!E7", "$#,##0", link=True)
put(ws, 16, 1, "The sale as a share of all IDRX", bold=True); put(ws, 16, 2, "=B15/B14", "0%", bold=True)
head(ws, 19, ["Payment size", "From US$", "Payments", "Value, US$"], right=(1, 2, 3))
for r, (n, lo, hi) in enumerate([("Under $1", 0, 1), ("$1 to $10", 1, 10), ("$10 to $100", 10, 100), ("$100 to $1,000", 100, 1000), ("Over $1,000", 1000, None)], 20):
    q = f'{PA["usd"]},">="&B{r}' + (f',{PA["usd"]},"<"&B{r + 1}' if hi else "")
    put(ws, r, 1, n); put(ws, r, 2, lo, "$#,##0"); put(ws, r, 3, f"=COUNTIFS({q})", "#,##0"); put(ws, r, 4, f"=SUMIFS({PA['usd']},{q})", "$#,##0")
put(ws, 25, 1, "Total", bold=True); put(ws, 25, 3, "=SUM(C20:C24)", "#,##0", bold=True); put(ws, 25, 4, "=SUM(D20:D24)", "$#,##0", bold=True)
head(ws, 28, ["All transfers by type (from SQL)", "Transfers", "Share", "Value, US$"], right=(1, 2, 3))
for r, x in enumerate(D["q_transfer_mix"], 29):
    put(ws, r, 1, x["transfer_type"]); put(ws, r, 2, x["transfers"], "#,##0"); put(ws, r, 3, f"=B{r}/SUM($B$29:$B${28 + len(D['q_transfer_mix'])})", "0%"); put(ws, r, 4, x["usd"], "$#,##0")

# ---------------------------------------------------------------- KPI dictionary
ws = sheet("KPI dictionary", "One definition for each number", "The measures I would agree on in week 1. 'In this project' shows where a public stand-in already works.", [28, 50, 44, 22, 14, 34])
head(ws, 4, ["Measure", "Definition", "How to calculate", "Team", "Refresh", "In this project"])
K = [("Active buyers", "Companies with at least one paid order in the last 90 days", "Count of buyers with a paid order, 90 days", "Marketplace", "Weekly", "Sales only, see Indonesia sales"),
     ("Returning buyer share", "Buyers in this period who also bought in an earlier one", "Returning buyers / all buyers in the period", "Growth", "Monthly", "Yes: 29% in December 2026"),
     ("Win-back list", "Past buyers with no order this season who still buy elsewhere", "Past buyers minus current buyers, kept if active at other origins", "Growth", "Each sale", "Yes: Call list"),
     ("Average price per pound", "Money paid divided by weight sold, not the average of prices", "Sum of order value / sum of pounds", "Marketplace", "Each sale", "Yes: $32.63 in December 2026"),
     ("Price against estimate", "How far a lot sold from what its score and size suggest", "Sold price / model price - 1", "Marketplace", "Each sale", "Yes: Price a lot"),
     ("Active farmers", "Farmers who listed or delivered in the last 90 days", "Count of farmers with a listing or delivery, 90 days", "Operations", "Weekly", "Needs internal data"),
     ("One-country risk", "Share of a crop's sales that go to its largest destination", "Largest destination value / total. Over 60% is a risk", "Supply chain", "Monthly", "Yes: Exports"),
     ("Traceability coverage", "Lots sold with complete proof of origin", "Lots with plot, harvest date and weight / all lots sold", "Traceability", "Weekly", "Needs internal data"),
     ("Sensor uptime", "Share of expected readings that arrived", "Readings received / readings expected from first to last", "Sensor network", "Daily", "Yes: Sensors"),
     ("Reading pass rate", "Share of readings that are possible, changing, on time and in line with neighbours", "Readings passing all checks / readings received", "Sensor network", "Daily", "Yes: 83% of soil readings"),
     ("Time to alarm", "Minutes between the first bad reading and the alert", "Alarm time - first bad reading time", "Sensor network", "Each event", "Yes: 3 hours, with no false alarms"),
     ("Real payment value", "Token value paid from one wallet to another, without bots, trading, scams, dust or repeats", "Sum of transfers labelled Payment in sql/05_settlement.sql", "Finance", "Daily", f"Yes: ${D['q_settlement_test'][0]['wallet_30d_usd']:,.0f} in 30 days"),
     ("Bot share", "Share of transfers made by wallets that one wallet funds and drains", "Transfers labelled Bot network / all transfers", "Finance", "Daily", "Yes: 51% of transfers"),
     ("Settlement time", "Hours from order accepted to money in the farmer's account", "Payout confirmed time - order accepted time", "Finance", "Weekly", "Needs internal data")]
for r, row in enumerate(K, 5):
    for c, x in enumerate(row, 1):
        put(ws, r, c, x, bold=c == 1, wrap=True)
    ws.row_dimensions[r].height = 32
ws.freeze_panes = "B5"

# ---------------------------------------------------------------- checks
ws = sheet("Checks", "Does the workbook agree with the SQL build?", "The first table recalculates. The second lists the checks run on the raw data.", [52, 18, 18, 16, 4])
head(ws, 4, ["Workbook against SQL", "Workbook", "SQL build", "Result"], right=(1, 2))
tr = {r["year"]: r for r in D["q_indonesia_trend"]}
eu = {r["year"]: r for r in D["q_eu_rule"] if r["crop"] == "Coffee"}
C = [("Lots in the study", f"=COUNT({LO['lot_id']})", D["counts"]["lots"], "#,##0"), ("Auction value, US$", f"=SUM({LO['total_usd']})", D["counts"]["auction_value"], "$#,##0"),
     ("Estimated spend across buyers, US$", f"=SUM({PU['est_spend_usd']})", D["counts"]["auction_value"], "$#,##0"), ("December 2026 sale, US$", "='Indonesia sales'!E7", tr[2026]["value_usd"], "$#,##0"),
     ("December 2026 average price per pound", "='Indonesia sales'!E8", tr[2026]["avg_usd_lb"], "$#,##0.00"), ("Call list spend elsewhere, US$", f"='Call list'!F{z + 1}", sum(r["spend_elsewhere_2025_26"] for r in win), "$#,##0"),
     ("Wataru share of the 2021 sale", "='Indonesia sales'!B13", D["q_indonesia_mix"][0]["wataru_share"], "0.0%"), ("Indonesian companies' share, 2026", "='Indonesia sales'!E14", D["q_indonesia_mix"][3]["indonesian_share"], "0.0%"),
     ("Coffee exports 2025, US$ million", "=Exports!F5", D["q_crop_summary"][0]["usd_m_2025"], "#,##0.0"), ("Coffee to the EU 2025, US$ million", f"=Exports!F{v + 1}", eu[2025]["eu_usd_m"], "#,##0.0"),
     ("Real token payments", "=Settlement!B8", tst["wallet_30d_transfers"], "#,##0"), ("Real payment value, US$", "=Settlement!B9", tst["wallet_30d_usd"], "$#,##0")]
for r, (n, f, x, q) in enumerate(C, 5):
    put(ws, r, 1, n); put(ws, r, 2, f, q, link=True); put(ws, r, 3, x, q); put(ws, r, 4, f'=IF(ABS(B{r}-C{r})<=ABS(C{r})*0.0005,"Match","Check")')
end = 4 + len(C)
put(ws, end + 1, 1, "The call list rows match only while its start year is 2025.", rule=False).font = F(color="5A665F", italic=True)
ws.conditional_formatting.add(f"D5:D{end}", FormulaRule(formula=['D5="Check"'], fill=fill("F6D9B5")))
head(ws, end + 4, ["Raw data check", "Result", "Detail", ""])
for r, c in enumerate(sorted(D["checks"], key=lambda c: c["result"] == "PASS"), end + 5):
    put(ws, r, 1, c["name"], wrap=True); put(ws, r, 2, {"PASS": "Passed", "REVIEWED": "Reviewed"}[c["result"]]); ws.cell(r, 3, c["detail"]).font = F()

# ---------------------------------------------------------------- start
ws = sheet("Start", "Field to Ledger: the workbook", "Public data on Indonesian coffee, exports, farm sensors and rupiah payments. By Nishant Vatnal, 17 December 2026.", [46, 20, 60], DEEP)
head(ws, 4, ["Headline number", "Value", "Where it comes from"], right=(1,))
ST = [("December 2026 average price per pound", "='Indonesia sales'!E8", "$#,##0.00", "Indonesia sales"), ("Top price per pound", "='Indonesia sales'!E9", "$#,##0.00", "Indonesia sales"),
      ("West Java share of the sale", "='Indonesia sales'!E10", "0%", "Indonesia sales"), ("Past buyers to call", f"=COUNTA('Call list'!A{a}:A{z})", "0", "Call list"),
      ("Their spend on other origins since 2025, US$", f"='Call list'!F{z + 1}", "$#,##0", "Call list. Shared lots are split equally"), ("What one more cup point adds", "='Price a lot'!B25", "0%", "Price a lot"),
      ("Coffee exports to the EU in 2025, US$ million", f"=Exports!F{v + 1}", "#,##0", "Exports"), ("EU share of coffee exports", f"=Exports!F{v + 3}", "0%", "Exports"),
      ("Hours of soil data the rule holds back", "=Sensors!C11", "#,##0", "Sensors"), ("December sale as a share of all IDRX", "=Settlement!B16", "0%", "Settlement"),
      ("Workbook checks that match the SQL build", f'=COUNTIF(Checks!D5:D{end},"Match")&" of {len(C)}"', None, "Checks")]
for r, (n, f, q, w) in enumerate(ST, 5):
    put(ws, r, 1, n); put(ws, r, 2, f, q, link=True, bold=True).alignment = Alignment(horizontal="right"); put(ws, r, 3, w)
r = 5 + len(ST) + 2
head(ws, r, ["Tab", "Can I edit it?", "What it answers"])
for i, (n, e_, w) in enumerate([("Price a lot", "Yes, 2 cells", "What should this lot sell for?"), ("Call list", "Yes, 3 columns", "Which past buyers should we call first?"), ("Indonesia sales", "No", "How have the four sales changed?"),
                                ("Exports", "Yes, 1 cell", "Where does each crop go, and which rest on one country?"), ("Sensors", "Yes, 3 cells", "How much sensor data should be held back?"),
                                ("Settlement", "Yes, 1 cell", "Are token payments large enough for a lot?"), ("KPI dictionary", "Yes", "What does each measure mean?"), ("Checks", "No", "Does it all add up?"),
                                ("d_ tabs", "No", "The clean data behind the formulas")], r + 1):
    c = put(ws, i, 1, n)
    if n in order:
        c.hyperlink = f"#'{n}'!A1"; c.font = F(color=GREEN, underline="single")
    put(ws, i, 2, e_); put(ws, i, 3, w)
i += 2
c = put(ws, i, 1, "Yellow cell, blue text", inp=True); put(ws, i, 2, "You can change it")
put(ws, i + 1, 1, "Black text"); put(ws, i + 1, 2, "Formula or source value"); put(ws, i + 2, 1, "Green text", link=True); put(ws, i + 2, 2, "Link to another tab")

for ws in wb.worksheets:
    ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0 if ws.title.startswith("d_") else 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True
wb._sheets = [wb[n] for n in order] + [w for w in wb.worksheets if w.title.startswith("d_")]
wb.active = 0
(ROOT / "excel").mkdir(exist_ok=True)
wb.save(ROOT / "excel/field_to_ledger.xlsx")
print("excel/field_to_ledger.xlsx")
