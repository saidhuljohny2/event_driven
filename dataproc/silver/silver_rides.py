"""Silver job: build silver_rides.

Reads bronze_ride_events + bronze_payment_events and pivots the per-ride
lifecycle events into a single conformed ride record with timestamps, fare,
distance, duration, status, and audit columns. Applies DQ + business rules.

Run (Dataproc Serverless):
  gcloud dataproc batches submit pyspark dataproc/silver/silver_rides.py \
    --region=$REGION --deps-bucket=gs://$PROJECT_ID-staging \
    --py-files=gs://$PROJECT_ID-code/dataproc/common/spark_utils.py \
    -- --project=$PROJECT_ID --temp_bucket=$PROJECT_ID-temp
"""
from __future__ import annotations

import sys

from pyspark.sql import functions as F

# Support both packaged (--py-files) and local imports.
try:
    from common import spark_utils as su
except ImportError:  # pragma: no cover
    import spark_utils as su


def build_silver_rides(spark, project, bronze_dataset, payment_filter, ride_filter):
    rides = su.read_bq(spark, f"{project}.{bronze_dataset}.bronze_ride_events", ride_filter)
    payments = su.read_bq(spark, f"{project}.{bronze_dataset}.bronze_payment_events", payment_filter)

    # Deduplicate raw events on event_id (defensive; Dataflow also dedups).
    rides = su.dedupe_latest(rides, ["event_id"], "_ingested_at")

    # One row per ride_id with first/last timestamps per lifecycle stage.
    def ts_when(event_type):
        return F.min(F.when(F.col("event_type") == event_type, F.col("event_timestamp")))

    def payload_num(event_type, json_path, cast="double"):
        return F.max(
            F.when(
                F.col("event_type") == event_type,
                F.get_json_object(F.col("payload"), json_path).cast(cast),
            )
        )

    ride_agg = (
        rides.groupBy("ride_id")
        .agg(
            F.max("city_id").alias("city_id"),
            F.max("rider_id").alias("rider_id"),
            F.max("driver_id").alias("driver_id"),
            F.max("vehicle_id").alias("vehicle_id"),
            ts_when("RIDE_REQUESTED").alias("requested_at"),
            ts_when("DRIVER_ASSIGNED").alias("assigned_at"),
            ts_when("DRIVER_ARRIVED").alias("arrived_at"),
            ts_when("RIDE_STARTED").alias("started_at"),
            ts_when("RIDE_COMPLETED").alias("completed_at"),
            payload_num("RIDE_COMPLETED", "$.distance_km").alias("distance_km"),
            payload_num("RIDE_COMPLETED", "$.duration_seconds").alias("duration_seconds"),
            payload_num("RIDE_COMPLETED", "$.fare_amount").alias("fare_amount"),
            payload_num("RIDE_COMPLETED", "$.surge_multiplier").alias("surge_multiplier"),
            payload_num("RIDE_REQUESTED", "$.estimated_fare").alias("estimated_fare"),
            F.max(
                F.when(
                    F.col("event_type") == "RIDE_REQUESTED",
                    F.get_json_object(F.col("payload"), "$.requested_vehicle_type"),
                )
            ).alias("requested_vehicle_type"),
        )
    )

    # Payment rollup per ride.
    pay_agg = (
        su.dedupe_latest(payments, ["ride_id"], "_ingested_at")
        .groupBy("ride_id")
        .agg(
            F.max("payment_id").alias("payment_id"),
            F.max("amount").alias("paid_amount"),
            F.max("tip_amount").alias("tip_amount"),
            F.max("tax_amount").alias("tax_amount"),
            F.max("payment_method").alias("payment_method"),
            F.max("payment_status").alias("payment_status"),
            F.max("event_timestamp").alias("paid_at"),
        )
    )

    joined = ride_agg.join(pay_agg, on="ride_id", how="left")

    # ---- Business rules + derived columns --------------------------------
    silver = (
        joined
        .withColumn("ride_date", F.to_date("requested_at"))
        .withColumn(
            "wait_seconds",
            F.when(
                F.col("arrived_at").isNotNull() & F.col("started_at").isNotNull(),
                F.unix_timestamp("started_at") - F.unix_timestamp("arrived_at"),
            ),
        )
        .withColumn(
            "ride_status",
            F.when(F.col("completed_at").isNotNull(), F.lit("COMPLETED"))
            .when(F.col("started_at").isNotNull(), F.lit("IN_PROGRESS"))
            .when(F.col("assigned_at").isNotNull(), F.lit("ASSIGNED"))
            .when(F.col("requested_at").isNotNull(), F.lit("REQUESTED"))
            .otherwise(F.lit("UNKNOWN")),
        )
        .withColumn(
            "is_payment_complete",
            F.when(F.col("payment_status") == "SUCCESS", F.lit(True)).otherwise(F.lit(False)),
        )
        .withColumn(
            "avg_speed_kmph",
            F.when(
                (F.col("duration_seconds") > 0) & F.col("distance_km").isNotNull(),
                F.round(F.col("distance_km") / (F.col("duration_seconds") / 3600.0), 2),
            ),
        )
        # DQ flag: completed rides must have positive distance + fare.
        .withColumn(
            "_dq_status",
            F.when(
                (F.col("ride_status") == "COMPLETED")
                & ((F.col("distance_km") <= 0) | (F.col("fare_amount") <= 0)),
                F.lit("SUSPECT"),
            ).otherwise(F.lit("VALID")),
        )
    )
    return su.add_audit_columns(silver, source="silver_rides")


def main(argv=None):
    args = su.base_arg_parser("Build silver_rides").parse_args(argv)
    spark = su.get_spark("silver_rides", temp_bucket=args.temp_bucket)

    ride_filter = pay_filter = None
    if args.process_date:
        ride_filter = pay_filter = f"event_date = '{args.process_date}'"

    silver = build_silver_rides(
        spark, args.project, args.bronze_dataset, pay_filter, ride_filter
    )

    # ---- Data quality ----------------------------------------------------
    report = su.DQReport(job="silver_rides")
    for r in su.check_not_null(silver, ["ride_id", "city_id", "ride_status"]):
        report.add(r)
    report.add(su.check_unique(silver, ["ride_id"]))
    for r in su.check_non_negative(silver.fillna({"fare_amount": 0, "distance_km": 0}),
                                   ["fare_amount", "distance_km"]):
        report.add(r)

    su.write_bq(
        silver,
        f"{args.project}.{args.silver_dataset}.silver_rides",
        mode="overwrite",
        partition_field="ride_date",
        cluster_fields=["city_id", "ride_status"],
    )

    if args.fail_on_dq:
        report.raise_if_failed()


if __name__ == "__main__":
    main(sys.argv[1:])
