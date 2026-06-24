"""Unit tests for alert detectors using the in-memory state store."""
import sys
import pathlib

# Make the package importable as ride_alerts.*
PKG_DIR = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG_DIR.parent))

from ride_alerts.config import Config  # noqa: E402
from ride_alerts import detectors as d  # noqa: E402
from ride_alerts.state import InMemoryStateStore  # noqa: E402


def make_config(**overrides):
    base = dict(
        project_id="",
        alert_topic="ride-alerts-topic",
        stationary_speed_kmph=3.0,
        stationary_threshold_seconds=300,
        ride_duration_threshold_seconds=7200,
        payment_grace_seconds=600,
        surge_window_seconds=300,
        surge_request_threshold=3,
    )
    base.update(overrides)
    return Config(**base)


def test_stationary_driver_fires_after_threshold():
    cfg = make_config(stationary_threshold_seconds=300)
    store = InMemoryStateStore()
    # First ping at t0, stationary.
    e0 = {"event_type": "GPS_UPDATE", "driver_id": 5001, "speed_kmph": 0,
          "event_timestamp": "2026-06-24T09:00:00Z", "ride_id": "R1"}
    assert d.detect_stationary_driver(e0, cfg, store) is None
    # 6 minutes later, still stationary -> alert.
    e1 = {"event_type": "GPS_UPDATE", "driver_id": 5001, "speed_kmph": 1,
          "event_timestamp": "2026-06-24T09:06:00Z", "ride_id": "R1"}
    alert = d.detect_stationary_driver(e1, cfg, store)
    assert alert is not None
    assert alert.alert_type == "DRIVER_STATIONARY"
    # Subsequent ping should not re-alert.
    e2 = {"event_type": "GPS_UPDATE", "driver_id": 5001, "speed_kmph": 0,
          "event_timestamp": "2026-06-24T09:07:00Z", "ride_id": "R1"}
    assert d.detect_stationary_driver(e2, cfg, store) is None


def test_stationary_resets_when_moving():
    cfg = make_config()
    store = InMemoryStateStore()
    moving = {"event_type": "GPS_UPDATE", "driver_id": 1, "speed_kmph": 40,
              "event_timestamp": "2026-06-24T09:00:00Z"}
    assert d.detect_stationary_driver(moving, cfg, store) is None


def test_long_ride_alert():
    cfg = make_config(ride_duration_threshold_seconds=600)
    store = InMemoryStateStore()
    event = {"event_type": "RIDE_COMPLETED", "ride_id": "R1", "driver_id": 5001,
             "duration_seconds": 1200, "distance_km": 10}
    alert = d.detect_long_ride(event, cfg, store)
    assert alert is not None and alert.alert_type == "RIDE_DURATION_EXCEEDED"


def test_long_ride_no_alert_under_threshold():
    cfg = make_config(ride_duration_threshold_seconds=2000)
    store = InMemoryStateStore()
    event = {"event_type": "RIDE_COMPLETED", "ride_id": "R1", "duration_seconds": 500}
    assert d.detect_long_ride(event, cfg, store) is None


def test_payment_tracking_set_and_clear():
    cfg = make_config()
    store = InMemoryStateStore()
    completed = {"event_type": "RIDE_COMPLETED", "ride_id": "R1",
                 "event_timestamp": "2026-06-24T09:00:00Z", "fare_amount": 200}
    d.track_payment_state(completed, cfg, store)
    assert store.get("pending_payments", "R1") is not None
    paid = {"event_type": "PAYMENT_COMPLETED", "ride_id": "R1", "payment_status": "SUCCESS"}
    d.track_payment_state(paid, cfg, store)
    assert store.get("pending_payments", "R1") is None


def test_surge_detected_after_threshold():
    cfg = make_config(surge_request_threshold=3, surge_window_seconds=300)
    store = InMemoryStateStore()
    base = {"event_type": "RIDE_REQUESTED", "city_id": 1}
    assert d.detect_surge(base, cfg, store) is None
    assert d.detect_surge(base, cfg, store) is None
    alert = d.detect_surge(base, cfg, store)
    assert alert is not None and alert.alert_type == "SURGE_DEMAND"
