"""Local unit tests for Silver transforms.

These run against a local SparkSession and skip automatically if pyspark
is not installed in the environment.
"""
import sys
import pathlib

import pytest

pyspark = pytest.importorskip("pyspark")

from pyspark.sql import SparkSession  # noqa: E402

# Make common + silver importable.
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "common"))

from common import spark_utils as su  # noqa: E402


@pytest.fixture(scope="session")
def spark():
    s = (
        SparkSession.builder.master("local[2]")
        .appName("silver-tests")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    yield s
    s.stop()


def test_dedupe_latest_keeps_one_per_key(spark):
    df = spark.createDataFrame(
        [
            ("e1", "2026-06-24T09:00:00", "a"),
            ("e1", "2026-06-24T09:05:00", "b"),
            ("e2", "2026-06-24T09:00:00", "c"),
        ],
        ["event_id", "_ingested_at", "val"],
    )
    out = su.dedupe_latest(df, ["event_id"], "_ingested_at")
    rows = {r["event_id"]: r["val"] for r in out.collect()}
    assert out.count() == 2
    assert rows["e1"] == "b"  # latest wins


def test_check_unique_detects_duplicates(spark):
    df = spark.createDataFrame([("r1",), ("r1",), ("r2",)], ["ride_id"])
    result = su.check_unique(df, ["ride_id"])
    assert not result.passed
    assert result.failed_count == 1


def test_check_not_null(spark):
    df = spark.createDataFrame([(1, None), (2, "x")], ["id", "name"])
    results = su.check_not_null(df, ["name"])
    assert results[0].failed_count == 1


def test_add_audit_columns(spark):
    df = spark.createDataFrame([(1,)], ["id"])
    out = su.add_audit_columns(df, "unit-test")
    assert {"_processed_at", "_source", "_record_hash"}.issubset(set(out.columns))
    assert out.collect()[0]["_source"] == "unit-test"
