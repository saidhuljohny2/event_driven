-- =============================================================================
-- bronze_ride_events
-- Lifecycle events except GPS + payment:
--   RIDE_REQUESTED, DRIVER_ASSIGNED, DRIVER_ARRIVED, RIDE_STARTED, RIDE_COMPLETED
-- Partitioned by event_date; clustered for the most common filters.
-- =============================================================================
CREATE TABLE IF NOT EXISTS `ride_bronze.bronze_ride_events`
(
  event_id        STRING    NOT NULL OPTIONS (description = 'Unique event id (dedup key).'),
  event_type      STRING    NOT NULL OPTIONS (description = 'Ride lifecycle event type.'),
  event_timestamp TIMESTAMP NOT NULL OPTIONS (description = 'Event production time (UTC).'),
  event_date      DATE      NOT NULL OPTIONS (description = 'Partition column derived from event_timestamp.'),
  schema_version  STRING,
  producer        STRING,
  city_id         INT64,
  ride_id         STRING,
  driver_id       INT64,
  rider_id        INT64,
  vehicle_id      INT64,
  payload         JSON      OPTIONS (description = 'Full original event for replay/audit.'),
  _ingested_at    TIMESTAMP NOT NULL OPTIONS (description = 'Dataflow ingestion time.'),
  _record_hash    STRING,
  _source         STRING
)
PARTITION BY event_date
CLUSTER BY event_type, city_id, ride_id
OPTIONS (
  description = 'Bronze ride lifecycle events (non-GPS, non-payment).',
  require_partition_filter = TRUE,
  partition_expiration_days = 730,
  labels = [('layer', 'bronze')]
);
