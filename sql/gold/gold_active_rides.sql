-- =============================================================================
-- gold_active_rides — near-real-time snapshot of in-flight rides.
-- Rebuilt frequently (e.g. every few minutes) from silver_rides; surfaces
-- rides that are assigned/arrived/in-progress but not yet completed.
-- =============================================================================
CREATE OR REPLACE TABLE `ride_gold.gold_active_rides`
CLUSTER BY city_id, ride_status
AS
SELECT
  ride_id,
  city_id,
  driver_id,
  rider_id,
  ride_status,
  requested_at,
  assigned_at,
  arrived_at,
  started_at,
  TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), requested_at, MINUTE) AS minutes_since_request,
  TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), started_at, MINUTE)   AS minutes_in_progress,
  requested_vehicle_type,
  estimated_fare,
  CURRENT_TIMESTAMP()                                       AS snapshot_at
FROM `ride_silver.silver_rides`
WHERE ride_status IN ('REQUESTED', 'ASSIGNED', 'IN_PROGRESS')
  AND requested_at >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 DAY);
