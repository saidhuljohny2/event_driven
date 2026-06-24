"""Common helpers for Dataproc Serverless PySpark jobs.

Provides:
  * SparkSession factory configured for the BigQuery connector
  * BigQuery read/write helpers
  * Audit column injection
  * Lightweight data-quality check framework
"""
from __future__ import annotations

import argparse
import logging
from dataclasses import dataclass, field
from typing import Callable, List

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

_LOGGER = logging.getLogger("dataproc")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def get_spark(app_name: str, temp_bucket: str | None = None) -> SparkSession:
    """Create a SparkSession configured for the BigQuery storage connector."""
    builder = (
        SparkSession.builder.appName(app_name)
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.sources.partitionOverwriteMode", "dynamic")
        .config("viewsEnabled", "true")
    )
    if temp_bucket:
        builder = builder.config("temporaryGcsBucket", temp_bucket)
    spark = builder.getOrCreate()
    spark.conf.set("spark.sql.legacy.timeParserPolicy", "CORRECTED")
    return spark


def read_bq(spark: SparkSession, table: str, filter_expr: str | None = None) -> DataFrame:
    """Read a BigQuery table (project.dataset.table) into a DataFrame."""
    reader = spark.read.format("bigquery").option("table", table)
    if filter_expr:
        reader = reader.option("filter", filter_expr)
    df = reader.load()
    _LOGGER.info("Read %s (filter=%s)", table, filter_expr)
    return df


def read_bq_query(spark: SparkSession, query: str) -> DataFrame:
    """Read the result of a BigQuery SQL query."""
    return spark.read.format("bigquery").option("query", query).load()


def write_bq(
    df: DataFrame,
    table: str,
    mode: str = "overwrite",
    partition_field: str | None = None,
    cluster_fields: List[str] | None = None,
) -> None:
    """Write a DataFrame to a BigQuery table using the indirect (GCS) writer."""
    writer = (
        df.write.format("bigquery")
        .option("table", table)
        .option("writeMethod", "indirect")
        .mode(mode)
    )
    if partition_field:
        writer = writer.option("partitionField", partition_field).option("partitionType", "DAY")
    if cluster_fields:
        writer = writer.option("clusteredFields", ",".join(cluster_fields))
    writer.save()
    _LOGGER.info("Wrote %s (mode=%s, partition=%s)", table, mode, partition_field)


def add_audit_columns(df: DataFrame, source: str) -> DataFrame:
    """Attach standard audit columns used across the Silver+ layers."""
    return (
        df.withColumn("_processed_at", F.current_timestamp())
        .withColumn("_source", F.lit(source))
        .withColumn(
            "_record_hash",
            F.sha2(F.concat_ws("||", *[F.coalesce(F.col(c).cast("string"), F.lit("")) for c in df.columns]), 256),
        )
    )


# ---------------------------------------------------------------------------
# Data Quality framework
# ---------------------------------------------------------------------------
@dataclass
class DQResult:
    name: str
    passed: bool
    failed_count: int
    detail: str = ""


@dataclass
class DQReport:
    job: str
    results: List[DQResult] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(r.passed for r in self.results)

    def add(self, result: DQResult) -> None:
        self.results.append(result)
        level = logging.INFO if result.passed else logging.ERROR
        _LOGGER.log(level, "[DQ:%s] %s passed=%s failed=%d %s",
                    self.job, result.name, result.passed, result.failed_count, result.detail)

    def raise_if_failed(self) -> None:
        failures = [r.name for r in self.results if not r.passed]
        if failures:
            raise ValueError(f"Data quality checks failed for {self.job}: {failures}")


def check_not_null(df: DataFrame, columns: List[str]) -> List[DQResult]:
    results = []
    for col in columns:
        cnt = df.filter(F.col(col).isNull()).count()
        results.append(DQResult(f"not_null:{col}", cnt == 0, cnt))
    return results


def check_unique(df: DataFrame, key_columns: List[str]) -> DQResult:
    total = df.count()
    distinct = df.select(*key_columns).distinct().count()
    dup = total - distinct
    return DQResult(f"unique:{'+'.join(key_columns)}", dup == 0, dup)


def check_non_negative(df: DataFrame, columns: List[str]) -> List[DQResult]:
    results = []
    for col in columns:
        cnt = df.filter(F.col(col) < 0).count()
        results.append(DQResult(f"non_negative:{col}", cnt == 0, cnt))
    return results


def dedupe_latest(df: DataFrame, key_columns: List[str], order_col: str) -> DataFrame:
    """Keep the latest record per key based on order_col (descending)."""
    from pyspark.sql.window import Window

    w = Window.partitionBy(*key_columns).orderBy(F.col(order_col).desc())
    return (
        df.withColumn("_rn", F.row_number().over(w))
        .filter(F.col("_rn") == 1)
        .drop("_rn")
    )


def base_arg_parser(description: str) -> argparse.ArgumentParser:
    """Standard CLI args shared by all jobs."""
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--project", required=True)
    p.add_argument("--bronze_dataset", default="ride_bronze")
    p.add_argument("--silver_dataset", default="ride_silver")
    p.add_argument("--gold_dataset", default="ride_gold")
    p.add_argument("--temp_bucket", required=False, help="GCS bucket for BQ indirect writes (no gs:// prefix).")
    p.add_argument("--process_date", required=False, help="YYYY-MM-DD; defaults to all available data.")
    p.add_argument("--fail_on_dq", action="store_true", help="Raise if any DQ check fails.")
    return p
