# Power BI starter kit

There is no `.pbix` here. I built the data model, measures and theme on Linux, where Power BI Desktop does not run, so the DAX has not been run yet. The expected values below let you check it in a few minutes.

## Set up

1. Get data, Text/CSV, and load `lots`, `purchases`, `buyers`, `exports`, `soil_hourly` and `transfer_types` from `data/clean`.
2. View, Themes, Browse, and pick `theme.json`.
3. Create these relationships (one to many, single direction):
   - `lots[lot_id]` to `purchases[lot_id]`
   - `buyers[buyer_id]` to `purchases[buyer_id]`
4. Add two what-if parameters: `Cup Score` (87 to 92, step 0.25) and `Lot lb` (33 to 1500, step 1).
5. Paste the measures from `measures.dax`.

## Check it

| Filter | Measure | Expected |
|---|---|---|
| Country Indonesia, year 2026 | Auction Value | $291,323 |
| Country Indonesia, year 2026 | Average Price per lb | $32.63 |
| Country Indonesia, year 2026 | Returning Buyers / Buyers | 12 of 42 (29%) |
| None | Buyers to Call | 28 |
| Coffee, period 2025 | Export Value | $2,500M |
| Coffee, period 2025 | EU Export Share | 30% |
| Cocoa beans, period 2025 | Largest Destination Share | 98% |
| None | Reading Pass Rate | 83% |
| None | Real Payments / Real Payment Value | 200 / $157,254 |
| None | Bot Share / Scam Transfers | 51% / 477 |
| Cup Score 88.5, Lot lb 330 | Estimated Price per lb | $31.14 |

## Pages

| Page | Who it is for | Visuals |
|---|---|---|
| Overview | CEO | Five cards, price per pound by sale, buyers to call |
| Buyers | Growth | Call list table, returning share by origin, spend by home country |
| Pricing | Marketplace | What-if estimate, price by score band, province share |
| Exports | Partnerships | EU against the rest, largest destination share by crop |
| Sensors | Operations | Moisture by line, pass rate, readings held back |
| On-chain | Finance | Payments by day and size, bot share, scam transfers |

The same files open in Tableau without changes.
