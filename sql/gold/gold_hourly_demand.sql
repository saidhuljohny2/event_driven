-- =============================================================================
-- gold_hourly_demand — hourly demand/supply signal per city.
-- Feeds surge detection + Vertex AI demand forecasting.
-- =============================================================================
CREATE OR REPLACE TABLE `ride_gold.gold_hourly_demand`
PARTITION BY demand_date
CLUSTER BY city_id, demand_hour
AS
SELECT
  DATE(requested_at)                                AS demand_date,
  EXTRACT(HOUR FROM requested_at)                   AS demand_hour,
  city_id,
  COUNT(ride_id)                                    AS ride_requests,
  COUNTIF(ride_status = 'COMPLETED')                AS completed_rides,
  COUNT(DISTINCT driver_id)                         AS unique_drivers,
  COUNT(DISTINCT rider_id)                          AS unique_riders,
  ROUND(SAFE_DIVIDE(COUNT(ride_id),
        NULLIF(COUNT(DISTINCT driver_id), 0)), 2)   AS demand_supply_ratio,
  ROUND(AVG(surge_multiplier), 3)                   AS avg_surge_multiplier,
  ROUND(AVG(wait_seconds), 1)                       AS avg_wait_seconds,
  CURRENT_TIMESTAMP()                               AS _generated_at
FROM `ride_silver.silver_rides`
WHERE requested_at IS NOT NULL
GROUP BY demand_date, demand_hour, city_id;
