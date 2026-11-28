-- Внешняя таблица поверх gpfdist и перенос в распределённую таблицу
DROP EXTERNAL TABLE IF EXISTS team23.team23_ext;
CREATE EXTERNAL TABLE team23.team23_ext (
  pickup_day date,
  pickup_zone_id int,
  passenger_count numeric,
  trip_distance numeric,
  amount_cents int,
  vendor_id int,
  pickup_at timestamp,
  dropoff_at timestamp
)
LOCATION ('gpfdist://team-05-en:8081/team23/taxi_small.csv')
FORMAT 'CSV' (HEADER);

SELECT count(*) AS ext_rows FROM team23.team23_ext;

DROP TABLE IF EXISTS team23.team23_taxi;
CREATE TABLE team23.team23_taxi (
  pickup_day date,
  pickup_zone_id int,
  passenger_count numeric,
  trip_distance numeric,
  amount_cents int,
  vendor_id int,
  pickup_at timestamp,
  dropoff_at timestamp
)
DISTRIBUTED BY (pickup_zone_id);

INSERT INTO team23.team23_taxi SELECT * FROM team23.team23_ext;

SELECT count(*) AS taxi_rows FROM team23.team23_taxi;
SELECT gp_segment_id, count(*) FROM team23.team23_taxi GROUP BY gp_segment_id ORDER BY gp_segment_id;
