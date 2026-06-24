# Dataflow — Ride Events Streaming Pipeline

Apache Beam (Python) streaming pipeline that ingests ride lifecycle events from
Pub/Sub, validates and deduplicates them, writes a RAW copy to GCS, and streams
typed rows into the BigQuery Bronze layer. Invalid messages are dead-lettered.

## Module layout

```text
dataflow/
├── ride_pipeline/
│   ├── __init__.py
│   ├── main.py          # entry point + pipeline options wiring
│   ├── pipeline.py      # pipeline graph assembly
│   ├── transforms.py    # DoFns: parse, validate, dedup, route, format
│   ├── schemas.py       # JSON + BigQuery schemas + routing
│   ├── options.py       # custom PipelineOptions
│   └── utils.py         # timestamp parsing, hashing, logging
├── tests/
│   ├── test_transforms.py
│   └── test_schema_validation.py
├── requirements.txt
├── requirements-dev.txt
├── setup.py
└── deploy_dataflow.sh
```

## Pipeline stages

1. **Read** events from `ride-events-sub`.
2. **Parse** JSON (bad JSON → DLQ).
3. **Validate** against per-type JSON Schema + parse timestamps (invalid → DLQ).
4. **Deduplicate** on `event_id` (stateful, 1h TTL).
5. **RAW** copy written to GCS (windowed, newline-delimited JSON).
6. **Route** by event type → Bronze table.
7. **Write** to BigQuery (`bronze_ride_events`, `bronze_gps_events`, `bronze_payment_events`).

## Run locally (DirectRunner)

```bash
cd dataflow
pip install -r requirements-dev.txt
pytest tests/ -v

python -m ride_pipeline.main \
  --runner=DirectRunner \
  --project=$PROJECT_ID \
  --input_subscription=projects/$PROJECT_ID/subscriptions/ride-events-sub \
  --dlq_topic=projects/$PROJECT_ID/topics/ride-events-dlq \
  --raw_output_path=gs://$PROJECT_ID-raw/raw/ride_events \
  --bronze_dataset=ride_bronze
```

## Deploy to Dataflow

```bash
PROJECT_ID=$PROJECT_ID REGION=$REGION bash deploy_dataflow.sh
```
