-- =============================================================================
-- Silver layer dataset. Tables are created by the PySpark jobs (BQ connector),
-- but explicit DDL is provided for governance / documentation / manual setup.
-- =============================================================================
CREATE SCHEMA IF NOT EXISTS `ride_silver`
OPTIONS (
  location = 'US',
  description = 'Silver layer: cleaned, deduplicated, conformed ride entities.',
  labels = [('platform', 'ride-analytics'), ('layer', 'silver')]
);
