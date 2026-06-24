"""Pipeline assembly for the ride events streaming job.

Flow:
    Pub/Sub sub
        -> ParseEvent  ──(bad json)──┐
        -> ValidateEvent ─(invalid)──┤-> DLQ topic
        -> dedup (stateful)          │
        -> RAW copy to GCS           │
        -> BuildBronzeRow (routed)   │
             -> BQ bronze_ride_events
             -> BQ bronze_gps_events
             -> BQ bronze_payment_events
"""
from __future__ import annotations

import logging

import apache_beam as beam
from apache_beam.io.gcp.bigquery import BigQueryDisposition, WriteToBigQuery
from apache_beam.io.gcp.pubsub import ReadFromPubSub, WriteToPubSub
from apache_beam.transforms.window import FixedWindows

from . import schemas, transforms
from .options import RidePipelineOptions

_LOGGER = logging.getLogger("ride_pipeline.pipeline")


def _bq_table_spec(project: str, dataset: str, table: str) -> str:
    return f"{project}:{dataset}.{table}"


def build_pipeline(p: beam.Pipeline, opts: RidePipelineOptions) -> None:
    """Construct the full streaming pipeline graph on pipeline ``p``."""

    # ---- 1. Read raw bytes from Pub/Sub ----------------------------------
    raw_messages = (
        p
        | "ReadPubSub" >> ReadFromPubSub(subscription=opts.input_subscription)
    )

    # ---- 2. Parse JSON ----------------------------------------------------
    parsed = (
        raw_messages
        | "ParseEvent" >> beam.ParDo(transforms.ParseEvent()).with_outputs(
            transforms.TAG_INVALID, main="valid"
        )
    )

    # ---- 3. Validate against JSON schema ---------------------------------
    validated = (
        parsed.valid
        | "ValidateEvent" >> beam.ParDo(transforms.ValidateEvent()).with_outputs(
            transforms.TAG_INVALID, main="valid"
        )
    )

    # ---- 4. Dead-letter routing ------------------------------------------
    dead_letters = (
        (parsed[transforms.TAG_INVALID], validated[transforms.TAG_INVALID])
        | "FlattenDLQ" >> beam.Flatten()
    )
    (
        dead_letters
        | "FormatDLQ" >> beam.ParDo(transforms.FormatDeadLetter())
        | "WriteDLQ" >> WriteToPubSub(topic=opts.dlq_topic)
    )

    # ---- 5. Deduplicate on event_id --------------------------------------
    deduped = (
        validated.valid
        | "KeyByEventId" >> beam.ParDo(transforms.KeyByEventId())
        | "Dedup" >> beam.ParDo(transforms.DeduplicateEvents())
    )

    # ---- 6. Write RAW copy to GCS (windowed file writes) -----------------
    (
        deduped
        | "FormatRaw" >> beam.ParDo(transforms.FormatRawForGcs())
        | "WindowRaw" >> beam.WindowInto(FixedWindows(opts.raw_window_seconds))
        | "WriteRaw" >> beam.io.WriteToText(
            file_path_prefix=opts.raw_output_path.rstrip("/") + "/events",
            file_name_suffix=".json",
            shard_name_template="-SS-of-NN",
        )
    )

    # ---- 7. Build Bronze rows + route by table ---------------------------
    routed = (
        deduped
        | "BuildBronzeRow" >> beam.ParDo(transforms.BuildBronzeRow()).with_outputs(
            schemas.TABLE_RIDE_EVENTS,
            schemas.TABLE_GPS_EVENTS,
            schemas.TABLE_PAYMENT_EVENTS,
        )
    )

    # ---- 8. Stream each routed group into its Bronze table ---------------
    for table_key in (
        schemas.TABLE_RIDE_EVENTS,
        schemas.TABLE_GPS_EVENTS,
        schemas.TABLE_PAYMENT_EVENTS,
    ):
        (
            routed[table_key]
            | f"WriteBQ_{table_key}" >> WriteToBigQuery(
                table=_bq_table_spec(opts.project, opts.bronze_dataset, table_key),
                schema=schemas.BQ_TABLE_SCHEMAS[table_key],
                create_disposition=BigQueryDisposition.CREATE_NEVER,
                write_disposition=BigQueryDisposition.WRITE_APPEND,
                method=WriteToBigQuery.Method.STREAMING_INSERTS,
                additional_bq_parameters={
                    "timePartitioning": {"type": "DAY", "field": "event_date"},
                },
            )
        )
