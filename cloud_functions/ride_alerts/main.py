"""Cloud Function entry points for real-time ride alerts.

Entry points:
  * handle_event           — CloudEvent (Pub/Sub) trigger; runs all detectors.
  * check_missing_payments — Cloud Scheduler (HTTP/Pub/Sub) trigger; sweeps
                             pending payments older than the grace period.

Deploy: see cloud_functions/README.md
"""
from __future__ import annotations

import base64
import json
import logging
import time
from typing import Any, Dict, Optional

import functions_framework
from cloudevents.http import CloudEvent

try:
    from google.cloud import pubsub_v1
except ImportError:  # pragma: no cover - available in the GCP runtime
    pubsub_v1 = None

from .config import Config
from .detectors import DETECTORS, Alert, SEV_CRITICAL
from .state import FirestoreStateStore, InMemoryStateStore, StateStore

logging.basicConfig(level=logging.INFO)
_LOGGER = logging.getLogger("ride_alerts")

# Module-level singletons (reused across warm invocations).
_CONFIG: Optional[Config] = None
_STORE: Optional[StateStore] = None
_PUBLISHER = None


def _config() -> Config:
    global _CONFIG
    if _CONFIG is None:
        _CONFIG = Config.from_env()
    return _CONFIG


def _store() -> StateStore:
    global _STORE
    if _STORE is None:
        cfg = _config()
        _STORE = FirestoreStateStore(cfg.project_id) if cfg.project_id else InMemoryStateStore()
    return _STORE


def _publisher():
    global _PUBLISHER
    if _PUBLISHER is None and pubsub_v1 is not None:
        _PUBLISHER = pubsub_v1.PublisherClient()
    return _PUBLISHER


def publish_alert(alert: Alert) -> None:
    """Publish an alert to the alerts topic + emit a structured log."""
    cfg = _config()
    payload = json.dumps(alert.to_dict()).encode("utf-8")
    _LOGGER.warning("ALERT %s", alert.to_dict())

    pub = _publisher()
    if pub is not None and cfg.project_id:
        topic_path = pub.topic_path(cfg.project_id, cfg.alert_topic)
        pub.publish(
            topic_path,
            payload,
            alert_type=alert.alert_type,
            severity=alert.severity,
        )


def _decode_pubsub(cloud_event: CloudEvent) -> Optional[Dict[str, Any]]:
    """Extract the JSON event from a Pub/Sub CloudEvent envelope."""
    try:
        data = cloud_event.data["message"]["data"]
        decoded = base64.b64decode(data).decode("utf-8")
        return json.loads(decoded)
    except (KeyError, ValueError, TypeError) as exc:
        _LOGGER.error("Failed to decode Pub/Sub message: %s", exc)
        return None


def process_event(event: Dict[str, Any]) -> list[Alert]:
    """Run all detectors against a single event; return fired alerts."""
    cfg, store = _config(), _store()
    alerts: list[Alert] = []
    for detector in DETECTORS:
        try:
            alert = detector(event, cfg, store)
        except Exception:  # one detector failing must not drop the others
            _LOGGER.exception("Detector %s failed", getattr(detector, "__name__", detector))
            continue
        if alert is not None:
            alerts.append(alert)
    return alerts


@functions_framework.cloud_event
def handle_event(cloud_event: CloudEvent) -> None:
    """Pub/Sub-triggered entry point."""
    event = _decode_pubsub(cloud_event)
    if event is None:
        return
    for alert in process_event(event):
        publish_alert(alert)


@functions_framework.cloud_event
def check_missing_payments(cloud_event: CloudEvent) -> None:
    """Scheduled sweep: alert on rides completed > grace period ago with no payment.

    Trigger via Cloud Scheduler -> Pub/Sub. Requires a Firestore store.
    """
    cfg, store = _config(), _store()
    if not isinstance(store, FirestoreStateStore):
        _LOGGER.info("Missing-payment sweep requires Firestore; skipping.")
        return

    now = time.time()
    docs = store.client.collection("pending_payments").stream()
    for doc in docs:
        rec = doc.to_dict() or {}
        completed_at = rec.get("completed_at")
        if completed_at and (now - completed_at) > cfg.payment_grace_seconds:
            publish_alert(Alert(
                alert_type="PAYMENT_MISSING",
                severity=SEV_CRITICAL,
                ride_id=doc.id,
                entity_id=str(rec.get("rider_id")),
                message=f"Ride {doc.id} completed {int(now - completed_at)}s ago "
                        f"with no successful payment.",
                context={"fare_amount": rec.get("fare_amount"),
                         "driver_id": rec.get("driver_id")},
            ))
