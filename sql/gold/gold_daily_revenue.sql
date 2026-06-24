-- =============================================================================
-- gold_daily_revenue — daily revenue mart by city.
-- Idempotent: replaces the target via CREATE OR REPLACE TABLE.
-- For incremental runs, parameterize with @process_date and MERGE.
-- =============================================================================
CREATE TABLE IF NOT EXISTS `ride_gold.gold_daily_revenue`
(
  revenue_date        DATE NOT NULL,
  city_id             INT64,
  total_rides         INT64,
  completed_rides     INT64,
  gross_revenue       FLOAT64,
  net_revenue         FLOAT64,
  total_tips          FLOAT64,
  total_tax           FLOAT64,
  avg_fare            FLOAT64,
  avg_distance_km     FLOAT64,
  surge_revenue_share FLOAT64,
  _generated_at       TIMESTAMP
)
PARTITION BY revenue_date
CLUSTER BY city_id;

-- Refresh (full or single-day with WHERE ride_date = @process_date).
MERGE `ride_gold.gold_daily_revenue` T
USING (
  SELECT
    ride_date AS revenue_date,
    city_id,
    COUNT(ride_id)                                              AS total_rides,
    COUNTIF(ride_status = 'COMPLETED')                          AS completed_rides,
    SUM(IFNULL(fare_amount, 0))                                 AS gross_revenue,
    SUM(IFNULL(fare_amount, 0) + IFNULL(tip_amount, 0)
        - IFNULL(tax_amount, 0))                                AS net_revenue,
    SUM(IFNULL(tip_amount, 0))                                  AS total_tips,
    SUM(IFNULL(tax_amount, 0))                                  AS total_tax,
    ROUND(AVG(IF(ride_status = 'COMPLETED', fare_amount, NULL)), 2) AS avg_fare,
    ROUND(AVG(IF(ride_status = 'COMPLETED', distance_km, NULL)), 2) AS avg_distance_km,
    ROUND(SAFE_DIVIDE(
        SUM(IF(surge_multiplier > 1, fare_amount, 0)),
        NULLIF(SUM(IFNULL(fare_amount, 0)), 0)), 4)             AS surge_revenue_share,
    CURRENT_TIMESTAMP()                                         AS _generated_at
  FROM `ride_silver.silver_rides`
  WHERE ride_date IS NOT NULL
  GROUP BY revenue_date, city_id
) S
ON T.revenue_date = S.revenue_date AND T.city_id = S.city_id
WHEN MATCHED THEN UPDATE SET
  total_rides = S.total_rides, completed_rides = S.completed_rides,
  gross_revenue = S.gross_revenue, net_revenue = S.net_revenue,
  total_tips = S.total_tips, total_tax = S.total_tax,
  avg_fare = S.avg_fare, avg_distance_km = S.avg_distance_km,
  surge_revenue_share = S.surge_revenue_share, _generated_at = S._generated_at
WHEN NOT MATCHED THEN INSERT ROW;
