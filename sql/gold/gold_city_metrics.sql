-- =============================================================================
-- gold_city_metrics — daily operational metrics per city.
-- =============================================================================
CREATE OR REPLACE TABLE `ride_gold.gold_city_metrics`
PARTITION BY metric_date
CLUSTER BY city_id
AS
SELECT
  r.ride_date                                                AS metric_date,
  r.city_id,
  c.city_name,
  COUNT(r.ride_id)                                           AS total_requests,
  COUNTIF(r.ride_status = 'COMPLETED')                       AS completed_rides,
  COUNTIF(r.ride_status != 'COMPLETED')                      AS incomplete_rides,
  ROUND(SAFE_DIVIDE(COUNTIF(r.ride_status = 'COMPLETED'),
        COUNT(r.ride_id)) * 100, 2)                          AS completion_rate_pct,
  ROUND(AVG(r.wait_seconds), 1)                              AS avg_wait_seconds,
  ROUND(AVG(IF(r.ride_status = 'COMPLETED', r.duration_seconds, NULL)), 1) AS avg_ride_seconds,
  ROUND(AVG(IF(r.ride_status = 'COMPLETED', r.distance_km, NULL)), 2)      AS avg_distance_km,
  COUNT(DISTINCT r.driver_id)                                AS active_drivers,
  COUNT(DISTINCT r.rider_id)                                 AS active_riders,
  ROUND(AVG(r.surge_multiplier), 3)                          AS avg_surge_multiplier,
  CURRENT_TIMESTAMP()                                        AS _generated_at
FROM `ride_silver.silver_rides` r
LEFT JOIN `ride_bronze.bronze_cities` c USING (city_id)
WHERE r.ride_date IS NOT NULL
GROUP BY metric_date, r.city_id, c.city_name;
