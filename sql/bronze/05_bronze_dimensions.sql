-- =============================================================================
-- Bronze dimension tables — batch-loaded snapshots from Cloud SQL source.
-- Load options:
--   A) BigQuery federated query via a Cloud SQL connection (EXTERNAL_QUERY)
--   B) Composer PostgresToGCS -> GCSToBigQuery
-- These tables carry a load timestamp for snapshot tracking.
-- =============================================================================

CREATE TABLE IF NOT EXISTS `ride_bronze.bronze_cities`
(
  city_id          INT64 NOT NULL,
  city_name        STRING,
  state            STRING,
  country          STRING,
  timezone         STRING,
  center_latitude  FLOAT64,
  center_longitude FLOAT64,
  base_fare        FLOAT64,
  per_km_rate      FLOAT64,
  per_min_rate     FLOAT64,
  is_active        BOOL,
  _loaded_at       TIMESTAMP NOT NULL
)
OPTIONS (description = 'Bronze snapshot of cities dimension.');

CREATE TABLE IF NOT EXISTS `ride_bronze.bronze_riders`
(
  rider_id     INT64 NOT NULL,
  first_name   STRING,
  last_name    STRING,
  email        STRING,
  phone_number STRING,
  home_city_id INT64,
  rating       FLOAT64,
  total_rides  INT64,
  is_active    BOOL,
  signup_date  DATE,
  _loaded_at   TIMESTAMP NOT NULL
)
OPTIONS (description = 'Bronze snapshot of riders dimension.');

CREATE TABLE IF NOT EXISTS `ride_bronze.bronze_drivers`
(
  driver_id       INT64 NOT NULL,
  first_name      STRING,
  last_name       STRING,
  email           STRING,
  phone_number    STRING,
  license_number  STRING,
  home_city_id    INT64,
  rating          FLOAT64,
  total_trips     INT64,
  status          STRING,
  onboarding_date DATE,
  is_active       BOOL,
  _loaded_at      TIMESTAMP NOT NULL
)
OPTIONS (description = 'Bronze snapshot of drivers dimension.');

CREATE TABLE IF NOT EXISTS `ride_bronze.bronze_vehicles`
(
  vehicle_id    INT64 NOT NULL,
  driver_id     INT64,
  make          STRING,
  model         STRING,
  year          INT64,
  color         STRING,
  license_plate STRING,
  vehicle_type  STRING,
  seat_capacity INT64,
  is_active     BOOL,
  _loaded_at    TIMESTAMP NOT NULL
)
OPTIONS (description = 'Bronze snapshot of vehicles dimension.');

-- -----------------------------------------------------------------------------
-- Example: refresh dimensions via Cloud SQL federation (requires a BigQuery
-- connection `ride-sql-conn` to the Cloud SQL instance).
-- -----------------------------------------------------------------------------
-- INSERT INTO `ride_bronze.bronze_cities`
-- SELECT *, CURRENT_TIMESTAMP() AS _loaded_at FROM EXTERNAL_QUERY(
--   'us.ride-sql-conn',
--   'SELECT city_id, city_name, state, country, timezone, center_latitude,
--           center_longitude, base_fare, per_km_rate, per_min_rate, is_active
--    FROM ride.cities');
