- dashboard: executive_dashboard
  title: "Executive Dashboard"
  layout: newspaper
  description: "Company-wide revenue, growth, and demand at a glance."
  preferred_viewer: dashboards-next
  refresh: 1 hour
  filters:
    - name: date_range
      title: "Date Range"
      type: field_filter
      default_value: "30 days"
      model: ride_analytics
      explore: gold_daily_revenue
      field: gold_daily_revenue.revenue_date
    - name: city
      title: "City"
      type: field_filter
      model: ride_analytics
      explore: gold_city_metrics
      field: gold_city_metrics.city_name

  elements:
    - title: "Net Revenue (selected period)"
      name: exec_net_revenue
      model: ride_analytics
      explore: gold_daily_revenue
      type: single_value
      measures: [gold_daily_revenue.net_revenue]
      listen: { date_range: gold_daily_revenue.revenue_date }
      row: 0
      col: 0
      width: 6
      height: 3

    - title: "Total Completed Rides"
      name: exec_completed_rides
      model: ride_analytics
      explore: gold_daily_revenue
      type: single_value
      measures: [gold_daily_revenue.completed_rides]
      listen: { date_range: gold_daily_revenue.revenue_date }
      row: 0
      col: 6
      width: 6
      height: 3

    - title: "Daily Revenue Trend"
      name: exec_revenue_trend
      model: ride_analytics
      explore: gold_daily_revenue
      type: looker_line
      dimensions: [gold_daily_revenue.revenue_date]
      measures: [gold_daily_revenue.gross_revenue, gold_daily_revenue.net_revenue]
      listen: { date_range: gold_daily_revenue.revenue_date }
      row: 3
      col: 0
      width: 12
      height: 6

    - title: "Revenue by City"
      name: exec_revenue_by_city
      model: ride_analytics
      explore: gold_city_metrics
      type: looker_bar
      dimensions: [gold_city_metrics.city_name]
      measures: [gold_city_metrics.completed_rides]
      sorts: [gold_city_metrics.completed_rides desc]
      listen: { date_range: gold_city_metrics.metric_date, city: gold_city_metrics.city_name }
      row: 9
      col: 0
      width: 6
      height: 6

    - title: "Avg Surge Multiplier by City"
      name: exec_surge
      model: ride_analytics
      explore: gold_city_metrics
      type: looker_column
      dimensions: [gold_city_metrics.city_name]
      measures: [gold_city_metrics.avg_surge_multiplier]
      listen: { date_range: gold_city_metrics.metric_date, city: gold_city_metrics.city_name }
      row: 9
      col: 6
      width: 6
      height: 6
