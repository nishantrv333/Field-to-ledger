-- SENSORS: is the network online, and can the readings be trusted?

-- Uptime = share of 10-minute slots with at least one reading, first to last reading
CREATE OR REPLACE TABLE q_device_health AS
WITH r AS (
    SELECT 'Soil' AS kind, 2023 AS season, line, ts FROM soil
    UNION ALL SELECT 'Water meter', 2023, line, ts FROM water
    UNION ALL SELECT 'Air', season, 0, ts FROM air),
g AS (SELECT *, date_diff('second', lag(ts) OVER (PARTITION BY kind, season, line ORDER BY ts), ts) / 3600.0 AS gap_h FROM r)
SELECT kind, season, line, count(*) AS readings, min(ts) AS first_reading, max(ts) AS last_reading,
       round(count(DISTINCT time_bucket(INTERVAL 10 MINUTE, ts)) / (date_diff('second', min(ts), max(ts)) / 600.0), 4) AS uptime,
       round(max(gap_h), 1) AS longest_gap_h, count(*) FILTER (gap_h > 1) AS gaps_over_1h
FROM g GROUP BY 1, 2, 3 ORDER BY 1, 2, 3;

-- A reading is impossible for soil when moisture is under 2% and conductivity is zero at the same time
CREATE OR REPLACE TABLE q_bad_soil AS
SELECT line, count(*) AS readings, count(*) FILTER (moisture < 2 AND conductivity = 0) AS impossible,
       round(count(*) FILTER (moisture < 2 AND conductivity = 0) / count(*), 4) AS impossible_share,
       count(*) FILTER (moisture < 2 AND conductivity = 0 AND ts >= TIMESTAMP '2023-09-29') AS impossible_in_fault,
       min(ts) FILTER (moisture < 2 AND conductivity = 0 AND ts > TIMESTAMP '2023-09-25') AS bad_from, max(ts) AS bad_to,
       round(avg(moisture), 1) AS average_all, round(avg(moisture) FILTER (NOT (moisture < 2 AND conductivity = 0)), 1) AS average_passed
FROM soil GROUP BY line ORDER BY line;

-- When would a simple alarm have fired? Six impossible readings in a row.
CREATE OR REPLACE TABLE q_alarm AS
WITH f AS (SELECT line, ts, (moisture < 2 AND conductivity = 0)::INT AS bad FROM soil),
s AS (SELECT *, sum(bad) OVER (PARTITION BY line ORDER BY ts ROWS BETWEEN 5 PRECEDING AND CURRENT ROW) AS run6 FROM f)
SELECT line, min(ts) FILTER (run6 = 6) AS alarm_at, count(*) FILTER (bad = 1) AS bad_readings FROM s GROUP BY line ORDER BY line;

-- Daily soil moisture per line for the chart
CREATE OR REPLACE TABLE q_soil_daily AS
SELECT ts::DATE AS day, line, round(median(moisture), 2) AS moisture, count(*) AS readings FROM soil GROUP BY 1, 2 ORDER BY 1, 2;

-- Water delivered against plan, and soil moisture while the crop was growing
CREATE OR REPLACE TABLE q_water_plan AS
WITH v AS (SELECT line, max(volume) AS volume FROM water GROUP BY line),
m AS (SELECT line, median(moisture) AS moisture FROM soil WHERE ts BETWEEN '2023-07-05' AND '2023-09-03' GROUP BY line)
SELECT v.line, CASE v.line WHEN 1 THEN 1.0 WHEN 2 THEN 0.6 ELSE 0.3 END AS planned,
       round(v.volume / max(v.volume) OVER (), 4) AS delivered, round(m.moisture, 1) AS median_moisture
FROM v JOIN m USING (line) ORDER BY v.line;

-- A live public sensor network of the same kind: how many stations still report, by radio type
CREATE OR REPLACE TABLE q_network AS
SELECT radio, sum(claimed) AS stations, sum(active) AS active, round(sum(active) / sum(claimed), 4) AS active_share
FROM network_models GROUP BY radio ORDER BY active_share DESC;

CREATE OR REPLACE TABLE q_network_place AS
SELECT CASE WHEN lat BETWEEN 8 AND 22 AND lon BETWEEN 72 AND 84 THEN 'South India cluster'
            WHEN abs(lat) < 23.44 THEN 'Rest of the tropics' ELSE 'Outside the tropics' END AS place,
       sum(stations) AS stations, sum(active_stations) AS active, round(sum(active_stations) / sum(stations), 4) AS active_share
FROM network_cells GROUP BY 1 ORDER BY 4;

-- Robustness: if the whole offline South India cluster were Wi-Fi, would LoRaWAN still look better?
CREATE OR REPLACE TABLE q_network_robust AS
SELECT round((w.active - p.active) / (w.stations - p.stations), 4) AS wifi_share_without_cluster, l.active_share AS lorawan_share
FROM (SELECT * FROM q_network WHERE radio = 'Wi-Fi') w, (SELECT * FROM q_network WHERE radio LIKE 'LoRa%') l,
     (SELECT * FROM q_network_place WHERE place = 'South India cluster') p;
