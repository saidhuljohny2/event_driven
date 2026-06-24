-- =============================================================================
-- gold_driver_performance — daily driver performance scorecard.
-- =============================================================================
CREATE OR REPLACE TABLE `ride_gold.gold_driver_performance`
PARTITION BY metric_date
CLUSTER BY driver_id
AS
SELECT
  a.activity_date                                  AS metric_date,
  a.driver_id,
  d.first_name,
  d.last_name,
  a.city_id,
  a.total_trips,
  a.net_earnings,
  a.total_distance_km,
  a.avg_speed_kmph,
  a.utilization_pct,
  a.surge_trips,
  ROUND(SAFE_DIVIDE(a.net_earnings, NULLIF(a.total_trips, 0)), 2)        AS earnings_per_trip,
  ROUND(SAFE_DIVIDE(a.net_earnings, NULLIF(a.total_distance_km, 0)), 2)  AS earnings_per_km,
  d.rating                                          AS driver_rating,
  RANK() OVER (
    PARTITION BY a.activity_date, a.city_id ORDER BY a.net_earnings DESC
  )                                                 AS city_earnings_rank,
  CURRENT_TIMESTAMP()                               AS _generated_at
FROM `ride_silver.silver_driver_activity` a
LEFT JOIN `ride_bronze.bronze_drivers` d USING (driver_id)
WHERE a.activity_date IS NOT NULL;
