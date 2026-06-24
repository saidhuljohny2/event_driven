"""Gold job: gold_driver_performance — daily driver scorecard."""
from __future__ import annotations

import sys

from pyspark.sql import functions as F
from pyspark.sql.window import Window

try:
    from common import spark_utils as su
except ImportError:  # pragma: no cover
    import spark_utils as su


def build(spark, project, silver_dataset, bronze_dataset, activity_filter):
    activity = su.read_bq(spark, f"{project}.{silver_dataset}.silver_driver_activity", activity_filter)
    drivers = su.read_bq(spark, f"{project}.{bronze_dataset}.bronze_drivers")

    rank_w = Window.partitionBy("activity_date", "city_id").orderBy(F.col("net_earnings").desc())

    perf = (
        activity.filter(F.col("activity_date").isNotNull())
        .withColumn("earnings_per_trip",
                    F.round(F.col("net_earnings") / F.when(F.col("total_trips") > 0, F.col("total_trips")), 2))
        .withColumn("earnings_per_km",
                    F.round(F.col("net_earnings") / F.when(F.col("total_distance_km") > 0, F.col("total_distance_km")), 2))
        .withColumn("city_earnings_rank", F.rank().over(rank_w))
        .withColumnRenamed("activity_date", "metric_date")
    )
    return (
        perf.join(drivers.select("driver_id", "first_name", "last_name",
                                 F.col("rating").alias("driver_rating")),
                  on="driver_id", how="left")
        .withColumn("_generated_at", F.current_timestamp())
    )


def main(argv=None):
    args = su.base_arg_parser("Build gold_driver_performance").parse_args(argv)
    spark = su.get_spark("gold_driver_performance", temp_bucket=args.temp_bucket)
    activity_filter = f"activity_date = '{args.process_date}'" if args.process_date else None
    df = build(spark, args.project, args.silver_dataset, args.bronze_dataset, activity_filter)
    su.write_bq(df, f"{args.project}.{args.gold_dataset}.gold_driver_performance",
                mode="overwrite", partition_field="metric_date", cluster_fields=["driver_id"])


if __name__ == "__main__":
    main(sys.argv[1:])
