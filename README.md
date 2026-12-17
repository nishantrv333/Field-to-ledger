# Field to Ledger

**Trade, farm sensor and on-chain data in one interactive dashboard.** Real public data on Indonesian coffee, eight export crops, soil sensors and a rupiah stablecoin.

**[Open the dashboard](https://nishantrv333.github.io/field-to-ledger/)**

[![build](https://github.com/nishantrv333/field-to-ledger/actions/workflows/build.yml/badge.svg)](https://github.com/nishantrv333/field-to-ledger/actions/workflows/build.yml)

![The first screen: farms, the only live station and one coffee lot followed through three sources](docs/img/preview.png)

## What to try

| Screen | Do this | What you learn |
|---|---|---|
| Trace | Step through 28 coffee lots | No winning farm has a live weather station within 25 km |
| Buyers | Drag the number of calls | The top 8 of 28 lapsed buyers hold 72% of the spend |
| Price | Play "Beat the model" | One more cup point adds about 33% to the price |
| Exports | Press play, then change the crop | 98% of cocoa goes to one country |
| Sensors | Tune the alarm, then place stations | Under 5% for 2 hours catches the fault in 3 hours with no false alarms |
| On-chain | Remove the bot | One wallet is behind 51% of transfers. Only 200 of 7,544 look like real payments |
| Plan | Copy it | Your choices become a list of actions |

## In the repo

| Path | What it is |
|---|---|
| `docs/index.html` | The dashboard, a single file |
| `sql/` | Six SQL files: buyers, pricing, exports, sensors, settlement, and the join across all three sources |
| `src/` | Python that cleans the data and builds everything |
| `excel/field_to_ledger.xlsx` | Workbook with about 10,000 live formulas |
| `notebooks/walkthrough.ipynb` | Six questions as short queries |
| `powerbi/` | DAX measures, theme and page plan |
| `tests/recheck.py` | Recomputes the main numbers from the raw files without the project code |
| `docs/data_model.md` | Tables, rules and how to swap in a company's own data |
| `data/raw/SOURCES.md` | Every source and its terms |

## How it works

```mermaid
flowchart LR
  A[Trade] --> D[Python cleaning]
  B[Sensors] --> D
  C[On-chain] --> D
  D --> E[(DuckDB)]
  E --> F[6 SQL files]
  F --> G[22 data checks]
  G --> H[Dashboard, Excel, notebook]
```

```bash
pip install -r requirements.txt
python src/build.py            # clean, load, query, check
python tests/recheck.py        # independent recheck
python src/make_dashboard.py
python src/make_workbook.py
python src/make_notebook.py
```

## Limits

- Auction coffee is the top of the market, not what an average farmer receives.
- Companies that share a lot are given equal parts, so spend is an estimate.
- The soil sensors are on a farm in Italy. The failure pattern carries over, the soil values do not.
- "Live station" means one on WeatherXM, a public network. Other networks are not counted.
- The bot is identified by its pattern. Its owner is unknown.

Built by Nishant Vatnal. [LinkedIn](https://www.linkedin.com/in/nishant-vatnal) · [GitHub](https://github.com/nishantrv333)

Real public data. Not linked to any company shown.
