# Sources

Everything was read on 17 December 2026. Nothing is simulated.

| Folder | Source | What is here | Terms |
|---|---|---|---|
| `auctions/` | [Alliance for Coffee Excellence results pages](https://allianceforcoffeeexcellence.org/competition-auction-results/) | The result tables from 58 pages, 2021 to 2026. Page text and images were left out | Facts published by the organiser, credited here |
| `auctions/announced_totals.csv` | [Cup of Excellence](https://cupofexcellence.org/cup-of-excellence/), [Instagram](https://www.instagram.com/p/Dgfj6I_H4KY/), [Global Coffee Report](https://www.gcrmag.com/indonesia-cup-of-excellence-auction-results/) | Four published sale totals, used as a check | Credited facts |
| `trade/` | [UN Comtrade](https://comtradeplus.un.org/) | Indonesian exports of eight crops by destination, 2021 to 2025 | Credit "UN Comtrade". Ask the UN before redistributing in bulk |
| `prices/usda_indonesia_coffee_2026.md` | [USDA Coffee Annual, ID2026-0021](https://www.fas.usda.gov/data/gain-report/2026/05/Coffee%20Annual_Jakarta_Indonesia_ID2026-0021.pdf) | Arabica spot price in Medan and the rupiah rate, by month | US government work |
| `prices/fred_world_prices.csv` | [FRED](https://fred.stlouisfed.org/series/PCOFFOTMUSDM), IMF primary commodity prices | World coffee and cocoa prices | Credit FRED and the IMF |
| `sensors/` | [University of Parma LoRaWAN dataset](https://doi.org/10.17632/h8sfcf9487.2) | Soil and water meters 2023, air 2023 to 2025, from a tomato farm in Italy | CC BY 4.0 |
| `network/` | [WeatherXM public explorer](https://explorer.weatherxm.com/) | Claimed and active weather stations by model and map cell | Public API |
| `onchain/` | [Blockscout, Base network](https://base.blockscout.com/token/0x18Bc5bcC660cf2B9cE3cd51a404aFe1a0cBD3C22) | Every IDRX transfer on Base, 17 November to 17 December 2026 | Public blockchain data |
| `places/farm_districts.csv` | District names from the results pages | Centre of each farm district, rounded to 0.1 degree | Approximate, for distance only |
| `../maps.json` | [Natural Earth](https://www.naturalearthdata.com/) through the world-atlas package | Simplified country shapes | Public domain |
| In `src/build.py` | [Yahoo Finance, USD/IDR](https://finance.yahoo.com/quote/IDR%3DX/history/) | One rate: 18,425 rupiah to the dollar | Credited fact |

## Notes on the data

- **Indonesia 2024 and 2025.** The 2024 page gives a planned auction date of 21 March 2025 but no results. The organiser's index lists Indonesian sales for 2021, 2022, 2023 and 2026 only.
- **Ethiopia 2022 and Mexico 2023.** 33 lots have a weight that does not fit their price and total. I recomputed the weight from the other two.
- **Soil data for 2024 and 2025** exists in the Parma dataset but was too large for my download route, so only 2023 is used.
- **IDRX supply.** The top 50 balances on the explorer add up to more than the supply it reports for Base, so I do not report who holds the token.
