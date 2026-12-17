-- TRACE: follow each December 2026 lot through all three sources.
-- Trade (auction) + sensors (nearest live weather station) + on-chain (payments large enough to settle it).

-- Nearest active station to each farm district, by great-circle distance
CREATE OR REPLACE TABLE q_nearest_station AS
SELECT f.match, f.district, f.lat, f.lon,
       min(d.km) AS km, arg_min(d.lat, d.km) AS station_lat, arg_min(d.lon, d.km) AS station_lon
FROM farm_districts f
CROSS JOIN LATERAL (
    SELECT c.lat, c.lon,
           6371 * 2 * asin(sqrt(pow(sin(radians(c.lat - f.lat) / 2), 2)
               + cos(radians(f.lat)) * cos(radians(c.lat)) * pow(sin(radians(c.lon - f.lon) / 2), 2))) AS km
    FROM network_cells c WHERE c.active_stations > 0) d
GROUP BY ALL;

-- One row per lot, one column set per source
CREATE OR REPLACE TABLE q_trace AS
WITH pay AS (SELECT usd FROM transfer_types WHERE transfer_type = 'Payment')
SELECT l.lot, l.farm, n.district, n.lat, n.lon, l.score, l.process, l.weight_lb, l.price_usd_lb, l.total_usd, l.buyer_raw,
       round(l.estimate_usd_lb, 2) AS estimate_usd_lb, round(l.price_usd_lb / l.estimate_usd_lb - 1, 4) AS against_estimate,
       round(n.km) AS station_km, n.station_lat, n.station_lon,
       round(l.total_usd * (SELECT idr_per_usd FROM settlement_rate)) AS total_idr,
       (SELECT count(*) FROM pay WHERE pay.usd >= l.total_usd) AS payments_as_large
FROM q_indonesia_2026_lots l
JOIN q_nearest_station n ON contains(l.region, n.match)
ORDER BY l.total_usd DESC, l.lot;

-- How far is live sensor cover from the winning farms?
CREATE OR REPLACE TABLE q_sensor_gap AS
SELECT count(DISTINCT farm) AS farms, min(station_km) AS nearest_km, median(station_km) AS median_km,
       count(DISTINCT farm) FILTER (station_km <= 25) AS farms_within_25km,
       (SELECT sum(active_stations) FROM network_cells WHERE lat BETWEEN -11 AND 6.5 AND lon BETWEEN 95 AND 141) AS live_stations_in_indonesia,
       (SELECT sum(active_stations) FROM network_cells) AS live_stations_worldwide
FROM q_trace;
