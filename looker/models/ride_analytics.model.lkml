## =============================================================================
## Looker model for the Ride Analytics Gold layer (BigQuery connection).
## Configure a Looker BigQuery connection named "ride_bigquery" pointing at the
## project; datasets resolved via sql_table_name in the views.
## =============================================================================
connection: "ride_bigquery"

include: "/views/*.view.lkml"
include: "/dashboards/*.dashboard.lkml"

datagroup: ride_gold_daily {
  sql_trigger: SELECT MAX(_generated_at) FROM ride_gold.gold_daily_revenue ;;
  max_cache_age: "1 hour"
}

persist_with: ride_gold_daily

explore: gold_daily_revenue {
  label: "Revenue"
  description: "Daily revenue by city."
}

explore: gold_city_metrics {
  label: "City Metrics"
  description: "Daily operational metrics by city."
}

explore: gold_driver_performance {
  label: "Driver Performance"
  description: "Daily driver scorecard."
}

explore: gold_hourly_demand {
  label: "Hourly Demand"
  description: "Hourly demand/supply per city."
}

explore: gold_active_rides {
  label: "Active Rides"
  description: "Near-real-time in-flight rides."
}
