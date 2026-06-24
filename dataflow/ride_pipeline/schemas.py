"""Schema definitions and routing for the ride events pipeline.

Contains:
  * EVENT_TYPES                — canonical set of supported event types
  * JSON_SCHEMAS               — JSON Schema (draft 2020-12) per event type
  * EVENT_TO_TABLE             — routes each event type to a Bronze table key
  * BQ_TABLE_SCHEMAS           — BigQuery schema for each Bronze table
"""
from __future__ import annotations

from typing import Dict

# ---------------------------------------------------------------------------
# Event types
# ---------------------------------------------------------------------------
EVENT_TYPES = {
    "RIDE_REQUESTED",
    "DRIVER_ASSIGNED",
    "DRIVER_ARRIVED",
    "RIDE_STARTED",
    "GPS_UPDATE",
    "RIDE_COMPLETED",
    "PAYMENT_COMPLETED",
}

# Bronze table keys.
TABLE_RIDE_EVENTS = "bronze_ride_events"
TABLE_GPS_EVENTS = "bronze_gps_events"
TABLE_PAYMENT_EVENTS = "bronze_payment_events"

# Route each event type to a physical Bronze table.
EVENT_TO_TABLE: Dict[str, str] = {
    "RIDE_REQUESTED": TABLE_RIDE_EVENTS,
    "DRIVER_ASSIGNED": TABLE_RIDE_EVENTS,
    "DRIVER_ARRIVED": TABLE_RIDE_EVENTS,
    "RIDE_STARTED": TABLE_RIDE_EVENTS,
    "RIDE_COMPLETED": TABLE_RIDE_EVENTS,
    "GPS_UPDATE": TABLE_GPS_EVENTS,
    "PAYMENT_COMPLETED": TABLE_PAYMENT_EVENTS,
}

# ---------------------------------------------------------------------------
# JSON Schemas (embedded so workers don't depend on external files).
# Common envelope fields are repeated per type for self-contained validation.
# ---------------------------------------------------------------------------
_ENVELOPE_REQUIRED = ["event_id", "event_type", "event_timestamp", "schema_version", "producer"]

_LATLON = {
    "type": "object",
    "required": ["latitude", "longitude"],
    "properties": {
        "latitude": {"type": "number", "minimum": -90, "maximum": 90},
        "longitude": {"type": "number", "minimum": -180, "maximum": 180},
    },
}

