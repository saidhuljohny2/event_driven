"""Silver job: build silver_gps_tracking.

Cleans bronze_gps_events: dedup, valid-coordinate filtering, ordering per ride,
and derives inter-ping distance/time deltas for downstream analytics.

Run:
  gcloud dataproc batches submit pyspark dataproc/silver/silver_gps_tracking.py \
    --region=$REGION --deps-bucket=gs://$PROJECT_ID-staging \
    --py-files=gs://$PROJECT_ID-code/dataproc/common/spark_utils.py \
    -- --project=$PROJECT_ID --temp_bucket=$PROJECT_ID-temp
"""
from __future__ import annotations

import sys

from pyspark.sql import functions as F
from pyspark.sql.window import Window

try:
    from common import spark_utils as su
except ImportError:  # pragma: no cover
    import spark_utils as su

EARTH_RADIUS_KM = 6371.0


def _haversine(lat1, lon1, lat2, lon2):
    """Great-circle distance (km) between two points as a Spark column expr."""
    dlat = F.radians(lat2 - lat1)
    dlon = F.radians(lon2 - lon1)
    a = (
        F.sin(dlat / 2) ** 2
        + F.cos(F.radians(lat1)) * F.cos(F.radians(lat2)) * F.sin(dlon / 2) ** 2
    )
    return F.lit(EARTH_RADIUS_KM) * 2 * F.asin(F.sqrt(a))


def build_silver_gps(spark, project, bronze_dataset, gps_filter):
    gps = su.read_bq(spark, f"{project}.{bronze_dataset}.bronze_gps_events", gps_filter)
    gps = su.dedupe_latest(gps, ["event_id"], "_ingested_at")

    # Business rule: drop pings with invalid coordinates or absurd speed.
    cleaned = gps.filter(
        F.col("latitude").between(-90, 90)
        & F.col("longitude").between(-180, 180)
        & (F.coalesce(F.col("speed_kmph"), F.lit(0)) <= 200)
    )

    w = Window.partitionBy("ride_id").orderBy("event_timestamp")
    enriched = (
        cleaned
        .withColumn("event_date", F.to_date("event_timestamp"))
        .withColumn("prev_lat", F.lag("latitude").over(w))
        .withColumn("prev_lon", F.lag("longitude").over(w))
        .withColumn("prev_ts", F.lag("event_timestamp").over(w))
        .withColumn(
            "segment_distance_km",
            F.when(
                F.col("prev_lat").isNotNull(),
                F.round(_haversine(F.col("prev_lat"), F.col("prev_lon"),
                                   F.col("latitude"), F.col("longitude")), 4),
            ).otherwise(F.lit(0.0)),
        )
        .withColumn(
            "segment_seconds",
            F.when(
                F.col("prev_ts").isNotNull(),
                F.unix_timestamp("event_timestamp") - F.unix_timestamp("prev_ts"),
            ).otherwise(F.lit(0)),
        )
        .withColumn("ping_sequence", F.row_number().over(w))
        .withColumn(
            "_dq_status",
            F.when(F.col("segment_distance_km") > 5, F.lit("SUSPECT_JUMP")).otherwise(F.lit("VALID")),
        )
        .drop("prev_lat", "prev_lon", "prev_ts", "payload")
    )
    return su.add_audit_columns(enriched, source="silver_gps_tracking")


def main(argv=None):
    args = su.base_arg_parser("Build silver_gps_tracking").parse_args(argv)
    spark = su.get_spark("silver_gps_tracking", temp_bucket=args.temp_bucket)

    gps_filter = f"event_date = '{args.process_date}'" if args.process_date else None
    silver = build_silver_gps(spark, args.project, args.bronze_dataset, gps_filter)

    report = su.DQReport(job="silver_gps_tracking")
    for r in su.check_not_null(silver, ["ride_id", "latitude", "longitude", "event_timestamp"]):
        report.add(r)
    report.add(su.check_unique(silver, ["event_id"]))

    su.write_bq(
        silver,
        f"{args.project}.{args.silver_dataset}.silver_gps_tracking",
        mode="overwrite",
        partition_field="event_date",
        cluster_fields=["ride_id", "driver_id"],
    )

    if args.fail_on_dq:
        report.raise_if_failed()


if __name__ == "__main__":
    main(sys.argv[1:])
