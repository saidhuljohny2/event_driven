# Looker — Dashboard Specifications

LookML for the three primary dashboards, built on the BigQuery Gold layer.

## Structure

```text
looker/
├── models/
│   └── ride_analytics.model.lkml     # connection, explores, datagroup caching
├── views/
│   ├── gold_daily_revenue.view.lkml
│   ├── gold_city_metrics.view.lkml
│   ├── gold_driver_performance.view.lkml
│   ├── gold_hourly_demand.view.lkml
│   └── gold_active_rides.view.lkml
└── dashboards/
    ├── executive.dashboard.lkml
    ├── operations.dashboard.lkml
    └── driver.dashboard.lkml
```

## Dashboards

### Executive Dashboard
Audience: leadership. Tiles: net revenue KPI, completed rides KPI, daily revenue
trend, revenue/rides by city, surge multiplier by city. Refresh hourly.

### Operations Dashboard
Audience: city ops / dispatch. Tiles: active rides KPI, active rides by status,
long-waiting active rides grid, hourly demand vs supply, demand/supply ratio grid,
avg wait time by city. Refresh every 5 minutes (near-real-time).

### Driver Dashboard
Audience: driver-ops / supply team. Tiles: top earners grid, earnings-per-trip,
avg utilization, total trips. Filterable by date + city.

## Setup

1. Create a Looker **BigQuery connection** named `ride_bigquery`.
2. Put this repo under a Looker project; ensure `include` paths resolve.
3. Deploy via Looker Git integration or the IDE.
4. Grant viewers access; the `ride_gold_daily` datagroup caches results for 1h
   (Operations explores can override caching for freshness).
