- dashboard: operations_dashboard
  title: "Operations Dashboard"
  layout: newspaper
  description: "Live operational health: demand/supply, wait times, active rides."
  preferred_viewer: dashboards-next
  refresh: 5 minutes
  filters:
    - name: city
      title: "City"
      type: field_filter
      model: ride_analytics
      explore: gold_city_metrics
      field: gold_city_metrics.city_name

  elements:
    - title: "Active Rides (now)"
      name: ops_active_rides
      model: ride_analytics
      explore: gold_active_rides
      type: single_value
      measures: [gold_active_rides.active_ride_count]
      row: 0
      col: 0
      width: 4
      height: 3

    - title: "Active Rides by Status"
      name: ops_active_by_status
      model: ride_analytics
      explore: gold_active_rides
      type: looker_pie
      dimensions: [gold_active_rides.ride_status]
      measures: [gold_active_rides.active_ride_count]
      row: 0
      col: 4
      width: 4
      height: 3

    - title: "Long-Waiting Active Rides (> 10 min)"
      name: ops_long_wait
      model: ride_analytics
      explore: gold_active_rides
      type: looker_grid
      dimensions: [gold_active_rides.ride_id, gold_active_rides.city_id,
                   gold_active_rides.ride_status, gold_active_rides.minutes_since_request]
      filters: { gold_active_rides.minutes_since_request: ">10" }
      sorts: [gold_active_rides.minutes_since_request desc]
      row: 0
      col: 8
      width: 4
      height: 3

    - title: "Hourly Demand vs Supply"
      name: ops_demand_supply
      model: ride_analytics
      explore: gold_hourly_demand
      type: looker_line
      dimensions: [gold_hourly_demand.demand_hour]
      measures: [gold_hourly_demand.ride_requests, gold_hourly_demand.unique_drivers]
      listen: { city: gold_hourly_demand.city_id }
      row: 3
      col: 0
      width: 8
      height: 6

    - title: "Demand/Supply Ratio Heat (hour x city)"
      name: ops_ratio
      model: ride_analytics
      explore: gold_hourly_demand
      type: looker_grid
      dimensions: [gold_hourly_demand.city_id, gold_hourly_demand.demand_hour]
      measures: [gold_hourly_demand.demand_supply_ratio]
      row: 3
      col: 8
      width: 4
      height: 6

    - title: "Avg Wait Time by City"
      name: ops_wait
      model: ride_analytics
      explore: gold_city_metrics
      type: looker_column
      dimensions: [gold_city_metrics.city_name]
      measures: [gold_city_metrics.avg_wait_seconds]
      listen: { city: gold_city_metrics.city_name }
      row: 9
      col: 0
      width: 12
      height: 5
