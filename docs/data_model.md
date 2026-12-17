# Data model and method

## Tables

| Table | One row is | Key | Rows |
|---|---|---|---|
| `lots` | One auction lot | `lot_id` | 1,864 |
| `purchases` | One buyer's part of one lot | `lot_id`, `buyer_id` | 2,935 |
| `buyers` | One company | `buyer_id` | 843 |
| `exports` | One crop, destination and year | `period`, `hs_code`, `partner_code` | 2,367 |
| `soil`, `water`, `air` | One sensor reading | `line`, `ts` | 47,894 / 50,733 / 37,609 |
| `network_cells` | One map cell of weather stations | cell | 8,608 |
| `transfer_types` | One token transfer, with its type | `tx_hash`, `log_index` | 7,544 |
| `farm_districts` | One farm district with its centre | `match` | 16 |
| `data_checks` | One check | `check_name` | 22 |

Tables starting `q_` are the answers. Each is made by one query in `sql/`.

## Rules that shape the results

- **Buyer names.** Results pages are typed by hand. `src/buyers.py` splits group purchases and merges 1,275 spellings into 843 companies.
- **Shared lots.** The split between group members is not published. Value is divided equally, so spend per company is an estimate.
- **Past buyer.** Bought any Indonesian lot in 2021 to 2023, including the smaller National Winner lots.
- **Price model.** Log price on cup score, a step at 90 points, log lot size and a level for each sale. 1,651 lots, R² 0.82. The typical miss is 19% on unseen lots (ten-fold test). On the December 2026 sale, held out except for its overall price level, it is 10%.
- **Impossible soil reading.** Moisture under 2% with zero conductivity. Living soil under irrigation does not do this; a sensor in the air does.
- **Uptime.** Readings received against readings expected between a device's first and last reading.
- **Bot network.** A wallet that sends money to at least 50 wallets and gets it back from them, plus those wallets. Found by the pattern, with no fixed address. It is an inference: the pattern looks automated, but the owner is unknown.
- **Copycat scam.** An empty transfer to an address that shares its first three and last three characters with one the sender really used.
- **Payment.** What is left after bots, trading, issuing, scams, amounts under one cent, and money passed straight on within 24 hours. Some may still be one person moving their own money.
- **Nearest station.** Great-circle distance from the centre of the farm's district (to about 10 km) to the closest active WeatherXM station. Government and private stations are not counted.

## Putting a company's own data in

| Public stand-in | Replace with | Join on |
|---|---|---|
| `lots` | Marketplace listings and orders | order ID |
| `purchases`, `buyers` | Order lines and buyer accounts | buyer ID |
| `exports` | Shipments by destination | shipment ID |
| `soil`, `water`, `air` | Sensor messages | device ID and time |
| `transfer_types` | Stablecoin transfers and payouts | transaction hash, order ID |

The checks, the price model, the alarm rule and the dashboard then run as they are.
