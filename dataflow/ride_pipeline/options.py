"""Custom Beam PipelineOptions for the ride events pipeline."""
from __future__ import annotations

from apache_beam.options.pipeline_options import PipelineOptions


class RidePipelineOptions(PipelineOptions):
    """Pipeline-specific options (in addition to standard Beam/GCP options)."""

    @classmethod
    def _add_argparse_args(cls, parser):
        parser.add_argument(
            "--project",
            required=True,
            help="GCP project id (also used in BQ table specs).",
        )
        parser.add_argument(
            "--input_subscription",
            required=True,
            help="Pub/Sub subscription, e.g. projects/<p>/subscriptions/ride-events-sub",
        )
        parser.add_argument(
            "--dlq_topic",
            required=True,
            help="Dead-letter Pub/Sub topic, e.g. projects/<p>/topics/ride-events-dlq",
        )
        parser.add_argument(
            "--bronze_dataset",
            default="ride_bronze",
            help="BigQuery dataset for Bronze tables.",
        )
        parser.add_argument(
            "--raw_output_path",
            required=True,
            help="GCS path prefix for RAW JSON copies, e.g. gs://<bucket>/raw/ride_events",
        )
        parser.add_argument(
            "--raw_window_seconds",
            type=int,
            default=60,
            help="Fixed window (seconds) for batching RAW GCS file writes.",
        )
