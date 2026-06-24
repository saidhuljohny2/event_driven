"""Gold job: gold_active_rides — snapshot of in-flight rides.

Intended to run frequently (every few minutes) for near-real-time ops views.
"""
from __future__ import annotations

import sys

from pyspark.sql import functions as F

try:
    from common import spark_utils as su
except ImportError:  # pragma: no cover
    import spark_utils as su

ACTIVE_STATUSES = ["REQUESTED", "ASSIGNED", "IN_PROGRESS"]


def build(spark, project, silver_dataset):
    rides = su.read_bq(spark, f"{project}.{silver_dataset}.silver_rides")
    now = F.current_timestamp()
    return (
        rides.filter(F.col("ride_status").isin(ACTIVE_STATUSES))
        .filter(F.col("requested_at") >= F.expr("timestamp_sub(current_timestamp(), interval 1 day)"))
        .select(
            "ride_id", "city_id", "driver_id", "rider_id", "ride_status",
            "requested_at", "assigned_at", "arrived_at", "started_at",
            "requested_vehicle_type", "estimated_fare",
        )
        .withColumn("minutes_since_request",
                    F.round((F.unix_timestamp(now) - F.unix_timestamp("requested_at")) / 60.0, 1))
        .withColumn("minutes_in_progress",
                    F.round((F.unix_timestamp(now) - F.unix_timestamp("started_at")) / 60.0, 1))
        .withColumn("snapshot_at", now)
    )


def main(argv=None):
    args = su.base_arg_parser("Build gold_active_rides").parse_args(argv)
    spark = su.get_spark("gold_active_rides", temp_bucket=args.temp_bucket)
    df = build(spark, args.project, args.silver_dataset)
    su.write_bq(df, f"{args.project}.{args.gold_dataset}.gold_active_rides",
                mode="overwrite", cluster_fields=["city_id", "ride_status"])


if __name__ == "__main__":
    main(sys.argv[1:])
