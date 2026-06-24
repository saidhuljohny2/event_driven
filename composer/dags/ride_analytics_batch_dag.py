"""Airflow DAG: ride_analytics_batch

Orchestrates the daily batch pipeline:

    Silver processing (Dataproc Serverless, parallel)
        -> Gold processing (Dataproc Serverless / BigQuery)
        -> Data quality validation (BigQuery checks)
        -> Dashboard refresh (active rides + demand forecast)

Features: retries with exponential backoff, SLA, failure notifications,
structured logging, and idempotent partition-scoped processing.
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta

from airflow import models
from airflow.operators.empty import EmptyOperator
from airflow.providers.google.cloud.operators.bigquery import (
    BigQueryCheckOperator,
    BigQueryInsertJobOperator,
)
from airflow.providers.google.cloud.operators.dataproc import (
    DataprocCreateBatchOperator,
)
from airflow.utils.task_group import TaskGroup
from airflow.utils.trigger_rule import TriggerRule

# ---------------------------------------------------------------------------
# Configuration (from Composer env vars / Airflow Variables)
# ---------------------------------------------------------------------------
PROJECT_ID = os.environ.get("GCP_PROJECT", "{{ var.value.gcp_project }}")
REGION = os.environ.get("GCP_REGION", "us-central1")
CODE_BUCKET = os.environ.get("CODE_BUCKET", f"{PROJECT_ID}-code")
STAGING_BUCKET = os.environ.get("STAGING_BUCKET", f"{PROJECT_ID}-staging")
TEMP_BUCKET = os.environ.get("TEMP_BUCKET", f"{PROJECT_ID}-temp")
DATAPROC_SA = os.environ.get("DATAPROC_SA", f"sa-dataproc@{PROJECT_ID}.iam.gserviceaccount.com")

BRONZE_DATASET = os.environ.get("BRONZE_DATASET", "ride_bronze")
SILVER_DATASET = os.environ.get("SILVER_DATASET", "ride_silver")
GOLD_DATASET = os.environ.get("GOLD_DATASET", "ride_gold")

ALERT_EMAIL = os.environ.get("ALERT_EMAIL", "data-oncall@example.com")
RUNTIME_VERSION = "2.2"

# Process the logical execution date partition (idempotent).
PROCESS_DATE = "{{ ds }}"


def _pyspark_batch(job_file: str, extra_args: list[str]) -> dict:
    """Build a Dataproc Serverless PySpark batch config."""
    return {
        "pyspark_batch": {
            "main_python_file_uri": f"gs://{CODE_BUCKET}/dataproc/{job_file}",
            "python_file_uris": [f"gs://{CODE_BUCKET}/dataproc/dataproc_common.zip"],
            "args": [
                f"--project={PROJECT_ID}",
                f"--bronze_dataset={BRONZE_DATASET}",
                f"--silver_dataset={SILVER_DATASET}",
                f"--gold_dataset={GOLD_DATASET}",
                f"--temp_bucket={TEMP_BUCKET}",
                *extra_args,
            ],
        },
        "runtime_config": {
            "version": RUNTIME_VERSION,
            "properties": {
                "spark.dynamicAllocation.enabled": "true",
                "spark.dynamicAllocation.minExecutors": "2",
                "spark.dynamicAllocation.maxExecutors": "20",
            },
        },
        "environment_config": {
            "execution_config": {
                "service_account": DATAPROC_SA,
                "staging_bucket": STAGING_BUCKET,
            }
        },
    }


def _batch_id(prefix: str) -> str:
    # Dataproc batch ids must be unique + lowercase; keep them short.
    return f"{prefix}-{{{{ ds_nodash }}}}-{uuid.uuid4().hex[:6]}"


default_args = {
    "owner": "data-engineering",
    "depends_on_past": False,
    "email": [ALERT_EMAIL],
    "email_on_failure": True,
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "retry_exponential_backoff": True,
    "max_retry_delay": timedelta(minutes=30),
    "sla": timedelta(hours=2),
}


def notify_failure(context):
    """Structured failure log hook (wire to Slack/PagerDuty as needed)."""
    ti = context.get("task_instance")
    import logging
    logging.error(
        "TASK FAILED dag=%s task=%s run=%s try=%s",
        ti.dag_id, ti.task_id, context.get("run_id"), ti.try_number,
    )


with models.DAG(
    dag_id="ride_analytics_batch",
    description="Daily Silver -> Gold -> DQ -> dashboard refresh for ride analytics.",
    schedule_interval="0 2 * * *",  # 02:00 daily
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    on_failure_callback=notify_failure,
    tags=["ride-analytics", "batch", "medallion"],
) as dag:

    start = EmptyOperator(task_id="start")

    # ---- Silver processing (parallel) ------------------------------------
    with TaskGroup(group_id="silver_processing") as silver_group:
        silver_rides = DataprocCreateBatchOperator(
            task_id="silver_rides",
            project_id=PROJECT_ID,
            region=REGION,
            batch=_pyspark_batch("silver/silver_rides.py",
                                 [f"--process_date={PROCESS_DATE}", "--fail_on_dq"]),
            batch_id=_batch_id("silver-rides"),
        )
        silver_gps = DataprocCreateBatchOperator(
            task_id="silver_gps_tracking",
            project_id=PROJECT_ID,
            region=REGION,
            batch=_pyspark_batch("silver/silver_gps_tracking.py",
                                 [f"--process_date={PROCESS_DATE}"]),
            batch_id=_batch_id("silver-gps"),
        )
        # driver_activity depends on silver_rides (same group, explicit order).
        silver_driver = DataprocCreateBatchOperator(
            task_id="silver_driver_activity",
            project_id=PROJECT_ID,
            region=REGION,
            batch=_pyspark_batch("silver/silver_driver_activity.py",
                                 [f"--process_date={PROCESS_DATE}"]),
            batch_id=_batch_id("silver-driver"),
        )
        silver_rides >> silver_driver

    # ---- Gold processing -------------------------------------------------
    with TaskGroup(group_id="gold_processing") as gold_group:
        gold_revenue = DataprocCreateBatchOperator(
            task_id="gold_daily_revenue",
            project_id=PROJECT_ID, region=REGION,
            batch=_pyspark_batch("gold/gold_daily_revenue.py", [f"--process_date={PROCESS_DATE}"]),
            batch_id=_batch_id("gold-revenue"),
        )
        gold_city = DataprocCreateBatchOperator(
            task_id="gold_city_metrics",
            project_id=PROJECT_ID, region=REGION,
            batch=_pyspark_batch("gold/gold_city_metrics.py", [f"--process_date={PROCESS_DATE}"]),
            batch_id=_batch_id("gold-city"),
        )
        gold_driver = DataprocCreateBatchOperator(
            task_id="gold_driver_performance",
            project_id=PROJECT_ID, region=REGION,
            batch=_pyspark_batch("gold/gold_driver_performance.py", [f"--process_date={PROCESS_DATE}"]),
            batch_id=_batch_id("gold-driver"),
        )
        gold_demand = DataprocCreateBatchOperator(
            task_id="gold_hourly_demand",
            project_id=PROJECT_ID, region=REGION,
            batch=_pyspark_batch("gold/gold_hourly_demand.py", [f"--process_date={PROCESS_DATE}"]),
            batch_id=_batch_id("gold-demand"),
        )

    # ---- Data quality validation (BigQuery) ------------------------------
    with TaskGroup(group_id="data_quality") as dq_group:
        dq_rides_not_empty = BigQueryCheckOperator(
            task_id="dq_silver_rides_not_empty",
            use_legacy_sql=False,
            location="US",
            sql=f"""
                SELECT COUNT(*) > 0
                FROM `{PROJECT_ID}.{SILVER_DATASET}.silver_rides`
                WHERE ride_date = '{PROCESS_DATE}'
            """,
        )
        dq_no_dupe_rides = BigQueryCheckOperator(
            task_id="dq_no_duplicate_rides",
            use_legacy_sql=False,
            location="US",
            sql=f"""
                SELECT LOGICAL_AND(c = 1)
                FROM (
                  SELECT ride_id, COUNT(*) c
                  FROM `{PROJECT_ID}.{SILVER_DATASET}.silver_rides`
                  WHERE ride_date = '{PROCESS_DATE}'
                  GROUP BY ride_id
                )
            """,
        )
        dq_revenue_reconciles = BigQueryCheckOperator(
            task_id="dq_revenue_reconciles",
            use_legacy_sql=False,
            location="US",
            sql=f"""
                SELECT ABS(
                  (SELECT IFNULL(SUM(gross_revenue),0)
                   FROM `{PROJECT_ID}.{GOLD_DATASET}.gold_daily_revenue`
                   WHERE revenue_date = '{PROCESS_DATE}')
                  -
                  (SELECT IFNULL(SUM(fare_amount),0)
                   FROM `{PROJECT_ID}.{SILVER_DATASET}.silver_rides`
                   WHERE ride_date = '{PROCESS_DATE}')
                ) < 1.0
            """,
        )

    # ---- Dashboard refresh ----------------------------------------------
    _ACTIVE_RIDES_SQL = f"""
        CREATE OR REPLACE TABLE `{PROJECT_ID}.{GOLD_DATASET}.gold_active_rides`
        CLUSTER BY city_id, ride_status AS
        SELECT ride_id, city_id, driver_id, rider_id, ride_status,
               requested_at, assigned_at, arrived_at, started_at,
               TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), requested_at, MINUTE) AS minutes_since_request,
               TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), started_at, MINUTE) AS minutes_in_progress,
               requested_vehicle_type, estimated_fare, CURRENT_TIMESTAMP() AS snapshot_at
        FROM `{PROJECT_ID}.{SILVER_DATASET}.silver_rides`
        WHERE ride_status IN ('REQUESTED','ASSIGNED','IN_PROGRESS')
          AND requested_at >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 DAY)
    """

    with TaskGroup(group_id="dashboard_refresh") as refresh_group:
        refresh_active_rides = BigQueryInsertJobOperator(
            task_id="refresh_active_rides",
            configuration={"query": {"query": _ACTIVE_RIDES_SQL, "useLegacySql": False}},
            location="US",
        )

    end = EmptyOperator(task_id="end", trigger_rule=TriggerRule.ALL_SUCCESS)

    start >> silver_group >> gold_group >> dq_group >> refresh_group >> end
