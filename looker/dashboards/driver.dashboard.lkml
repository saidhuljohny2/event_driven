- dashboard: driver_dashboard
  title: "Driver Dashboard"
  layout: newspaper
  description: "Driver performance, earnings, and utilization."
  preferred_viewer: dashboards-next
  refresh: 1 hour
  filters:
    - name: date_range
      title: "Date Range"
      type: field_filter
      default_value: "7 days"
      model: ride_analytics
      explore: gold_driver_performance
      field: gold_driver_performance.metric_date
    - name: city
      title: "City"
      type: field_filter
      model: ride_analytics
      explore: gold_driver_performance
      field: gold_driver_performance.city_id

  elements:
    - title: "Top Earning Drivers"
      name: drv_top_earners
      model: ride_analytics
      explore: gold_driver_performance
      type: looker_grid
      dimensions: [gold_driver_performance.driver_name, gold_driver_performance.city_id]
      measures: [gold_driver_performance.net_earnings, gold_driver_performance.total_trips,
                 gold_driver_performance.avg_rating]
      sorts: [gold_driver_performance.net_earnings desc]
      limit: 25
      listen: { date_range: gold_driver_performance.metric_date, city: gold_driver_performance.city_id }
      row: 0
      col: 0
      width: 12
      height: 6

    - title: "Earnings per Trip Distribution"
      name: drv_earnings_per_trip
      model: ride_analytics
      explore: gold_driver_performance
      type: looker_column
      dimensions: [gold_driver_performance.driver_name]
      measures: [gold_driver_performance.earnings_per_trip]
      sorts: [gold_driver_performance.earnings_per_trip desc]
      limit: 20
      listen: { date_range: gold_driver_performance.metric_date, city: gold_driver_performance.city_id }
      row: 6
      col: 0
      width: 6
      height: 6

    - title: "Avg Utilization %"
      name: drv_utilization
      model: ride_analytics
      explore: gold_driver_performance
      type: single_value
      measures: [gold_driver_performance.avg_utilization]
      listen: { date_range: gold_driver_performance.metric_date, city: gold_driver_performance.city_id }
      row: 6
      col: 6
      width: 3
      height: 6

    - title: "Total Trips"
      name: drv_total_trips
      model: ride_analytics
      explore: gold_driver_performance
      type: single_value
      measures: [gold_driver_performance.total_trips]
      listen: { date_range: gold_driver_performance.metric_date, city: gold_driver_performance.city_id }
      row: 6
      col: 9
      width: 3
      height: 6
