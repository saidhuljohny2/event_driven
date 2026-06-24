-- =============================================================================
-- Bronze layer dataset
-- Run: bq query --use_legacy_sql=false < 01_create_dataset.sql
-- (or: bq --location=US mk -d ride_bronze)
-- =============================================================================
CREATE SCHEMA IF NOT EXISTS `ride_bronze`
OPTIONS (
  location = 'US',
  description = 'Bronze layer: typed, append-only raw ride events from Dataflow.',
  labels = [('platform', 'ride-analytics'), ('layer', 'bronze')]
);
