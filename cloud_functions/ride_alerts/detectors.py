"""Alert detection rules.

Each detector consumes a single ride event (plus the state store) and returns
an Alert if the rule fires, else None. Keeping detectors pure + small makes
them trivially unit-testable.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from .config import Config
from .state import StateStore

# Severity levels used by downstream routing / paging.
SEV_INFO = "INFO"
SEV_WARNING = "WARNING"
SEV_CRITICAL = "CRITICAL"


@dataclass
class Alert:
    alert_type: str
    severity: str
    ride_id: Optional[str]
    entity_id: Optional[str]
    message: str
    context: Dict[str, Any] = field(default_factory=dict)
    detected_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "alert_type": self.alert_type,
            "severity": self.severity,
            "ride_id": self.ride_id,
            "entity_id": self.entity_id,
            "message": self.message,
            "context": self.context,
            "detected_at": self.detected_at,
        }


def _parse_ts(value: Any) -> Optional[datetime]:
    if not value:
        return None
    text = str(value)
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# ---------------------------------------------------------------------------
# 1. Driver stationary > threshold
# ---------------------------------------------------------------------------
def detect_stationary_driver(event: Dict[str, Any], cfg: Config, store: StateStore) -> Optional[Alert]:
    if event.get("event_type") != "GPS_UPDATE":
        return None

    driver_id = str(event.get("driver_id"))
    speed = float(event.get("speed_kmph") or 0.0)
    ts = _parse_ts(event.get("event_timestamp"))
    if ts is None:
        return None
    ts_epoch = ts.timestamp()

    state = store.get("driver_motion", driver_id) or {}
    if speed > cfg.stationary_speed_kmph:
        # Moving — reset the stationary anchor.
        store.set("driver_motion", driver_id, {"since": ts_epoch, "ride_id": event.get("ride_id")})
        return None

    stationary_since = state.get("since", ts_epoch)
    stationary_for = ts_epoch - stationary_since
    if "since" not in state:
        store.set("driver_motion", driver_id, {"since": ts_epoch, "ride_id": event.get("ride_id")})

    if stationary_for >= cfg.stationary_threshold_seconds:
        # Avoid alert storms: only fire once per stationary episode.
        if state.get("alerted"):
            return None
        state["alerted"] = True
        state["since"] = stationary_since
        store.set("driver_motion", driver_id, state)
        return Alert(
            alert_type="DRIVER_STATIONARY",
            severity=SEV_WARNING,
            ride_id=event.get("ride_id"),
            entity_id=driver_id,
            message=f"Driver {driver_id} stationary for {int(stationary_for)}s "
                    f"(>{cfg.stationary_threshold_seconds}s).",
            context={"stationary_seconds": int(stationary_for),
                     "latitude": event.get("latitude"), "longitude": event.get("longitude")},
        )
    return None


# ---------------------------------------------------------------------------
# 2. Ride duration exceeds threshold
# ---------------------------------------------------------------------------
def detect_long_ride(event: Dict[str, Any], cfg: Config, store: StateStore) -> Optional[Alert]:
    if event.get("event_type") != "RIDE_COMPLETED":
        return None
    duration = float(event.get("duration_seconds") or 0)
    if duration > cfg.ride_duration_threshold_seconds:
        return Alert(
            alert_type="RIDE_DURATION_EXCEEDED",
            severity=SEV_WARNING,
            ride_id=event.get("ride_id"),
            entity_id=str(event.get("driver_id")),
            message=f"Ride {event.get('ride_id')} ran {int(duration)}s "
                    f"(>{cfg.ride_duration_threshold_seconds}s).",
            context={"duration_seconds": int(duration), "distance_km": event.get("distance_km")},
        )
    return None


# ---------------------------------------------------------------------------
# 3. Payment missing after ride completion
#    - On RIDE_COMPLETED: record pending payment.
#    - On PAYMENT_COMPLETED: clear it.
#    - A scheduled sweep (see main.check_missing_payments) emits the alert.
# ---------------------------------------------------------------------------
def track_payment_state(event: Dict[str, Any], cfg: Config, store: StateStore) -> Optional[Alert]:
    etype = event.get("event_type")
    ride_id = event.get("ride_id")
    if not ride_id:
        return None

    if etype == "RIDE_COMPLETED":
        ts = _parse_ts(event.get("event_timestamp"))
        store.set("pending_payments", str(ride_id), {
            "completed_at": ts.timestamp() if ts else None,
            "driver_id": event.get("driver_id"),
            "rider_id": event.get("rider_id"),
            "fare_amount": event.get("fare_amount"),
        })
    elif etype == "PAYMENT_COMPLETED":
        if str(event.get("payment_status")) == "SUCCESS":
            store.delete("pending_payments", str(ride_id))
    return None


# ---------------------------------------------------------------------------
# 4. Surge demand detected (rolling request count per city)
# ---------------------------------------------------------------------------
def detect_surge(event: Dict[str, Any], cfg: Config, store: StateStore) -> Optional[Alert]:
    if event.get("event_type") != "RIDE_REQUESTED":
        return None
    city_id = str(event.get("city_id"))
    count = store.incr_window("city_requests", city_id, cfg.surge_window_seconds)
    if count >= cfg.surge_request_threshold:
        # Throttle: only one surge alert per window.
        marker = store.get("surge_alerted", city_id) or {}
        last = marker.get("count", 0)
        store.set("surge_alerted", city_id, {"count": count})
        if last >= cfg.surge_request_threshold:
            return None
        return Alert(
            alert_type="SURGE_DEMAND",
            severity=SEV_CRITICAL,
            ride_id=None,
            entity_id=city_id,
            message=f"Surge detected in city {city_id}: {count} requests in "
                    f"{cfg.surge_window_seconds}s.",
            context={"request_count": count, "window_seconds": cfg.surge_window_seconds},
        )
    return None


# Ordered list of detectors invoked per event.
DETECTORS = [
    detect_stationary_driver,
    detect_long_ride,
    track_payment_state,
    detect_surge,
]
