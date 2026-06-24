-- =============================================================================
-- bronze_payment_events
-- PAYMENT_COMPLETED events. Partitioned by event_date; clustered by
-- payment_status + city_id for financial reporting.
-- =============================================================================
CREATE TABLE IF NOT EXISTS `ride_bronze.bronze_payment_events`
(
  event_id        STRING    NOT NULL,
  event_type      STRING    NOT NULL,
  event_timestamp TIMESTAMP NOT NULL,
  event_date      DATE      NOT NULL,
  schema_version  STRING,
  producer        STRING,
  city_id         INT64,
  ride_id         STRING,
  payment_id      STRING,
  rider_id        INT64,
  driver_id       INT64,
  amount          FLOAT64,
  tip_amount      FLOAT64,
  tax_amount      FLOAT64,
  currency        STRING,
  payment_method  STRING,
  payment_status  STRING,
  payload         JSON,
  _ingested_at    TIMESTAMP NOT NULL,
  _record_hash    STRING,
  _source         STRING
)
PARTITION BY event_date
CLUSTER BY payment_status, city_id
OPTIONS (
  description = 'Bronze payment completion events.',
  require_partition_filter = TRUE,
  partition_expiration_days = 2555,
  labels = [('layer', 'bronze')]
);
