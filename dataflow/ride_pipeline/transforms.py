"""Beam transforms (DoFns / PTransforms) for the ride events pipeline.

Pipeline stages implemented here:
  1. ParseEvent            — bytes -> dict (+ Pub/Sub metadata), tag bad JSON
  2. ValidateEvent         — JSON Schema validation, tag invalid
  3. DeduplicateEvents     — stateful dedup on event_id with TTL
  4. BuildBronzeRow        — promote envelope fields + build typed BQ row
  5. FormatRawForGcs       — newline-delimited JSON for the RAW zone
"""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, Iterable, Tuple

import apache_beam as beam
from apache_beam import pvalue
from apache_beam.transforms.userstate import (
    ReadModifyWriteStateSpec,
    TimerSpec,
    on_timer,
)
from apache_beam.coders import BooleanCoder
from apache_beam.transforms.timeutil import TimeDomain

try:
    from jsonschema import Draft202012Validator
except ImportError:  # pragma: no cover - validated at runtime on workers
    Draft202012Validator = None

from . import schemas, utils

_LOGGER = logging.getLogger("ride_pipeline.transforms")

# Tags for tagged outputs / dead-letter routing.
TAG_VALID = "valid"
TAG_INVALID = "invalid"

# How long (seconds) to remember an event_id for dedup purposes.
DEDUP_TTL_SECONDS = 60 * 60  # 1 hour


def _dead_letter(raw: Any, reason: str, stage: str) -> Dict[str, Any]:
    """Build a structured dead-letter record."""
    return {
        "stage": stage,
        "reason": reason,
        "raw": raw if isinstance(raw, str) else json.dumps(raw, default=str),
        "_failed_at": utils.to_bq_timestamp(utils.now_utc()),
    }


class ParseEvent(beam.DoFn):
    """Decode Pub/Sub bytes into a dict; emit failures to the DLQ tag."""

    def process(self, element: bytes, *args, **kwargs) -> Iterable[Any]:
        obj = utils.safe_json_loads(element)
        if obj is None:
            yield pvalue.TaggedOutput(
                TAG_INVALID, _dead_letter(element.decode("utf-8", "replace"), "invalid_json", "parse")
            )
            return
        yield obj


class ValidateEvent(beam.DoFn):
    """Validate an event dict against its JSON schema.

    Valid events are emitted on the main output; invalid ones (unknown type,
    schema violations, unparseable timestamp) are sent to the DLQ tag.
    """

    def setup(self):
        if Draft202012Validator is None:
            raise RuntimeError("jsonschema is required on Dataflow workers")
        self._validators = {
            etype: Draft202012Validator(schema)
            for etype, schema in schemas.JSON_SCHEMAS.items()
        }

    def process(self, event: Dict[str, Any], *args, **kwargs) -> Iterable[Any]:
        etype = event.get("event_type")
        if etype not in schemas.EVENT_TYPES:
            yield pvalue.TaggedOutput(
                TAG_INVALID, _dead_letter(event, f"unknown_event_type:{etype}", "validate")
            )
            return

        validator = self._validators[etype]
        errors = sorted(validator.iter_errors(event), key=lambda e: e.path)
        if errors:
            messages = "; ".join(f"{list(e.path)}:{e.message}" for e in errors[:5])
            yield pvalue.TaggedOutput(
                TAG_INVALID, _dead_letter(event, f"schema_violation:{messages}", "validate")
            )
            return

        parsed_ts = utils.parse_timestamp(event.get("event_timestamp"))
        if parsed_ts is None:
            yield pvalue.TaggedOutput(
                TAG_INVALID, _dead_letter(event, "unparseable_timestamp", "validate")
            )
            return

        # Normalize timestamp to UTC ISO for downstream stages.
        event["event_timestamp"] = parsed_ts.isoformat()
        yield event


class KeyByEventId(beam.DoFn):
    """Key events by event_id for stateful dedup."""

    def process(self, event: Dict[str, Any], *args, **kwargs) -> Iterable[Tuple[str, Dict]]:
        key = event.get("event_id") or utils.record_hash(event)
        yield (key, event)


