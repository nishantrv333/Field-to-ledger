-- PRICING: what makes a lot worth more.

-- Median price by cup score, all origins
CREATE OR REPLACE TABLE q_price_by_score AS
SELECT CASE WHEN score < 88 THEN '87 to 87.9' WHEN score < 89 THEN '88 to 88.9' WHEN score < 90 THEN '89 to 89.9'
            WHEN score < 91 THEN '90 to 90.9' ELSE '91 and up' END AS score_band,
       count(*) AS lots, round(median(price_usd_lb), 2) AS median_usd_lb
FROM lots WHERE auction = 'Cup of Excellence' AND score >= 87
GROUP BY 1 ORDER BY 1;

-- Same coffee, same auction, sold in different box sizes (lots 1A, 1B, 1C ...)
CREATE OR REPLACE TABLE q_split_lots AS
WITH s AS (
    SELECT *, regexp_extract(lot, '^(\d+)', 1) AS base, regexp_extract(lot, '^\d+\s*-?\s*([A-Z])', 1) AS part
    FROM lots WHERE auction = 'Cup of Excellence' AND lot IS NOT NULL),
big AS (
    SELECT country, year, base, arg_max(lot, weight_lb) AS big_lot, max(weight_lb) AS big_lb,
           arg_max(price_usd_lb, weight_lb) AS big_price, count(*) AS parts, count(DISTINCT farm) AS farms
    FROM s WHERE part <> '' GROUP BY 1, 2, 3 HAVING count(*) > 1 AND count(DISTINCT farm) = 1)
SELECT s.country, s.year, s.farm, s.lot, round(s.weight_lb) AS pounds, s.price_usd_lb, b.big_lot, round(b.big_lb) AS big_pounds,
       b.big_price, round(s.weight_lb / b.big_lb, 3) AS size_ratio, round(s.price_usd_lb / b.big_price, 3) AS price_ratio
FROM s JOIN big b USING (country, year, base) WHERE s.part <> '' AND s.lot <> b.big_lot
ORDER BY size_ratio;

CREATE OR REPLACE TABLE q_split_summary AS
SELECT CASE WHEN size_ratio < 0.35 THEN '1. Small box (under 35% of the largest)'
            WHEN size_ratio < 0.75 THEN '2. Medium (35% to 75%)' ELSE '3. About the same size' END AS size_group,
       count(*) AS pairs, round(median(price_ratio) - 1, 4) AS median_premium,
       count(*) FILTER (price_ratio > 1) AS sold_higher, min(price_ratio) - 1 AS min_premium, max(price_ratio) - 1 AS max_premium
FROM q_split_lots GROUP BY 1 ORDER BY 1;

-- Indonesian arabica at the Medan trading hub against the world arabica price
CREATE OR REPLACE TABLE q_medan_vs_world AS
SELECT m.month, round(m.arabica_medan_idr_kg / fx.idr_per_usd, 2) AS medan_usd_kg,
       round(w.arabica_world_usc_lb / 100 * 2.2046226, 2) AS world_usd_kg,
       round(m.arabica_medan_idr_kg / fx.idr_per_usd / (w.arabica_world_usc_lb / 100 * 2.2046226) - 1, 4) AS medan_premium
FROM medan_prices m JOIN fx USING (month) JOIN world_prices w USING (month)
WHERE w.arabica_world_usc_lb IS NOT NULL ORDER BY month;

CREATE OR REPLACE TABLE q_medan_yearly AS
SELECT year(month) AS year, round(avg(medan_usd_kg), 2) AS medan_usd_kg, round(avg(world_usd_kg), 2) AS world_usd_kg,
       round(avg(medan_usd_kg) / avg(world_usd_kg) - 1, 4) AS premium, count(*) AS months
FROM q_medan_vs_world GROUP BY 1 ORDER BY 1;

-- Which province earns the money in each Indonesian auction
CREATE OR REPLACE TABLE q_province AS
SELECT year, province, count(*) AS lots, round(sum(total_usd)) AS value_usd,
       round(sum(total_usd) / sum(sum(total_usd)) OVER (PARTITION BY year), 4) AS share,
       round(sum(total_usd) / sum(weight_lb), 2) AS avg_usd_lb
FROM lots WHERE country = 'Indonesia' AND auction = 'Cup of Excellence' GROUP BY 1, 2 ORDER BY 1, 4 DESC;

-- FARMERS: how many switched to experimental processing (anaerobic, carbonic, long ferments)
CREATE OR REPLACE TABLE q_farmer_method AS
SELECT year, count(*) AS lots, count(*) FILTER (method = 'Experimental') AS experimental,
       round(count(*) FILTER (method = 'Experimental') / count(*), 4) AS share
FROM lots WHERE country = 'Indonesia' AND auction = 'Cup of Excellence' GROUP BY year ORDER BY year;

-- FARMERS: how many sold at more than one Indonesian sale
CREATE OR REPLACE TABLE q_farmer_repeat AS
SELECT count(*) AS farmers, count(*) FILTER (sales > 1) AS in_more_than_one_sale
FROM (SELECT lower(regexp_replace(farmer, '[^A-Za-z]', '', 'g')) AS f, count(DISTINCT year) AS sales
      FROM lots WHERE country = 'Indonesia' AND auction = 'Cup of Excellence' AND farmer IS NOT NULL GROUP BY 1);
