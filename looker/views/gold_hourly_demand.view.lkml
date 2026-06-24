view: gold_hourly_demand {
  sql_table_name: ride_gold.gold_hourly_demand ;;

  dimension_group: demand {
    type: time
    timeframes: [date, week]
    sql: ${TABLE}.demand_date ;;
    convert_tz: no
    datatype: date
  }

  dimension: demand_hour { type: number sql: ${TABLE}.demand_hour ;; }
  dimension: city_id     { type: number sql: ${TABLE}.city_id ;; }

  measure: ride_requests       { type: sum sql: ${TABLE}.ride_requests ;; }
  measure: completed_rides     { type: sum sql: ${TABLE}.completed_rides ;; }
  measure: unique_drivers      { type: average sql: ${TABLE}.unique_drivers ;; }
  measure: demand_supply_ratio { type: average sql: ${TABLE}.demand_supply_ratio ;; value_format_name: decimal_2 }
  measure: avg_surge_multiplier { type: average sql: ${TABLE}.avg_surge_multiplier ;; value_format_name: decimal_2 }
  measure: avg_wait_seconds    { type: average sql: ${TABLE}.avg_wait_seconds ;; value_format_name: decimal_0 }
}