class DeduplicateEvents(beam.DoFn):
    """Stateful per-key dedup: emit the first event seen for an event_id,
    drop subsequent duplicates. State expires after DEDUP_TTL_SECONDS so the
    pipeline does not accumulate unbounded state.
    """

    SEEN = ReadModifyWriteStateSpec("seen", BooleanCoder())
    EXPIRY = TimerSpec("expiry", TimeDomain.REAL_TIME)

    def process(
        self,
        element: Tuple[str, Dict[str, Any]],
        seen=beam.DoFn.StateParam(SEEN),
        expiry=beam.DoFn.TimerParam(EXPIRY),
        *args,
        **kwargs,
    ) -> Iterable[Dict[str, Any]]:
        _key, event = element
        if seen.read():
            # Duplicate within TTL window — drop.
            beam.metrics.Metrics.counter("dedup", "duplicates_dropped").inc()
            return
        seen.write(True)
        expiry.set(utils.now_utc().timestamp() + DEDUP_TTL_SECONDS)
        yield event

    @on_timer(EXPIRY)
    def expire(self, seen=beam.DoFn.StateParam(SEEN)):
        seen.clear()


class BuildBronzeRow(beam.DoFn):
    """Promote envelope/type-specific fields into a typed Bronze row and
    route it to the correct table via a tagged output keyed by table name.
    """

    def process(self, event: Dict[str, Any], *args, **kwargs) -> Iterable[Any]:
        etype = event["event_type"]
        table = schemas.EVENT_TO_TABLE[etype]
        ts = utils.parse_timestamp(event.get("event_timestamp"))

        row: Dict[str, Any] = {
            "event_id": event.get("event_id"),
            "event_type": etype,
            "event_timestamp": utils.to_bq_timestamp(ts),
            "event_date": utils.event_date(ts),
            "schema_version": event.get("schema_version"),
            "producer": event.get("producer"),
            "city_id": event.get("city_id"),
            "ride_id": event.get("ride_id"),
            "payload": json.dumps(event, default=str),
            "_ingested_at": utils.to_bq_timestamp(utils.now_utc()),
            "_record_hash": utils.record_hash(event),
            "_source": "dataflow-streaming",
        }

        if table == schemas.TABLE_RIDE_EVENTS:
            row.update({
                "driver_id": event.get("driver_id"),
                "rider_id": event.get("rider_id"),
                "vehicle_id": event.get("vehicle_id"),
            })
        elif table == schemas.TABLE_GPS_EVENTS:
            row.update({
                "driver_id": event.get("driver_id"),
                "latitude": event.get("latitude"),
                "longitude": event.get("longitude"),
                "speed_kmph": event.get("speed_kmph"),
                "heading_degrees": event.get("heading_degrees"),
                "accuracy_meters": event.get("accuracy_meters"),
            })
        elif table == schemas.TABLE_PAYMENT_EVENTS:
            row.update({
                "payment_id": event.get("payment_id"),
                "rider_id": event.get("rider_id"),
                "driver_id": event.get("driver_id"),
                "amount": event.get("amount"),
                "tip_amount": event.get("tip_amount"),
                "tax_amount": event.get("tax_amount"),
                "currency": event.get("currency", "INR"),
                "payment_method": event.get("payment_method"),
                "payment_status": event.get("payment_status"),
            })

        yield pvalue.TaggedOutput(table, row)


class FormatRawForGcs(beam.DoFn):
    """Serialize the validated event as newline-delimited JSON for the RAW zone."""

    def process(self, event: Dict[str, Any], *args, **kwargs) -> Iterable[str]:
        yield json.dumps(event, default=str)


class FormatDeadLetter(beam.DoFn):
    """Serialize a dead-letter record as bytes for publishing to the DLQ topic."""

    def process(self, record: Dict[str, Any], *args, **kwargs) -> Iterable[bytes]:
        yield json.dumps(record, default=str).encode("utf-8")
