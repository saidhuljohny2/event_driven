# Dataproc Serverless — PySpark Batch Jobs

PySpark jobs that transform the Medallion layers on Dataproc Serverless
(no cluster management). Spark + the BigQuery connector are provided by the
serverless runtime; `requirements.txt` is only for local unit testing.

## Layout

```text
dataproc/
├── common/
│   └── spark_utils.py        # SparkSession, BQ IO, audit cols, DQ framework
├── silver/
│   ├── silver_rides.py
│   ├── silver_gps_tracking.py
│   └── silver_driver_activity.py
├── gold/
│   ├── gold_daily_revenue.py
│   ├── gold_city_metrics.py
│   ├── gold_driver_performance.py
│   ├── gold_hourly_demand.py
│   └── gold_active_rides.py
├── tests/
│   └── test_silver_transforms.py
├── requirements.txt
└── submit_batch.sh
```

## Silver jobs

| Job                        | Reads                                   | Writes                       |
|----------------------------|-----------------------------------------|------------------------------|
| `silver_rides`             | bronze_ride_events, bronze_payment_events | silver_rides               |
| `silver_gps_tracking`      | bronze_gps_events                       | silver_gps_tracking          |
| `silver_driver_activity`   | silver_rides                            | silver_driver_activity       |

Each job applies: **dedup** (on event_id), **business rules**, **data-quality checks**
(not-null, uniqueness, non-negative), and **audit columns** (`_processed_at`,
`_source`, `_record_hash`, `_dq_status`).

## Run

```bash
# Local unit tests
pip install -r requirements.txt
pytest tests/ -v

# Submit to Dataproc Serverless
PROJECT_ID=$PROJECT_ID REGION=$REGION bash submit_batch.sh silver/silver_rides.py
PROJECT_ID=$PROJECT_ID REGION=$REGION bash submit_batch.sh silver/silver_gps_tracking.py
PROJECT_ID=$PROJECT_ID REGION=$REGION bash submit_batch.sh silver/silver_driver_activity.py
```

Pass `--process_date YYYY-MM-DD` for incremental processing of a single partition.
