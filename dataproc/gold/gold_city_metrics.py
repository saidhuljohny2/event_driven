"""Gold job: gold_city_metrics — daily operational metrics per city."""
from __future__ import annotations

import sys

from pyspark.sql import functions as F

try:
    from common import spark_utils as su
except ImportError:  # pragma: no cover
    import spark_utils as su


def build(spark, project, silver_dataset, bronze_dataset, ride_filter):
    rides = su.read_bq(spark, f"{project}.{silver_dataset}.silver_rides", ride_filter)
    cities = su.read_bq(spark, f"{project}.{bronze_dataset}.bronze_cities")

    metrics = (
        rides.filter(F.col("ride_date").isNotNull())
        .groupBy(F.col("ride_date").alias("metric_date"), "city_id")
        .agg(
            F.count("ride_id").alias("total_requests"),
            F.sum(F.when(F.col("ride_status") == "COMPLETED", 1).otherwise(0)).alias("completed_rides"),
            F.sum(F.when(F.col("ride_status") != "COMPLETED", 1).otherwise(0)).alias("incomplete_rides"),
            F.round(F.avg("wait_seconds"), 1).alias("avg_wait_seconds"),
            F.round(F.avg(F.when(F.col("ride_status") == "COMPLETED", F.col("duration_seconds"))), 1).alias("avg_ride_seconds"),
            F.round(F.avg(F.when(F.col("ride_status") == "COMPLETED", F.col("distance_km"))), 2).alias("avg_distance_km"),
            F.countDistinct("driver_id").alias("active_drivers"),
            F.countDistinct("rider_id").alias("active_riders"),
            F.round(F.avg("surge_multiplier"), 3).alias("avg_surge_multiplier"),
        )
        .withColumn(
            "completion_rate_pct",
            F.round(F.col("completed_rides") / F.when(F.col("total_requests") > 0, F.col("total_requests")) * 100, 2),
        )
    )
    return (
        metrics.join(cities.select("city_id", "city_name"), on="city_id", how="left")
        .withColumn("_generated_at", F.current_timestamp())
    )


def main(argv=None):
    args = su.base_arg_parser("Build gold_city_metrics").parse_args(argv)
    spark = su.get_spark("gold_city_metrics", temp_bucket=args.temp_bucket)
    ride_filter = f"ride_date = '{args.process_date}'" if args.process_date else None
    df = build(spark, args.project, args.silver_dataset, args.bronze_dataset, ride_filter)
    su.write_bq(df, f"{args.project}.{args.gold_dataset}.gold_city_metrics",
                mode="overwrite", partition_field="metric_date", cluster_fields=["city_id"])


if __name__ == "__main__":
    main(sys.argv[1:])
