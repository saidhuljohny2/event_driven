# Cloud Composer — Batch Orchestration

Airflow DAG `ride_analytics_batch` orchestrates the daily Medallion batch flow.

## Workflow

```mermaid
flowchart LR
    start --> SP[silver_processing]
    SP --> GP[gold_processing]
    GP --> DQ[data_quality]
    DQ --> DR[dashboard_refresh]
    DR --> end_node[end]

    subgraph SP[silver_processing]
        sr[silver_rides] --> sd[silver_driver_activity]
        sg[silver_gps_tracking]
    end
    subgraph GP[gold_processing]
        gr[gold_daily_revenue]
        gc[gold_city_metrics]
        gd[gold_driver_performance]
        gh[gold_hourly_demand]
    end
    subgraph DQ[data_quality]
        d1[not_empty] --> d2[no_duplicates] --> d3[revenue_reconciles]
    end
```

## Reliability features

- **Retries**: 2 retries, exponential backoff (5 → 30 min).
- **SLA**: 2h per task; misses surface in the Airflow SLA dashboard.
- **Notifications**: `email_on_failure` + `on_failure_callback` (wire to Slack/PagerDuty).
- **Idempotent**: each run processes the `{{ ds }}` partition; Gold/Silver writes overwrite that partition.
- **Logging**: tasks log to Cloud Logging via Composer; failure callback emits structured logs.

## Deploy

```bash
# Upload DAG + supporting code
gcloud composer environments storage dags import \
  --environment=ride-composer --location=$REGION \
  --source=composer/dags/ride_analytics_batch_dag.py

# Set Composer env vars / Airflow Variables: GCP_PROJECT, GCP_REGION,
# CODE_BUCKET, STAGING_BUCKET, TEMP_BUCKET, DATAPROC_SA, ALERT_EMAIL, datasets.
```

## Test

```bash
pip install -r composer/requirements.txt
pytest composer/tests/ -v
```
