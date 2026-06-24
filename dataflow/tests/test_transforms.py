"""Unit tests for pipeline transforms using Beam's TestPipeline."""
import json

import apache_beam as beam
from apache_beam.testing.test_pipeline import TestPipeline
from apache_beam.testing.util import assert_that, equal_to, is_not_empty

from ride_pipeline import schemas, transforms


VALID_RIDE_REQUESTED = {
    "event_id": "11111111-1111-4111-8111-111111111111",
    "event_type": "RIDE_REQUESTED",
    "event_timestamp": "2026-06-24T09:00:00.000Z",
    "schema_version": "1.0",
    "producer": "rider-app",
    "ride_id": "RIDE-1",
    "rider_id": 1001,
    "city_id": 1,
    "pickup": {"latitude": 12.97, "longitude": 77.59},
    "dropoff": {"latitude": 12.93, "longitude": 77.62},
    "requested_vehicle_type": "SEDAN",
}


def test_parse_event_valid_json():
    with TestPipeline() as p:
        out = (
            p
            | beam.Create([json.dumps(VALID_RIDE_REQUESTED).encode("utf-8")])
            | beam.ParDo(transforms.ParseEvent()).with_outputs(
                transforms.TAG_INVALID, main="valid"
            )
        )
        assert_that(
            out.valid | beam.Map(lambda e: e["event_id"]),
            equal_to(["11111111-1111-4111-8111-111111111111"]),
        )


def test_parse_event_bad_json_goes_to_dlq():
    with TestPipeline() as p:
        out = (
            p
            | beam.Create([b"{not json"])
            | beam.ParDo(transforms.ParseEvent()).with_outputs(
                transforms.TAG_INVALID, main="valid"
            )
        )
        assert_that(out[transforms.TAG_INVALID], is_not_empty())


def test_validate_event_rejects_unknown_type():
    bad = dict(VALID_RIDE_REQUESTED, event_type="NOT_A_TYPE")
    with TestPipeline() as p:
        out = (
            p
            | beam.Create([bad])
            | beam.ParDo(transforms.ValidateEvent()).with_outputs(
                transforms.TAG_INVALID, main="valid"
            )
        )
        assert_that(
            out[transforms.TAG_INVALID] | beam.Map(lambda r: r["reason"].split(":")[0]),
            equal_to(["unknown_event_type"]),
        )


def test_validate_event_rejects_missing_required_field():
    bad = dict(VALID_RIDE_REQUESTED)
    bad.pop("rider_id")
    with TestPipeline() as p:
        out = (
            p
            | beam.Create([bad])
            | beam.ParDo(transforms.ValidateEvent()).with_outputs(
                transforms.TAG_INVALID, main="valid"
            )
        )
        assert_that(out[transforms.TAG_INVALID], is_not_empty())


def test_build_bronze_row_routes_to_correct_table():
    with TestPipeline() as p:
        out = (
            p
            | beam.Create([VALID_RIDE_REQUESTED])
            | beam.ParDo(transforms.BuildBronzeRow()).with_outputs(
                schemas.TABLE_RIDE_EVENTS,
                schemas.TABLE_GPS_EVENTS,
                schemas.TABLE_PAYMENT_EVENTS,
            )
        )
        assert_that(
            out[schemas.TABLE_RIDE_EVENTS] | beam.Map(lambda r: r["event_type"]),
            equal_to(["RIDE_REQUESTED"]),
            label="ride_table",
        )


def test_build_bronze_row_payment_routing():
    payment = {
        "event_id": "77777777-7777-4777-8777-777777777777",
        "event_type": "PAYMENT_COMPLETED",
        "event_timestamp": "2026-06-24T09:23:10.000Z",
        "schema_version": "1.0",
        "producer": "payment-service",
        "ride_id": "RIDE-1",
        "payment_id": "PAY-1",
        "rider_id": 1001,
        "city_id": 1,
        "amount": 242.0,
        "payment_method": "UPI",
        "payment_status": "SUCCESS",
    }
    with TestPipeline() as p:
        out = (
            p
            | beam.Create([payment])
            | beam.ParDo(transforms.BuildBronzeRow()).with_outputs(
                schemas.TABLE_RIDE_EVENTS,
                schemas.TABLE_GPS_EVENTS,
                schemas.TABLE_PAYMENT_EVENTS,
            )
        )
        assert_that(
            out[schemas.TABLE_PAYMENT_EVENTS] | beam.Map(lambda r: r["payment_status"]),
            equal_to(["SUCCESS"]),
        )
