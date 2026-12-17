-- BUYERS: who buys Indonesian lots, who stopped, and who is worth a call.

-- Auction trend for Indonesia (main Cup of Excellence sale)
CREATE OR REPLACE TABLE q_indonesia_trend AS
SELECT year, count(*) AS lots, round(sum(weight_lb)) AS pounds, round(sum(total_usd)) AS value_usd,
       round(sum(total_usd) / sum(weight_lb), 2) AS avg_usd_lb, round(median(price_usd_lb), 2) AS median_usd_lb,
       max(price_usd_lb) AS top_usd_lb
FROM lots WHERE country = 'Indonesia' AND auction = 'Cup of Excellence'
GROUP BY year ORDER BY year;

-- Every origin, for comparison
CREATE OR REPLACE TABLE q_origin_trend AS
SELECT country, year, count(*) AS lots, round(sum(total_usd)) AS value_usd,
       round(sum(total_usd) / sum(weight_lb), 2) AS avg_usd_lb, round(avg(score), 2) AS avg_score
FROM lots WHERE auction = 'Cup of Excellence'
GROUP BY country, year ORDER BY country, year;

-- Companies that bought Indonesia in 2021-2023 and whether they came back in 2026
CREATE OR REPLACE TABLE q_indonesia_retention AS
WITH bought AS (
    SELECT buyer_id, any_value(buyer) AS buyer,
           sum(est_spend_usd) FILTER (year < 2026) AS spend_2021_23,
           sum(est_spend_usd) FILTER (year = 2026) AS spend_2026,
           min(year) AS first_year, max(year) AS last_year
    FROM purchases WHERE country = 'Indonesia' GROUP BY buyer_id)
SELECT *, spend_2021_23 IS NOT NULL AS was_buyer, spend_2026 IS NOT NULL AS bought_2026 FROM bought;

-- Lapsed Indonesian buyers that still spend at other origins: the first call list
CREATE OR REPLACE TABLE q_winback AS
WITH elsewhere AS (
    SELECT buyer_id, count(DISTINCT lot_id) AS lots_elsewhere, count(DISTINCT country) AS origins,
           sum(est_spend_usd) AS spend_elsewhere, median(price_usd_lb) AS median_usd_lb, max(year) AS last_seen,
           string_agg(DISTINCT country, ', ' ORDER BY country) AS origin_list
    FROM purchases WHERE year >= 2025 AND country <> 'Indonesia' GROUP BY buyer_id)
SELECT r.buyer, b.home_country, r.last_year AS last_bought_indonesia, round(r.spend_2021_23) AS spent_on_indonesia,
       e.lots_elsewhere, e.origins, round(e.spend_elsewhere) AS spend_elsewhere_2025_26,
       round(e.median_usd_lb, 2) AS usual_price_usd_lb, e.last_seen, e.origin_list
FROM q_indonesia_retention r JOIN elsewhere e USING (buyer_id) JOIN buyers b USING (buyer_id)
WHERE r.was_buyer AND NOT r.bought_2026
ORDER BY spend_elsewhere_2025_26 DESC, r.buyer;

-- Active buyers that have never bought an Indonesian lot
CREATE OR REPLACE TABLE q_prospects AS
SELECT b.buyer, b.home_country, count(DISTINCT p.lot_id) AS lots, count(DISTINCT p.country) AS origins,
       round(sum(p.est_spend_usd)) AS spend_2025_26, round(median(p.price_usd_lb), 2) AS usual_price_usd_lb,
       max(p.year) AS last_seen, string_agg(DISTINCT p.country, ', ' ORDER BY p.country) AS origin_list
FROM purchases p JOIN buyers b USING (buyer_id)
WHERE p.year >= 2025 AND p.buyer_id NOT IN (SELECT buyer_id FROM q_indonesia_retention)
GROUP BY b.buyer_id, b.buyer, b.home_country
HAVING count(DISTINCT p.lot_id) >= 3 AND count(DISTINCT p.country) >= 2
ORDER BY spend_2025_26 DESC, b.buyer;

-- Share of each main Indonesian sale taken by the largest buyer and by companies based in Indonesia
CREATE OR REPLACE TABLE q_indonesia_mix AS
WITH t AS (SELECT p.*, b.home_country, sum(est_spend_usd) OVER (PARTITION BY p.year) AS total
           FROM purchases p JOIN buyers b USING (buyer_id) WHERE p.country = 'Indonesia' AND p.auction = 'Cup of Excellence')
SELECT year, count(DISTINCT buyer_id) AS buyers,
       round(sum(est_spend_usd) FILTER (buyer = 'Wataru & Co.') / any_value(total), 4) AS wataru_share,
       round(coalesce(sum(est_spend_usd) FILTER (home_country = 'Indonesia'), 0) / any_value(total), 4) AS indonesian_share,
       count(DISTINCT buyer_id) FILTER (home_country = 'Indonesia') AS indonesian_buyers,
       round(sum(est_spend_usd) FILTER (home_country IS NULL) / any_value(total), 4) AS home_unknown_share
FROM t GROUP BY year ORDER BY year;

-- Does a buyer come back? Share of each auction's buyers who had bought that origin before
CREATE OR REPLACE TABLE q_repeat_rate AS
WITH f AS (SELECT buyer_id, country, min(year) AS first_year FROM purchases GROUP BY 1, 2),
     n AS (SELECT DISTINCT buyer_id, country, year FROM purchases),
     s AS (SELECT country, min(year) AS start_year FROM purchases GROUP BY 1)
SELECT n.country, n.year, count(*) AS buyers, count(*) FILTER (f.first_year < n.year) AS returning_buyers,
       round(count(*) FILTER (f.first_year < n.year) / count(*), 4) AS returning_share
FROM n JOIN f USING (buyer_id, country) JOIN s USING (country)
WHERE n.year > s.start_year GROUP BY 1, 2 ORDER BY 1, 2;

-- Every past buyer of Indonesian lots with its recent spend on any origin, for the bubble chart
CREATE OR REPLACE TABLE q_past_buyers AS
WITH recent AS (
    SELECT buyer_id, sum(est_spend_usd) AS spend, count(DISTINCT lot_id) AS lots, median(price_usd_lb) AS price,
           string_agg(DISTINCT country, ', ' ORDER BY country) AS origins
    FROM purchases WHERE year >= 2025 GROUP BY buyer_id)
SELECT r.buyer, b.home_country, r.last_year AS last_bought, round(r.spend_2021_23) AS spent_2021_23,
       CASE WHEN r.bought_2026 THEN 'Came back' WHEN w.buyer_id IS NOT NULL THEN 'Buys elsewhere' ELSE 'Not seen' END AS status,
       round(coalesce(w.spend, 0)) AS spend_since_2025, coalesce(w.lots, 0) AS lots, round(w.price, 2) AS usual_price, w.origins
FROM q_indonesia_retention r JOIN buyers b USING (buyer_id) LEFT JOIN recent w USING (buyer_id)
WHERE r.was_buyer ORDER BY spend_since_2025 DESC, r.buyer;
