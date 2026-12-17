-- EXPORTS: where Indonesian crops go, how fast they grow and how much rests on one country.

CREATE OR REPLACE TABLE q_crop_summary AS
WITH w AS (SELECT hs_code, crop, period, fob_usd, net_kg FROM exports WHERE partner_code = 0),
p AS (SELECT *, fob_usd / sum(fob_usd) OVER (PARTITION BY hs_code) AS share,
             row_number() OVER (PARTITION BY hs_code ORDER BY fob_usd DESC) AS rn
      FROM exports WHERE partner_code <> 0 AND period = 2025)
SELECT a.crop, round(a.fob_usd / 1e6, 1) AS usd_m_2021, round(b.fob_usd / 1e6, 1) AS usd_m_2025,
       round(b.fob_usd / a.fob_usd - 1, 4) AS growth, round(b.fob_usd / nullif(b.net_kg, 0), 2) AS usd_kg_2025,
       round(a.fob_usd / nullif(a.net_kg, 0), 2) AS usd_kg_2021,
       (SELECT partner FROM p WHERE p.hs_code = a.hs_code AND rn = 1) AS top_buyer,
       round((SELECT share FROM p WHERE p.hs_code = a.hs_code AND rn = 1), 4) AS top_buyer_share,
       round((SELECT sum(share) FROM p WHERE p.hs_code = a.hs_code AND rn <= 3), 4) AS top3_share,
       (SELECT count(*) FROM p WHERE p.hs_code = a.hs_code AND fob_usd >= 500000) AS countries_over_500k
FROM w a JOIN w b ON a.hs_code = b.hs_code AND a.period = 2021 AND b.period = 2025
ORDER BY usd_m_2025 DESC;

CREATE OR REPLACE TABLE q_crop_year AS
SELECT crop, period AS year, round(fob_usd / 1e6, 2) AS usd_m, round(net_kg / 1e6, 3) AS kt,
       round(fob_usd / nullif(net_kg, 0), 2) AS usd_kg
FROM exports WHERE partner_code = 0 ORDER BY crop, year;

-- Coffee: biggest destinations and growth
CREATE OR REPLACE TABLE q_coffee_markets AS
SELECT partner, any_value(is_eu) AS is_eu, round(sum(fob_usd) FILTER (period = 2021) / 1e6, 1) AS usd_m_2021,
       round(sum(fob_usd) FILTER (period = 2024) / 1e6, 1) AS usd_m_2024,
       round(sum(fob_usd) FILTER (period = 2025) / 1e6, 1) AS usd_m_2025,
       round(sum(fob_usd) FILTER (period = 2025) / sum(net_kg) FILTER (period = 2025), 2) AS usd_kg_2025
FROM exports WHERE hs_code = '090111' AND partner_code <> 0
GROUP BY partner HAVING sum(fob_usd) FILTER (period = 2025) > 0 ORDER BY usd_m_2025 DESC, partner;

-- Trade that falls under the EU deforestation rule (coffee and cocoa beans sold to the EU)
CREATE OR REPLACE TABLE q_eu_rule AS
SELECT period AS year, crop, round(sum(fob_usd) FILTER (is_eu) / 1e6, 1) AS eu_usd_m,
       round(sum(fob_usd) FILTER (is_eu) / sum(fob_usd), 4) AS eu_share
FROM exports WHERE partner_code <> 0 AND hs_code IN ('090111', '1801')
GROUP BY 1, 2 ORDER BY 2, 1;

-- Top destinations for every crop, 2021 against 2025
CREATE OR REPLACE TABLE q_crop_markets AS
WITH m AS (
    SELECT crop, partner, any_value(is_eu) AS is_eu, coalesce(sum(fob_usd) FILTER (period = 2021), 0) / 1e6 AS usd_m_2021,
           coalesce(sum(fob_usd) FILTER (period = 2025), 0) / 1e6 AS usd_m_2025
    FROM exports WHERE partner_code <> 0 GROUP BY 1, 2)
SELECT crop, partner, is_eu, round(usd_m_2021, 2) AS usd_m_2021, round(usd_m_2025, 2) AS usd_m_2025
FROM m QUALIFY row_number() OVER (PARTITION BY crop ORDER BY usd_m_2025 DESC, partner) <= 8 ORDER BY crop, usd_m_2025 DESC, partner;
