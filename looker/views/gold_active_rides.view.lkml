view: gold_active_rides {
  sql_table_name: ride_gold.gold_active_rides ;;

  dimension: ride_id     { primary_key: yes type: string sql: ${TABLE}.ride_id ;; }
  dimension: city_id     { type: number sql: ${TABLE}.city_id ;; }
  dimension: driver_id   { type: number sql: ${TABLE}.driver_id ;; }
  dimension: ride_status { type: string sql: ${TABLE}.ride_status ;; }
  dimension: requested_vehicle_type { type: string sql: ${TABLE}.requested_vehicle_type ;; }
  dimension: minutes_since_request  { type: number sql: ${TABLE}.minutes_since_request ;; }
  dimension: minutes_in_progress    { type: number sql: ${TABLE}.minutes_in_progress ;; }

  measure: active_ride_count { type: count }
  measure: avg_minutes_since_request {
    type: average sql: ${minutes_since_request} ;; value_format_name: decimal_1
  }
}
