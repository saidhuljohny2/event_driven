"""Silver job: build silver_driver_activity.

Aggregates per-driver, per-day activity from silver_rides: trips, online/active
proxies, earnings, distance, ratings, and idle/utilization metrics.

Run:
  gcloud dataproc batches submit pyspark dataproc/silver/silver_driver_activity.py \
    --region=$REGION --deps-bucket=gs://$PROJECT_ID-staging \
    --py-files=gs://$PROJECT_ID-code/dataproc/common/spark_utils.py \
    -- --project=$PROJECT_ID --temp_bucket=$PROJECT_ID-temp
"""
from __future__ import annotations

import sys

from pyspark.sql import functions as F

try:
    from common import spark_utils as su
except ImportError:  # pragma: no cover
    import spark_utils as su


def build_driver_activity(spark, project, silver_dataset, ride_filter):
    rides = su.read_bq(spark, f"{project}.{silver_dataset}.silver_rides", ride_filter)

    completed = rides.filter(F.col("ride_status") == "COMPLETED")

    activity = (
        completed.groupBy("driver_id", "city_id", F.col("ride_date").alias("activity_date"))
        .agg(
            F.countDistinct("ride_id").alias("total_trips"),
            F.sum("fare_amount").alias("gross_fare"),
            F.sum("tip_amount").alias("total_tips"),
            F.sum("distance_km").alias("total_distance_km"),
            F.sum("duration_seconds").alias("total_drive_seconds"),
            F.avg("avg_speed_kmph").alias("avg_speed_kmph"),
            F.min("started_at").alias("first_trip_at"),
            F.max("completed_at").alias("last_trip_at"),
            F.sum(F.when(F.col("surge_multiplier") > 1, 1).otherwise(0)).alias("surge_trips"),
        )
        .withColumn(
            "active_span_hours",
            F.round((F.unix_timestamp("last_trip_at") - F.unix_timestamp("first_trip_at")) / 3600.0, 2),
        )
        .withColumn(
            "utilization_pct",
            F.when(
                F.col("active_span_hours") > 0,
                F.round((F.col("total_drive_seconds") / 3600.0) / F.col("active_span_hours") * 100, 2),
            ),
        )
        .withColumn("net_earnings", F.round(F.col("gross_fare") + F.col("total_tips"), 2))
        .withColumn(
            "_dq_status",
            F.when(F.col("total_trips") <= 0, F.lit("SUSPECT")).otherwise(F.lit("VALID")),
        )
    )
    return su.add_audit_columns(activity, source="silver_driver_activity")


def main(argv=None):
    args = su.base_arg_parser("Build silver_driver_activity").parse_args(argv)
    spark = su.get_spark("silver_driver_activity", temp_bucket=args.temp_bucket)

    ride_filter = f"ride_date = '{args.process_date}'" if args.process_date else None
    activity = build_driver_activity(spark, args.project, args.silver_dataset, ride_filter)

    report = su.DQReport(job="silver_driver_activity")
    for r in su.check_not_null(activity, ["driver_id", "activity_date"]):
        report.add(r)
    report.add(su.check_unique(activity, ["driver_id", "activity_date"]))

    su.write_bq(
        activity,
        f"{args.project}.{args.silver_dataset}.silver_driver_activity",
        mode="overwrite",
        partition_field="activity_date",
        cluster_fields=["driver_id", "city_id"],
    )

    if args.fail_on_dq:
        report.raise_if_failed()


if __name__ == "__main__":
    main(sys.argv[1:])
