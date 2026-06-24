view: gold_driver_performance {
  sql_table_name: ride_gold.gold_driver_performance ;;

  dimension_group: metric {
    type: time
    timeframes: [date, week, month]
    sql: ${TABLE}.metric_date ;;
    convert_tz: no
    datatype: date
  }

  dimension: driver_id  { type: number sql: ${TABLE}.driver_id ;; }
  dimension: driver_name { type: string sql: CONCAT(${TABLE}.first_name, ' ', ${TABLE}.last_name) ;; }
  dimension: city_id    { type: number sql: ${TABLE}.city_id ;; }
  dimension: city_earnings_rank { type: number sql: ${TABLE}.city_earnings_rank ;; }

  measure: total_trips       { type: sum sql: ${TABLE}.total_trips ;; }
  measure: net_earnings      { type: sum sql: ${TABLE}.net_earnings ;; value_format_name: decimal_2 }
  measure: total_distance_km { type: sum sql: ${TABLE}.total_distance_km ;; value_format_name: decimal_1 }
  measure: avg_utilization   { type: average sql: ${TABLE}.utilization_pct ;; value_format_name: decimal_1 }
  measure: earnings_per_trip { type: average sql: ${TABLE}.earnings_per_trip ;; value_format_name: decimal_2 }
  measure: earnings_per_km   { type: average sql: ${TABLE}.earnings_per_km ;; value_format_name: decimal_2 }
  measure: avg_rating        { type: average sql: ${TABLE}.driver_rating ;; value_format_name: decimal_2 }
}
