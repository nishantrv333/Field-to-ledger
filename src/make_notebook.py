"""Write and run notebooks/walkthrough.ipynb, so the saved notebook always shows real output."""
from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
    md("# Field to Ledger: six questions in SQL\n\nEach question is one short query on the DuckDB file made by `src/build.py`. All data is public and real."),
    code("from pathlib import Path\nimport duckdb\nimport matplotlib.dates as mdates\nimport matplotlib.pyplot as plt\nimport pandas as pd\n\nroot = Path.cwd() if (Path.cwd() / 'data').exists() else Path.cwd().parent\ncon = duckdb.connect(str(root / 'data/field.duckdb'), read_only=True)\nsql = lambda q: con.execute(q).df()\npd.options.display.float_format = '{:,.2f}'.format\nplt.rcParams.update({'axes.spines.top': False, 'axes.spines.right': False, 'figure.figsize': (7, 3.2), 'font.size': 10})\nGREEN, AMBER, GREY = '#1e7a4c', '#d08a2e', '#a9b4ac'"),
    md("## 1. Who should get the first call?\n\nCompanies that bought Indonesian lots in 2021 to 2023, were not in the December 2026 sale, and still buy from other countries."),
    code("""sql('''
WITH indonesia AS (
    SELECT buyer_id, any_value(buyer) AS buyer, max(year) AS last_bought
    FROM purchases WHERE country = 'Indonesia' GROUP BY buyer_id
), elsewhere AS (
    SELECT buyer_id, count(DISTINCT lot_id) AS lots, sum(est_spend_usd) AS spend_usd
    FROM purchases WHERE country <> 'Indonesia' AND year >= 2025 GROUP BY buyer_id
)
SELECT buyer, last_bought, lots, round(spend_usd) AS spend_usd,
       round(sum(spend_usd) OVER (ORDER BY spend_usd DESC) / sum(spend_usd) OVER (), 2) AS running_share
FROM indonesia JOIN elsewhere USING (buyer_id)
WHERE last_bought < 2026 ORDER BY spend_usd DESC LIMIT 10
''')"""),
    md("Eight companies hold 72% of the spend, so the list is short enough to work by hand."),
    md("## 2. What makes a lot worth more?\n\nCup score against price for all main-sale lots."),
    code("""d = sql("SELECT score, price_usd_lb, weight_lb, country, year FROM lots WHERE auction = 'Cup of Excellence' AND score IS NOT NULL")
fig, ax = plt.subplots()
ax.scatter(d.score, d.price_usd_lb, s=9, color=GREY, alpha=.6, linewidths=0, label='All other sales')
i = d[(d.country == 'Indonesia') & (d.year == 2026)]
ax.scatter(i.score, i.price_usd_lb, s=26, color=AMBER, label='Indonesia, December 2026')
ax.set_yscale('log'); ax.set_yticks([5, 10, 25, 50, 100, 250], ['$5', '$10', '$25', '$50', '$100', '$250']); ax.minorticks_off()
ax.set_xlabel('Cup score'); ax.set_title('Price per pound climbs with cup score', loc='left'); ax.legend(frameon=False); plt.show()"""),
    code("""import json
m = json.loads((root / 'data/results.json').read_text())['model']
pd.Series({'One more cup point adds': m['per_point'], 'Crossing 90 points adds': m['reach_90'], 'Halving the lot size adds': m['half_size'],
           'Typical miss on unseen lots': m['median_error'], 'Typical miss on the December 2026 sale': m['holdout_error']}).map('{:.0%}'.format)"""),
    md("## 3. Which crops rest on one country?"),
    code("""sql('''
SELECT crop, round(sum(fob_usd) FILTER (partner = 'World') / 1e6, 1) AS usd_m_2025,
       arg_max(partner, fob_usd) FILTER (partner <> 'World') AS largest_buyer,
       round(max(fob_usd) FILTER (partner <> 'World') / sum(fob_usd) FILTER (partner = 'World'), 2) AS its_share
FROM exports WHERE period = 2025 GROUP BY crop ORDER BY its_share DESC
''')"""),
    md("## 4. Can we trust what a sensor says?\n\nThe same sensor, with and without the rule that holds back impossible readings."),
    code("""sql('''
SELECT line, count(*) AS readings,
       count(*) FILTER (moisture < 2 AND conductivity = 0) AS held_back,
       round(avg(moisture), 1) AS average_all,
       round(avg(moisture) FILTER (NOT (moisture < 2 AND conductivity = 0)), 1) AS average_passed
FROM soil GROUP BY line ORDER BY line
''')"""),
    code("""s = sql("SELECT date_trunc('day', ts) AS day, median(moisture) AS moisture FROM soil WHERE line = 1 GROUP BY 1 ORDER BY 1")
s = s.set_index('day').asfreq('D').reset_index()
fig, ax = plt.subplots()
ax.plot(s.day, s.moisture, color=AMBER); ax.axvspan(pd.Timestamp('2023-09-29'), s.day.max(), color='#b3402f', alpha=.12, lw=0)
ax.xaxis.set_major_locator(mdates.MonthLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter('%b'))
ax.set_ylim(0); ax.set_title('Line 1 soil moisture (%): online, but wrong from 29 September', loc='left'); plt.show()"""),
    md("## 5. How much of the on-chain activity is real?\n\nOne wallet funds 151 others with about $40 each. They make small trades for a few days and most send the money back. `sql/05_settlement.sql` finds it by that pattern."),
    code("""sql('''
SELECT transfer_type, count(*) AS transfers, round(sum(usd)) AS usd, round(median(usd), 2) AS median_usd, round(max(usd)) AS largest_usd
FROM transfer_types GROUP BY transfer_type ORDER BY transfers DESC
''')"""),
    code("""d = sql("SELECT ts, usd, transfer_type AS kind FROM transfer_types WHERE usd >= 0.01")
fig, ax = plt.subplots()
for kind, colour, size in [('Trading', GREY, 3), ('Bot network', '#3f74b8', 3), ('Payment', AMBER, 12)]:
    k = d[d.kind == kind]; ax.scatter(k.ts, k.usd, s=size, color=colour, linewidths=0, label=kind)
ax.set_yscale('log'); ax.set_yticks([1, 10, 100, 1000, 10000], ['$1', '$10', '$100', '$1K', '$10K']); ax.minorticks_off()
ax.xaxis.set_major_locator(mdates.WeekdayLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter('%d %b'))
ax.set_title('The blue band is one bot', loc='left'); ax.legend(frameon=False, ncols=3, loc='lower center', bbox_to_anchor=(.5, -.32)); plt.show()"""),
    md("Only 200 of 7,544 transfers look like real payments. Another 477 are a scam: empty transfers to copycat addresses."),
    md("## 6. Can one coffee lot be followed through all three sources?"),
    code("""sql('''
SELECT lot, district, price_usd_lb, estimate_usd_lb, station_km, payments_as_large
FROM q_trace ORDER BY price_usd_lb DESC LIMIT 8
''')"""),
    md("No winning farm has a live WeatherXM station within 25 km. The closest is 46 km away."),
    md("## Are the numbers right?"),
    code("sql('SELECT result, count(*) AS checks FROM data_checks GROUP BY result')"),
    code("pd.options.display.max_colwidth = 120\nsql(\"SELECT check_name, detail FROM data_checks WHERE result = 'REVIEWED'\")"),
]
nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}, "language_info": {"name": "python"}})
for i, c in enumerate(nb.cells):
    c["id"] = f"cell-{i:02d}"
NotebookClient(nb, timeout=120, resources={"metadata": {"path": str(ROOT)}}).execute()
for c in nb.cells:
    c.metadata.pop("execution", None)
(ROOT / "notebooks").mkdir(exist_ok=True)
nbf.write(nb, ROOT / "notebooks/walkthrough.ipynb")
print("notebooks/walkthrough.ipynb")
