"""Gold job: gold_daily_revenue — daily revenue mart by city."""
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
        rides.filter(F.col("ride_date").isNotNull())
        .groupBy(F.col("ride_date").alias("revenue_date"), "city_id")
        .agg(
            F.count("ride_id").alias("total_rides"),
            F.sum(F.when(F.col("ride_status") == "COMPLETED", 1).otherwise(0)).alias("completed_rides"),
            F.round(F.sum(F.coalesce("fare_amount", F.lit(0))), 2).alias("gross_revenue"),
            F.round(F.sum(F.coalesce("fare_amount", F.lit(0)) + F.coalesce("tip_amount", F.lit(0))
                          - F.coalesce("tax_amount", F.lit(0))), 2).alias("net_revenue"),
            F.round(F.sum(F.coalesce("tip_amount", F.lit(0))), 2).alias("total_tips"),
            F.round(F.sum(F.coalesce("tax_amount", F.lit(0))), 2).alias("total_tax"),
            F.round(F.avg(F.when(F.col("ride_status") == "COMPLETED", F.col("fare_amount"))), 2).alias("avg_fare"),
            F.round(F.avg(F.when(F.col("ride_status") == "COMPLETED", F.col("distance_km"))), 2).alias("avg_distance_km"),
            F.round(
                F.sum(F.when(F.col("surge_multiplier") > 1, F.col("fare_amount")).otherwise(0))
                / F.when(F.sum(F.coalesce("fare_amount", F.lit(0))) > 0,
                         F.sum(F.coalesce("fare_amount", F.lit(0)))), 4
            ).alias("surge_revenue_share"),
        )
        .withColumn("_generated_at", F.current_timestamp())
    )


def main(argv=None):
    args = su.base_arg_parser("Build gold_daily_revenue").parse_args(argv)
    spark = su.get_spark("gold_daily_revenue", temp_bucket=args.temp_bucket)
    ride_filter = f"ride_date = '{args.process_date}'" if args.process_date else None
    df = build(spark, args.project, args.silver_dataset, ride_filter)
    su.write_bq(df, f"{args.project}.{args.gold_dataset}.gold_daily_revenue",
                mode="overwrite", partition_field="revenue_date", cluster_fields=["city_id"])


if __name__ == "__main__":
    main(sys.argv[1:])
