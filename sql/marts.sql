-- Warehouse model: raw schema holds validated source data loaded by Python;
-- this script builds the analyst-facing marts with pure SQL.
-- CREATE OR REPLACE keeps every pipeline run idempotent.

CREATE SCHEMA IF NOT EXISTS marts;

-- Dimension: calendar dates covered by the data, enriched with weather
CREATE OR REPLACE TABLE marts.dim_date AS
SELECT
    w.date                                   AS date_key,
    EXTRACT(year  FROM w.date)               AS year,
    EXTRACT(month FROM w.date)               AS month,
    strftime(w.date, '%A')                   AS weekday,
    EXTRACT(dow FROM w.date) IN (0, 6)       AS is_weekend,
    w.temp_max_c,
    w.temp_min_c,
    w.precipitation_mm,
    w.windspeed_max_kmh,
    w.precipitation_mm > 1.0                 AS is_rainy_day
FROM raw.daily_weather w;

-- Dimension: stations (a station can appear as origin and destination)
CREATE OR REPLACE TABLE marts.dim_station AS
WITH all_stations AS (
    SELECT start_station_id AS station_id,
           start_station_name AS station_name,
           start_lat AS lat, start_lng AS lng
    FROM raw.trips
    UNION ALL
    SELECT end_station_id, end_station_name, end_lat, end_lng
    FROM raw.trips
)
SELECT
    station_id,
    MAX(station_name)  AS station_name,
    AVG(lat)           AS lat,
    AVG(lng)           AS lng,
    COUNT(*)           AS touch_count
FROM all_stations
WHERE station_id IS NOT NULL
GROUP BY station_id;

-- Fact: one row per validated trip
CREATE OR REPLACE TABLE marts.fact_trips AS
SELECT
    ride_id,
    started_at,
    ended_at,
    trip_date          AS date_key,
    start_hour,
    weekday,
    is_weekend,
    trip_minutes,
    rideable_type,
    member_casual,
    start_station_id,
    end_station_id,
    source_month
FROM raw.trips;

-- Mart: daily ridership joined with weather — the table an analytics or
-- data-science team would consume directly
CREATE OR REPLACE TABLE marts.daily_summary AS
SELECT
    d.date_key,
    d.weekday,
    d.is_weekend,
    d.temp_max_c,
    d.precipitation_mm,
    d.is_rainy_day,
    COUNT(f.ride_id)                                        AS rides,
    ROUND(AVG(f.trip_minutes), 2)                           AS avg_trip_minutes,
    ROUND(100.0 * AVG(CASE WHEN f.member_casual = 'member'
                           THEN 1 ELSE 0 END), 1)           AS member_share_pct
FROM marts.dim_date d
LEFT JOIN marts.fact_trips f ON f.date_key = d.date_key
GROUP BY ALL
ORDER BY d.date_key;

-- Analytics view: does weather move ridership?
CREATE OR REPLACE VIEW marts.v_weather_impact AS
SELECT
    is_rainy_day,
    COUNT(*)                 AS days,
    ROUND(AVG(rides), 0)     AS avg_daily_rides,
    ROUND(AVG(temp_max_c), 1) AS avg_temp_max_c
FROM marts.daily_summary
GROUP BY is_rainy_day;

-- Analytics view: hourly usage profile, weekday vs weekend
CREATE OR REPLACE VIEW marts.v_hourly_profile AS
SELECT
    start_hour,
    is_weekend,
    COUNT(*) AS rides
FROM marts.fact_trips
GROUP BY start_hour, is_weekend
ORDER BY start_hour, is_weekend;

-- Analytics view: busiest origin stations
CREATE OR REPLACE VIEW marts.v_top_stations AS
SELECT
    s.station_name,
    COUNT(*) AS departures
FROM marts.fact_trips f
JOIN marts.dim_station s ON s.station_id = f.start_station_id
GROUP BY s.station_name
ORDER BY departures DESC;
