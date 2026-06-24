# Data Generator — Ride Event Simulator

Generates realistic full-lifecycle ride events for end-to-end testing of the
streaming pipeline.

```bash
# Dry-run (no GCP) — validate event shapes locally
python data_generator/generate_events.py --dry-run --rides 3 --seed 42

# Publish to Pub/Sub
pip install -r data_generator/requirements.txt
python data_generator/generate_events.py --project $PROJECT_ID --rides 200 --rate 25
```

Each ride emits: `RIDE_REQUESTED → DRIVER_ASSIGNED → DRIVER_ARRIVED → RIDE_STARTED
→ GPS_UPDATE (×N) → RIDE_COMPLETED → PAYMENT_COMPLETED`, with ~5% of payments
failing and a random surge multiplier — useful for exercising the alerting and DQ paths.

Generated events validate against the JSON schemas in `schemas/events/`.
