view: gold_city_metrics {
  sql_table_name: ride_gold.gold_city_metrics ;;

  dimension_group: metric {
    type: time
    timeframes: [date, week, month]
    sql: ${TABLE}.metric_date ;;
    convert_tz: no
    datatype: date
  }

  dimension: city_id   { type: number sql: ${TABLE}.city_id ;; }
  dimension: city_name { type: string sql: ${TABLE}.city_name ;; }

  measure: total_requests      { type: sum sql: ${TABLE}.total_requests ;; }
  measure: completed_rides     { type: sum sql: ${TABLE}.completed_rides ;; }
  measure: incomplete_rides    { type: sum sql: ${TABLE}.incomplete_rides ;; }
  measure: completion_rate_pct { type: average sql: ${TABLE}.completion_rate_pct ;; value_format_name: decimal_1 }
  measure: avg_wait_seconds    { type: average sql: ${TABLE}.avg_wait_seconds ;; value_format_name: decimal_0 }
  measure: avg_ride_seconds    { type: average sql: ${TABLE}.avg_ride_seconds ;; value_format_name: decimal_0 }
  measure: active_drivers      { type: average sql: ${TABLE}.active_drivers ;; }
  measure: active_riders       { type: average sql: ${TABLE}.active_riders ;; }
  measure: avg_surge_multiplier { type: average sql: ${TABLE}.avg_surge_multiplier ;; value_format_name: decimal_2 }
}
