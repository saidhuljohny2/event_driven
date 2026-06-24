-- =============================================================================
-- bronze_gps_events
-- High-volume GPS_UPDATE events. Partitioned by event_date; clustered by
-- ride_id + driver_id for trajectory lookups.
-- =============================================================================
CREATE TABLE IF NOT EXISTS `ride_bronze.bronze_gps_events`
(
  event_id        STRING    NOT NULL,
  event_type      STRING    NOT NULL,
  event_timestamp TIMESTAMP NOT NULL,
  event_date      DATE      NOT NULL,
  schema_version  STRING,
  producer        STRING,
  city_id         INT64,
  ride_id         STRING,
  driver_id       INT64,
  latitude        FLOAT64,
  longitude       FLOAT64,
  speed_kmph      FLOAT64,
  heading_degrees FLOAT64,
  accuracy_meters FLOAT64,
  payload         JSON,
  _ingested_at    TIMESTAMP NOT NULL,
  _record_hash    STRING,
  _source         STRING
)
PARTITION BY event_date
CLUSTER BY ride_id, driver_id
OPTIONS (
  description = 'Bronze GPS ping events (high volume).',
  require_partition_filter = TRUE,
  partition_expiration_days = 365,
  labels = [('layer', 'bronze')]
);
