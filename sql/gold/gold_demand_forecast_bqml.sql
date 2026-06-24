-- =============================================================================
-- OPTIONAL: Demand forecasting with BigQuery ML (ARIMA_PLUS).
-- A lightweight alternative/companion to a full Vertex AI custom model:
--   * trains per-city hourly demand models
--   * forecasts the next 24 hours
-- For a custom Vertex AI pipeline, export gold_hourly_demand and train there.
-- =============================================================================

-- 1. Train one ARIMA_PLUS model with per-city time series.
CREATE OR REPLACE MODEL `ride_gold.demand_forecast_arima`
OPTIONS (
  model_type = 'ARIMA_PLUS',
  time_series_timestamp_col = 'ts_hour',
  time_series_data_col = 'ride_requests',
  time_series_id_col = 'city_id',
  horizon = 24,
  auto_arima = TRUE,
  data_frequency = 'HOURLY',
  holiday_region = 'IN'
) AS
SELECT
  TIMESTAMP(DATETIME(demand_date, TIME(demand_hour, 0, 0))) AS ts_hour,
  city_id,
  ride_requests
FROM `ride_gold.gold_hourly_demand`
WHERE demand_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 90 DAY);

-- 2. Persist next-24h forecast for serving.
CREATE OR REPLACE TABLE `ride_gold.gold_demand_forecast`
PARTITION BY DATE(forecast_timestamp)
CLUSTER BY city_id
AS
SELECT
  city_id,
  forecast_timestamp,
  forecast_value          AS predicted_ride_requests,
  prediction_interval_lower_bound AS lower_bound,
  prediction_interval_upper_bound AS upper_bound,
  CURRENT_TIMESTAMP()     AS _generated_at
FROM ML.FORECAST(
  MODEL `ride_gold.demand_forecast_arima`,
  STRUCT(24 AS horizon, 0.9 AS confidence_level)
);
