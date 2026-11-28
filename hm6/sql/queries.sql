-- Поездки и выручка по районам (JOIN со справочником зон)
SELECT z.borough,
       count(*) AS trips,
       round(sum(t.amount_cents) / 100.0, 2) AS revenue
FROM team23.team23_taxi t
JOIN public.taxi_zones z ON z.location_id = t.pickup_zone_id
GROUP BY z.borough
ORDER BY trips DESC;

-- Поездки по перевозчикам
SELECT vendor_id,
       count(*) AS trips,
       round(avg(trip_distance), 2) AS avg_distance,
       round(sum(amount_cents) / 100.0, 2) AS revenue
FROM team23.team23_taxi
GROUP BY vendor_id
ORDER BY trips DESC;

-- Витрина по дням
DROP TABLE IF EXISTS team23.team23_daily;
CREATE TABLE team23.team23_daily AS
SELECT pickup_day,
       count(*) AS trips,
       round(sum(amount_cents) / 100.0, 2) AS revenue,
       round(avg(trip_distance), 2) AS avg_distance
FROM team23.team23_taxi
GROUP BY pickup_day
DISTRIBUTED BY (pickup_day);

SELECT * FROM team23.team23_daily ORDER BY pickup_day LIMIT 10;

ANALYZE team23.team23_taxi;
ANALYZE team23.team23_daily;

SELECT pg_size_pretty(pg_total_relation_size('team23.team23_taxi')) AS taxi_size,
       pg_size_pretty(pg_total_relation_size('team23.team23_daily')) AS daily_size;

DROP EXTERNAL TABLE IF EXISTS team23.team23_ext;
