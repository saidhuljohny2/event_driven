"""Gold job: gold_hourly_demand — hourly demand/supply signal per city."""
from __future__ import annotations

import sys

from pyspark.sql import functions as F

try:
    from common import spark_utils as su
except ImportError:  # pragma: no cover
    import spark_utils as su


def build(spark, project, silver_dataset, ride_filter):
    rides = su.read_bq(spark, f"{project}.{silver_dataset}.silver_rides", ride_filter)
    return (
        rides.filter(F.col("requested_at").isNotNull())
        .withColumn("demand_date", F.to_date("requested_at"))
        .withColumn("demand_hour", F.hour("requested_at"))
        .groupBy("demand_date", "demand_hour", "city_id")
        .agg(
            F.count("ride_id").alias("ride_requests"),
            F.sum(F.when(F.col("ride_status") == "COMPLETED", 1).otherwise(0)).alias("completed_rides"),
            F.countDistinct("driver_id").alias("unique_drivers"),
            F.countDistinct("rider_id").alias("unique_riders"),
            F.round(F.avg("surge_multiplier"), 3).alias("avg_surge_multiplier"),
            F.round(F.avg("wait_seconds"), 1).alias("avg_wait_seconds"),
        )
        .withColumn(
            "demand_supply_ratio",
            F.round(F.col("ride_requests") / F.when(F.col("unique_drivers") > 0, F.col("unique_drivers")), 2),
        )
        .withColumn("_generated_at", F.current_timestamp())
    )


def main(argv=None):
    args = su.base_arg_parser("Build gold_hourly_demand").parse_args(argv)
    spark = su.get_spark("gold_hourly_demand", temp_bucket=args.temp_bucket)
    ride_filter = f"ride_date = '{args.process_date}'" if args.process_date else None
    df = build(spark, args.project, args.silver_dataset, ride_filter)
    su.write_bq(df, f"{args.project}.{args.gold_dataset}.gold_hourly_demand",
                mode="overwrite", partition_field="demand_date", cluster_fields=["city_id", "demand_hour"])


if __name__ == "__main__":
    main(sys.argv[1:])
