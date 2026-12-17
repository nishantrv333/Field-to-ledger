-- SETTLEMENT: can a rupiah stablecoin carry farm trade? IDRX on the Base chain, 30 days.

-- Bot networks: a wallet that sends money to at least 50 wallets and gets it back from them.
-- Found by the pattern, not by a hard-coded address.
CREATE OR REPLACE TABLE bot_hubs AS
WITH priced AS (SELECT *, count(*) OVER (PARTITION BY tx_hash) AS legs FROM transfers WHERE amount_idr > 0),
     direct AS (SELECT DISTINCT from_addr, to_addr FROM priced
                WHERE legs = 1 AND from_addr NOT IN (SELECT address FROM address_labels) AND to_addr NOT IN (SELECT address FROM address_labels))
SELECT a.from_addr AS hub, count(*) AS round_trips
FROM direct a JOIN direct b ON a.from_addr = b.to_addr AND a.to_addr = b.from_addr
GROUP BY a.from_addr HAVING count(*) >= 50;

CREATE OR REPLACE TABLE bot_wallets AS
SELECT hub AS wallet FROM bot_hubs
UNION
SELECT CASE WHEN t.from_addr = h.hub THEN t.to_addr ELSE t.from_addr END
FROM transfers t JOIN bot_hubs h ON h.hub IN (t.from_addr, t.to_addr)
WHERE t.amount_idr > 0 AND t.from_addr NOT IN (SELECT address FROM address_labels) AND t.to_addr NOT IN (SELECT address FROM address_labels);

-- Copycat addresses: an empty transfer to an address that starts and ends like one the sender really dealt with.
-- The scam hopes the sender later copies the wrong address from their history ("address poisoning").
CREATE OR REPLACE TABLE copycat AS
WITH real AS (SELECT DISTINCT from_addr AS me, to_addr AS other FROM transfers WHERE amount_idr > 0
              UNION SELECT DISTINCT to_addr, from_addr FROM transfers WHERE amount_idr > 0)
SELECT DISTINCT t.tx_hash, t.log_index, t.from_addr AS target
FROM transfers t JOIN real r ON r.me = t.from_addr AND r.other <> t.to_addr
 AND left(r.other, 5) = left(t.to_addr, 5) AND right(r.other, 3) = right(t.to_addr, 3)
WHERE t.amount_idr = 0;

-- One label per transfer, first match wins.
--   Copycat scam        empty transfer to a look-alike address
--   Empty or dust       under one US cent
--   Bot network         any transaction that involves a bot wallet
--   Issued or redeemed  the token issuer is on one side
--   Trading             a pool, router or exchange is involved, or the money hops more than once in one transaction
--   Passed on           the same money moving again within 24 hours (within 2% of what the sender just received)
--   Payment             everything else
CREATE OR REPLACE TABLE transfer_types AS
WITH legs AS (
    SELECT t.*, count(*) OVER (PARTITION BY tx_hash) AS legs, t.amount_idr / (SELECT idr_per_usd FROM settlement_rate) AS usd,
           bool_or(t.from_addr IN (SELECT wallet FROM bot_wallets) OR t.to_addr IN (SELECT wallet FROM bot_wallets)) OVER (PARTITION BY tx_hash) AS bot
    FROM transfers t),
first_pass AS (
    SELECT l.*, CASE WHEN c.tx_hash IS NOT NULL THEN 'Copycat scam'
                     WHEN l.usd < 0.01 THEN 'Empty or dust'
                     WHEN l.bot THEN 'Bot network'
                     WHEN f.kind = 'issuer' OR t.kind = 'issuer' THEN 'Issued or redeemed'
                     WHEN f.kind IN ('trading', 'exchange') OR t.kind IN ('trading', 'exchange') OR l.legs > 1 THEN 'Trading'
                     ELSE 'Payment' END AS kind
    FROM legs l LEFT JOIN copycat c USING (tx_hash, log_index) LEFT JOIN address_labels f ON f.address = l.from_addr LEFT JOIN address_labels t ON t.address = l.to_addr)
SELECT p.* EXCLUDE (kind, bot),
       CASE WHEN p.kind = 'Payment' AND EXISTS (
                SELECT 1 FROM first_pass q WHERE q.kind = 'Payment' AND q.to_addr = p.from_addr
                  AND q.ts < p.ts AND q.ts > p.ts - INTERVAL 24 HOUR AND abs(q.usd / p.usd - 1) < 0.02)
            THEN 'Passed on' ELSE p.kind END AS transfer_type
FROM first_pass p;

-- Copycat scams in one line
CREATE OR REPLACE TABLE q_copycat AS
SELECT count(*) AS transfers, count(DISTINCT target) AS wallets_targeted FROM copycat;

-- The bot network in one line
CREATE OR REPLACE TABLE q_bot AS
SELECT (SELECT count(*) FROM bot_wallets) AS wallets, count(*) AS transfers, round(count(*) / (SELECT count(*) FROM transfers), 4) AS share_of_transfers,
       round(sum(usd)) AS usd, round(median(usd), 1) AS median_usd, min(ts) AS first_seen, max(ts) AS last_seen
FROM transfer_types WHERE transfer_type = 'Bot network';

CREATE OR REPLACE TABLE q_transfer_mix AS
SELECT transfer_type, count(*) AS transfers, round(count(*) / sum(count(*)) OVER (), 4) AS share, round(sum(usd)) AS usd,
       round(median(usd), 2) AS median_usd, round(max(usd)) AS largest_usd
FROM transfer_types GROUP BY 1 ORDER BY transfers DESC;

CREATE OR REPLACE TABLE q_wallet_daily AS
SELECT ts::DATE AS day, count(*) AS transfers, round(sum(usd)) AS usd FROM transfer_types
WHERE transfer_type = 'Payment' GROUP BY 1 ORDER BY 1;

CREATE OR REPLACE TABLE q_wallet_sizes AS
SELECT CASE WHEN usd < 1 THEN '1. Under $1' WHEN usd < 10 THEN '2. $1 to $10' WHEN usd < 100 THEN '3. $10 to $100'
            WHEN usd < 1000 THEN '4. $100 to $1,000' ELSE '5. Over $1,000' END AS size, count(*) AS transfers, round(sum(usd)) AS usd
FROM transfer_types WHERE transfer_type = 'Payment' GROUP BY 1 ORDER BY 1;

-- The stress test: the 1 December auction against everything the rupiah token did
CREATE OR REPLACE TABLE q_settlement_test AS
SELECT (SELECT sum(total_usd) FROM lots WHERE country = 'Indonesia' AND year = 2026) AS auction_usd,
       (SELECT max(total_usd) FROM lots WHERE country = 'Indonesia' AND year = 2026) AS largest_lot_usd,
       (SELECT total_circulating_all_chains / idr_per_usd FROM idrx_snapshot, settlement_rate) AS idrx_in_circulation_usd,
       (SELECT sum(usd) FROM transfer_types WHERE transfer_type = 'Payment') AS wallet_30d_usd,
       (SELECT max(usd) FROM transfer_types WHERE transfer_type = 'Payment') AS largest_wallet_transfer_usd,
       (SELECT count(*) FROM transfer_types WHERE transfer_type = 'Payment') AS wallet_30d_transfers,
       (SELECT min(total_usd) FROM lots WHERE country = 'Indonesia' AND year = 2026) AS smallest_lot_usd,
       (SELECT count(*) FROM transfer_types WHERE transfer_type = 'Payment'
          AND usd >= (SELECT min(total_usd) FROM lots WHERE country = 'Indonesia' AND year = 2026)) AS wallet_transfers_lot_sized;
