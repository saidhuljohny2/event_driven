# Architecture — Real-Time Ride Tracking & Analytics Platform

## 1. Design Goals

- **Event-driven first**: ingest the ride lifecycle as immutable events.
- **Exactly-once-ish**: dedup on `event_id`, idempotent writes, replayable RAW zone.
- **Separation of concerns**: streaming (low latency) vs batch (heavy transforms).
- **Medallion layering**: predictable data quality gradient RAW → BRONZE → SILVER → GOLD.
- **Operability**: every component emits metrics + structured logs; alerting on SLOs.

## 2. End-to-End Flow

```mermaid
sequenceDiagram
    participant App as Mobile App
    participant PS as Pub/Sub topic
    participant DF as Dataflow (Beam)
    participant GCS as GCS RAW
    participant BQ as BigQuery Bronze
    participant DLQ as Pub/Sub DLQ
    participant DP as Dataproc (PySpark)
    participant CMP as Composer

    App->>PS: publish event (RIDE_REQUESTED ...)
    PS->>DF: pull (streaming)
    DF->>DF: validate schema + parse ts + dedup
    alt valid
        DF->>GCS: write raw JSON copy
        DF->>BQ: write Bronze row (routed by event_type)
    else invalid
        DF->>DLQ: publish with error metadata
    end
    CMP->>DP: trigger Silver job (scheduled)
    DP->>BQ: write Silver tables
    CMP->>DP: trigger Gold job
    DP->>BQ: write Gold marts
```

## 3. Event Lifecycle & State Machine

```mermaid
stateDiagram-v2
    [*] --> RIDE_REQUESTED
    RIDE_REQUESTED --> DRIVER_ASSIGNED
    DRIVER_ASSIGNED --> DRIVER_ARRIVED
    DRIVER_ARRIVED --> RIDE_STARTED
    RIDE_STARTED --> GPS_UPDATE: 0..N
    GPS_UPDATE --> GPS_UPDATE
    RIDE_STARTED --> RIDE_COMPLETED
    GPS_UPDATE --> RIDE_COMPLETED
    RIDE_COMPLETED --> PAYMENT_COMPLETED
    PAYMENT_COMPLETED --> [*]
```

## 4. Component Responsibilities

### Pub/Sub
- `ride-events-topic`: single ingest topic for all event types (keeps ordering simple, routing done downstream).
- `ride-events-dlq`: dead-letter for messages that fail validation/processing.
- Subscription `ride-events-sub` feeds Dataflow.

### Dataflow (Apache Beam, Python)
Streaming job that:
1. Reads from `ride-events-sub`.
2. Validates each message against JSON Schema for its `event_type`.
3. Routes invalid messages to DLQ with error context.
4. Deduplicates on `event_id` (stateful, windowed).
5. Parses/normalizes timestamps to UTC.
6. Routes by event type into 3 logical groups.
7. Writes a RAW JSON copy to GCS (replay/audit).
8. Streams typed rows into BigQuery Bronze tables.

### BigQuery (Medallion)
- `ride_bronze`: 3 tables (events, gps, payments), partitioned by `event_date`, clustered by high-cardinality filter columns.
- `ride_silver`: conformed `silver_rides`, `silver_driver_activity`, `silver_gps_tracking` with audit columns + DQ status.
- `ride_gold`: business marts (revenue, city, driver, demand, active rides).

### Dataproc Serverless (PySpark)
- Silver jobs: read Bronze, apply DQ + business rules + dedup, write Silver.
- Gold jobs: read Silver, aggregate, write Gold.

### Cloud Composer (Airflow)
Orchestrates: Silver → Gold → DQ validation → dashboard refresh, with retries, SLA, alerting.

### Cloud Functions
Event-driven operational alerts (stationary driver, long ride, missing payment, surge).

## 5. Partitioning & Clustering Strategy

| Table                  | Partition         | Cluster                                    |
|------------------------|-------------------|--------------------------------------------|
| bronze_ride_events     | `event_date` DAY  | `event_type`, `city_id`                    |
| bronze_gps_events      | `event_date` DAY  | `ride_id`, `driver_id`                      |
| bronze_payment_events  | `event_date` DAY  | `payment_status`, `city_id`                 |
| silver_rides           | `ride_date` DAY   | `city_id`, `ride_status`                    |
| silver_driver_activity | `activity_date`   | `driver_id`, `city_id`                      |
| silver_gps_tracking    | `event_date` DAY  | `ride_id`, `driver_id`                      |
| gold_daily_revenue     | `revenue_date`    | `city_id`                                   |
| gold_city_metrics      | `metric_date`     | `city_id`                                   |
| gold_driver_performance| `metric_date`     | `driver_id`                                 |
| gold_hourly_demand     | `demand_date`     | `city_id`, `demand_hour`                    |

## 6. Security Model

- Per-component **service accounts** with least privilege (see Terraform `service_accounts` module).
- **Secret Manager** for Cloud SQL creds + connection strings; accessed at runtime via IAM.
- VPC-SC / private IP recommended for Cloud SQL in production (out of scope for sample).
- CMEK optional for GCS/BQ in regulated environments.

## 7. Scaling & Cost Notes

- Dataflow streaming autoscaling with `max_num_workers`; use streaming engine.
- BigQuery partitioning prunes scan cost; require partition filter on large tables.
- Dataproc Serverless scales per-batch; no idle cluster cost.
- GCS lifecycle rules tier RAW data to Nearline/Coldline after N days.
