"""Validate that the sample payloads conform to their JSON schemas."""
import json
import pathlib

import pytest
from jsonschema import Draft202012Validator

from ride_pipeline import schemas

SAMPLES_DIR = pathlib.Path(__file__).resolve().parents[2] / "schemas" / "samples"

SAMPLE_FILES = {
    "RIDE_REQUESTED": "ride_requested.json",
    "DRIVER_ASSIGNED": "driver_assigned.json",
    "DRIVER_ARRIVED": "driver_arrived.json",
    "RIDE_STARTED": "ride_started.json",
    "GPS_UPDATE": "gps_update.json",
    "RIDE_COMPLETED": "ride_completed.json",
    "PAYMENT_COMPLETED": "payment_completed.json",
}


@pytest.mark.parametrize("event_type,filename", SAMPLE_FILES.items())
def test_sample_payloads_validate(event_type, filename):
    payload = json.loads((SAMPLES_DIR / filename).read_text())
    validator = Draft202012Validator(schemas.JSON_SCHEMAS[event_type])
    errors = list(validator.iter_errors(payload))
    assert not errors, f"{event_type} sample failed: {[e.message for e in errors]}"


def test_all_event_types_have_schema():
    assert set(schemas.JSON_SCHEMAS) == schemas.EVENT_TYPES


def test_every_event_routes_to_a_table():
    for etype in schemas.EVENT_TYPES:
        assert etype in schemas.EVENT_TO_TABLE
