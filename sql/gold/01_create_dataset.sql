-- =============================================================================
-- Gold layer dataset.
-- =============================================================================
CREATE SCHEMA IF NOT EXISTS `ride_gold`
OPTIONS (
  location = 'US',
  description = 'Gold layer: curated business marts for BI and ML.',
  labels = [('platform', 'ride-analytics'), ('layer', 'gold')]
);