JSON_SCHEMAS: Dict[str, dict] = {
    "RIDE_REQUESTED": {
        "type": "object",
        "required": _ENVELOPE_REQUIRED + ["ride_id", "rider_id", "city_id", "pickup", "dropoff", "requested_vehicle_type"],
        "properties": {
            "event_type": {"const": "RIDE_REQUESTED"},
            "ride_id": {"type": "string"},
            "rider_id": {"type": "integer"},
            "city_id": {"type": "integer"},
            "pickup": _LATLON,
            "dropoff": _LATLON,
            "requested_vehicle_type": {"type": "string"},
            "estimated_fare": {"type": "number", "minimum": 0},
            "estimated_distance_km": {"type": "number", "minimum": 0},
            "payment_method": {"type": "string"},
        },
    },
    "DRIVER_ASSIGNED": {
        "type": "object",
        "required": _ENVELOPE_REQUIRED + ["ride_id", "driver_id", "vehicle_id", "city_id"],
        "properties": {
            "event_type": {"const": "DRIVER_ASSIGNED"},
            "ride_id": {"type": "string"},
            "driver_id": {"type": "integer"},
            "vehicle_id": {"type": "integer"},
            "city_id": {"type": "integer"},
            "eta_seconds": {"type": "integer", "minimum": 0},
        },
    },
    "DRIVER_ARRIVED": {
        "type": "object",
        "required": _ENVELOPE_REQUIRED + ["ride_id", "driver_id", "city_id"],
        "properties": {
            "event_type": {"const": "DRIVER_ARRIVED"},
            "ride_id": {"type": "string"},
            "driver_id": {"type": "integer"},
            "city_id": {"type": "integer"},
            "wait_time_seconds": {"type": "integer", "minimum": 0},
        },
    },
    "RIDE_STARTED": {
        "type": "object",
        "required": _ENVELOPE_REQUIRED + ["ride_id", "driver_id", "rider_id", "city_id", "start_location"],
        "properties": {
            "event_type": {"const": "RIDE_STARTED"},
            "ride_id": {"type": "string"},
            "driver_id": {"type": "integer"},
            "rider_id": {"type": "integer"},
            "city_id": {"type": "integer"},
            "start_location": _LATLON,
            "odometer_start_km": {"type": "number", "minimum": 0},
        },
    },
    "GPS_UPDATE": {
        "type": "object",
        "required": _ENVELOPE_REQUIRED + ["ride_id", "driver_id", "city_id", "latitude", "longitude"],
        "properties": {
            "event_type": {"const": "GPS_UPDATE"},
            "ride_id": {"type": "string"},
            "driver_id": {"type": "integer"},
            "city_id": {"type": "integer"},
            "latitude": {"type": "number", "minimum": -90, "maximum": 90},
            "longitude": {"type": "number", "minimum": -180, "maximum": 180},
            "speed_kmph": {"type": "number", "minimum": 0, "maximum": 250},
            "heading_degrees": {"type": "number", "minimum": 0, "maximum": 360},
            "accuracy_meters": {"type": "number", "minimum": 0},
        },
    },
    "RIDE_COMPLETED": {
        "type": "object",
        "required": _ENVELOPE_REQUIRED + ["ride_id", "driver_id", "rider_id", "city_id", "distance_km", "duration_seconds", "fare_amount", "end_location"],
        "properties": {
            "event_type": {"const": "RIDE_COMPLETED"},
            "ride_id": {"type": "string"},
            "driver_id": {"type": "integer"},
            "rider_id": {"type": "integer"},
            "city_id": {"type": "integer"},
            "distance_km": {"type": "number", "minimum": 0},
            "duration_seconds": {"type": "integer", "minimum": 0},
            "fare_amount": {"type": "number", "minimum": 0},
            "surge_multiplier": {"type": "number", "minimum": 1, "maximum": 5},
            "end_location": _LATLON,
        },
    },
    "PAYMENT_COMPLETED": {
        "type": "object",
        "required": _ENVELOPE_REQUIRED + ["ride_id", "payment_id", "rider_id", "city_id", "amount", "payment_method", "payment_status"],
        "properties": {
            "event_type": {"const": "PAYMENT_COMPLETED"},
            "ride_id": {"type": "string"},
            "payment_id": {"type": "string"},
            "rider_id": {"type": "integer"},
            "driver_id": {"type": "integer"},
            "city_id": {"type": "integer"},
            "amount": {"type": "number", "minimum": 0},
            "payment_method": {"type": "string"},
            "payment_status": {"type": "string"},
        },
    },
}

# ---------------------------------------------------------------------------
# BigQuery Bronze table schemas (Beam dict format).
# The raw event JSON is preserved in `payload` (JSON string) for replay;
# common envelope + routing columns are promoted to typed columns.
# ---------------------------------------------------------------------------
def _field(name, ftype, mode="NULLABLE"):
    return {"name": name, "type": ftype, "mode": mode}


_COMMON_FIELDS = [
    _field("event_id", "STRING", "REQUIRED"),
    _field("event_type", "STRING", "REQUIRED"),
    _field("event_timestamp", "TIMESTAMP", "REQUIRED"),
    _field("event_date", "DATE", "REQUIRED"),
    _field("schema_version", "STRING"),
    _field("producer", "STRING"),
    _field("city_id", "INTEGER"),
    _field("ride_id", "STRING"),
    _field("payload", "JSON"),
    # Audit columns
    _field("_ingested_at", "TIMESTAMP", "REQUIRED"),
    _field("_record_hash", "STRING"),
    _field("_source", "STRING"),
]

BQ_TABLE_SCHEMAS: Dict[str, dict] = {
    TABLE_RIDE_EVENTS: {
        "fields": _COMMON_FIELDS + [
            _field("driver_id", "INTEGER"),
            _field("rider_id", "INTEGER"),
            _field("vehicle_id", "INTEGER"),
        ]
    },
    TABLE_GPS_EVENTS: {
        "fields": _COMMON_FIELDS + [
            _field("driver_id", "INTEGER"),
            _field("latitude", "FLOAT"),
            _field("longitude", "FLOAT"),
            _field("speed_kmph", "FLOAT"),
            _field("heading_degrees", "FLOAT"),
            _field("accuracy_meters", "FLOAT"),
        ]
    },
    TABLE_PAYMENT_EVENTS: {
        "fields": _COMMON_FIELDS + [
            _field("payment_id", "STRING"),
            _field("rider_id", "INTEGER"),
            _field("driver_id", "INTEGER"),
            _field("amount", "FLOAT"),
            _field("tip_amount", "FLOAT"),
            _field("tax_amount", "FLOAT"),
            _field("currency", "STRING"),
            _field("payment_method", "STRING"),
            _field("payment_status", "STRING"),
        ]
    },
}
