"""Entry point for the ride events Dataflow streaming pipeline.

Local (DirectRunner) example:
    python -m ride_pipeline.main \
        --runner=DirectRunner \
        --project=$PROJECT_ID \
        --input_subscription=projects/$PROJECT_ID/subscriptions/ride-events-sub \
        --dlq_topic=projects/$PROJECT_ID/topics/ride-events-dlq \
        --raw_output_path=gs://$PROJECT_ID-raw/raw/ride_events \
        --bronze_dataset=ride_bronze \
        --streaming

Dataflow example: see dataflow/deploy_dataflow.sh
"""
from __future__ import annotations

import logging

from apache_beam import Pipeline
from apache_beam.options.pipeline_options import (
    PipelineOptions,
    SetupOptions,
    StandardOptions,
)

from .options import RidePipelineOptions
from .pipeline import build_pipeline
from . import utils


def run(argv=None) -> None:
    utils.configure_logging(logging.INFO)

    pipeline_options = PipelineOptions(argv)
    # Ensure streaming mode + worker dependency staging.
    pipeline_options.view_as(StandardOptions).streaming = True
    pipeline_options.view_as(SetupOptions).save_main_session = True

    ride_opts = pipeline_options.view_as(RidePipelineOptions)

    logging.getLogger("ride_pipeline").info(
        "Starting ride pipeline: sub=%s bronze=%s raw=%s",
        ride_opts.input_subscription,
        ride_opts.bronze_dataset,
        ride_opts.raw_output_path,
    )

    with Pipeline(options=pipeline_options) as p:
        build_pipeline(p, ride_opts)


if __name__ == "__main__":
    run()
