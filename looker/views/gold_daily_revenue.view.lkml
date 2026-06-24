view: gold_daily_revenue {
  sql_table_name: ride_gold.gold_daily_revenue ;;

  dimension_group: revenue {
    type: time
    timeframes: [date, week, month, quarter, year]
    sql: ${TABLE}.revenue_date ;;
    convert_tz: no
    datatype: date
  }

  dimension: city_id { type: number sql: ${TABLE}.city_id ;; }

  measure: total_rides       { type: sum sql: ${TABLE}.total_rides ;; }
  measure: completed_rides   { type: sum sql: ${TABLE}.completed_rides ;; }
  measure: gross_revenue     { type: sum sql: ${TABLE}.gross_revenue ;; value_format_name: decimal_2 }
  measure: net_revenue       { type: sum sql: ${TABLE}.net_revenue ;; value_format_name: decimal_2 }
  measure: total_tips        { type: sum sql: ${TABLE}.total_tips ;; value_format_name: decimal_2 }
  measure: avg_fare          { type: average sql: ${TABLE}.avg_fare ;; value_format_name: decimal_2 }
  measure: avg_distance_km   { type: average sql: ${TABLE}.avg_distance_km ;; value_format_name: decimal_2 }
  measure: surge_revenue_share { type: average sql: ${TABLE}.surge_revenue_share ;; value_format_name: percent_2 }
}
