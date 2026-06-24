# Cloud Functions — Real-Time Ride Alerts

Gen2 Cloud Functions that consume ride events and emit operational alerts to
`ride-alerts-topic` (+ structured logs for Cloud Logging/Monitoring).

## Alert scenarios

| Detector                  | Trigger event       | Rule                                                        |
|---------------------------|---------------------|-------------------------------------------------------------|
| `DRIVER_STATIONARY`       | `GPS_UPDATE`        | Driver speed ≤ threshold for > 5 min (configurable)         |
| `RIDE_DURATION_EXCEEDED`  | `RIDE_COMPLETED`    | `duration_seconds` over threshold                           |
| `PAYMENT_MISSING`         | scheduled sweep     | Ride completed > grace period ago with no successful payment|
| `SURGE_DEMAND`            | `RIDE_REQUESTED`    | Requests per city exceed threshold within rolling window    |

State (for stationary tracking, pending payments, surge windows) is kept in
**Firestore** in production and an in-memory store for tests.

## Layout

```text
cloud_functions/ride_alerts/
├── main.py          # entry points: handle_event, check_missing_payments
├── detectors.py     # the 4 detection rules (pure, testable)
├── state.py         # Firestore + in-memory state stores
├── config.py        # env-driven thresholds
├── requirements.txt
├── deploy.sh
└── tests/test_detectors.py
```

## Configuration (env vars)

| Var                                | Default | Meaning                                |
|------------------------------------|---------|----------------------------------------|
| `STATIONARY_SPEED_KMPH`            | 3       | At/below this speed = stationary        |
| `STATIONARY_THRESHOLD_SECONDS`     | 300     | Stationary duration to alert            |
| `RIDE_DURATION_THRESHOLD_SECONDS`  | 7200    | Long-ride threshold                     |
| `PAYMENT_GRACE_SECONDS`            | 600     | Wait before flagging missing payment    |
| `SURGE_WINDOW_SECONDS`             | 300     | Rolling window for surge counting       |
| `SURGE_REQUEST_THRESHOLD`          | 50      | Requests/window/city to declare surge   |

## Test & deploy

```bash
cd cloud_functions/ride_alerts
pip install pytest
pytest tests/ -v          # detectors run against the in-memory store

PROJECT_ID=$PROJECT_ID REGION=$REGION bash deploy.sh
```
