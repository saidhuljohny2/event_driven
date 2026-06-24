-- =============================================================================
-- Silver table DDL (reference). The PySpark jobs write with these schemas;
-- creating up-front lets you set partitioning/clustering + descriptions
-- before the first load.
-- =============================================================================

-- ---------------------------------------------------------------------------
-- silver_rides — one conformed row per ride
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `ride_silver.silver_rides`
(
  ride_id                STRING NOT NULL,
  city_id                INT64,
  rider_id               INT64,
  driver_id              INT64,
  vehicle_id             INT64,
  ride_date              DATE,
  requested_at           TIMESTAMP,
  assigned_at            TIMESTAMP,
  arrived_at             TIMESTAMP,
  started_at             TIMESTAMP,
  completed_at           TIMESTAMP,
  wait_seconds           INT64,
  duration_seconds       FLOAT64,
  distance_km            FLOAT64,
  avg_speed_kmph         FLOAT64,
  fare_amount            FLOAT64,
  estimated_fare         FLOAT64,
  surge_multiplier       FLOAT64,
  requested_vehicle_type STRING,
  ride_status            STRING,
  payment_id             STRING,
  paid_amount            FLOAT64,
  tip_amount             FLOAT64,
  tax_amount             FLOAT64,
  payment_method         STRING,
  payment_status         STRING,
  is_payment_complete    BOOL,
  paid_at                TIMESTAMP,
  _dq_status             STRING,
  _processed_at          TIMESTAMP,
  _source                STRING,
  _record_hash           STRING
)
PARTITION BY ride_date
CLUSTER BY city_id, ride_status
OPTIONS (description = 'Conformed ride fact, one row per ride_id.');

-- ---------------------------------------------------------------------------
-- silver_driver_activity — per-driver per-day rollup
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `ride_silver.silver_driver_activity`
(
  driver_id           INT64 NOT NULL,
  city_id             INT64,
  activity_date       DATE,
  total_trips         INT64,
  gross_fare          FLOAT64,
  total_tips          FLOAT64,
  net_earnings        FLOAT64,
  total_distance_km   FLOAT64,
  total_drive_seconds FLOAT64,
  avg_speed_kmph      FLOAT64,
  surge_trips         INT64,
  first_trip_at       TIMESTAMP,
  last_trip_at        TIMESTAMP,
  active_span_hours   FLOAT64,
  utilization_pct     FLOAT64,
  _dq_status          STRING,
  _processed_at       TIMESTAMP,
  _source             STRING,
  _record_hash        STRING
)
PARTITION BY activity_date
CLUSTER BY driver_id, city_id
OPTIONS (description = 'Per-driver per-day activity rollup.');

-- ---------------------------------------------------------------------------
-- silver_gps_tracking — cleaned GPS pings with segment metrics
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `ride_silver.silver_gps_tracking`
(
  event_id            STRING NOT NULL,
  ride_id             STRING,
  driver_id           INT64,
  city_id             INT64,
  event_timestamp     TIMESTAMP,
  event_date          DATE,
  latitude            FLOAT64,
  longitude           FLOAT64,
  speed_kmph          FLOAT64,
  heading_degrees     FLOAT64,
  accuracy_meters     FLOAT64,
  ping_sequence       INT64,
  segment_distance_km FLOAT64,
  segment_seconds     INT64,
  _dq_status          STRING,
  _processed_at       TIMESTAMP,
  _source             STRING,
  _record_hash        STRING
)
PARTITION BY event_date
CLUSTER BY ride_id, driver_id
OPTIONS (description = 'Cleaned GPS pings with per-segment distance/time.');
