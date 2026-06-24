"""Synthetic ride event generator / simulator.

Publishes realistic ride lifecycle events to the Pub/Sub ride-events-topic.
Each simulated ride emits the full lifecycle:
    RIDE_REQUESTED -> DRIVER_ASSIGNED -> DRIVER_ARRIVED -> RIDE_STARTED
    -> GPS_UPDATE (x N) -> RIDE_COMPLETED -> PAYMENT_COMPLETED

Usage:
    # Dry-run (print to stdout, no GCP needed)
    python data_generator/generate_events.py --dry-run --rides 3

    # Publish to Pub/Sub
    python data_generator/generate_events.py --project $PROJECT_ID --rides 100 --rate 20
"""
from __future__ import annotations

import argparse
import json
import random
import time
import uuid
from datetime import datetime, timedelta, timezone

# City centers (id -> (lat, lon)) matching the seed data.
CITIES = {
    1: (12.971599, 77.594566),
    2: (19.075984, 72.877656),
    3: (28.704060, 77.102493),
    4: (17.385044, 78.486671),
    5: (13.082680, 80.270718),
}
DRIVERS = [5001, 5002, 5003, 5004, 5005, 5006, 5007, 5008]
VEHICLES = {5001: 9001, 5002: 9002, 5003: 9003, 5004: 9004,
            5005: 9005, 5006: 9006, 5007: 9007, 5008: 9008}
RIDERS = [1001, 1002, 1003, 1004, 1005, 1006, 1007, 1008]
VEHICLE_TYPES = ["HATCHBACK", "SEDAN", "SUV", "AUTO", "LUXURY"]
PAYMENT_METHODS = ["CASH", "CARD", "WALLET", "UPI"]
SCHEMA_VERSION = "1.0"


def _now(offset_s: float = 0) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=offset_s)).isoformat()


def _jitter(lat: float, lon: float, scale: float = 0.05) -> tuple[float, float]:
    return (round(lat + random.uniform(-scale, scale), 6),
            round(lon + random.uniform(-scale, scale), 6))


def _envelope(event_type: str, city_id: int, ride_id: str, t_offset: float) -> dict:
    return {
        "event_id": str(uuid.uuid4()),
        "event_type": event_type,
        "event_timestamp": _now(t_offset),
        "schema_version": SCHEMA_VERSION,
        "producer": "event-simulator",
        "city_id": city_id,
        "ride_id": ride_id,
    }


def generate_ride_events(ride_seq: int) -> list[dict]:
    """Generate the full event sequence for one ride."""
    city_id = random.choice(list(CITIES))
    clat, clon = CITIES[city_id]
    ride_id = f"RIDE-{datetime.now(timezone.utc):%Y%m%d}-{ride_seq:06d}"
    rider_id = random.choice(RIDERS)
    driver_id = random.choice(DRIVERS)
    vehicle_id = VEHICLES[driver_id]
    vtype = random.choice(VEHICLE_TYPES)
    pmethod = random.choice(PAYMENT_METHODS)

    plat, plon = _jitter(clat, clon)
    dlat, dlon = _jitter(clat, clon)
    distance_km = round(random.uniform(2, 25), 1)
    duration_s = int(distance_km * random.uniform(90, 180))
    surge = round(random.choice([1.0, 1.0, 1.0, 1.2, 1.5, 2.0]), 1)
    fare = round(50 + distance_km * 13 + (duration_s / 60) * 1.5, 2) * surge
    fare = round(fare, 2)
    est_fare = round(fare * random.uniform(0.85, 1.1), 2)

    events: list[dict] = []
    t = 0.0

    e = _envelope("RIDE_REQUESTED", city_id, ride_id, t)
    e.update({"rider_id": rider_id,
              "pickup": {"latitude": plat, "longitude": plon, "address": f"Pickup {ride_id}"},
              "dropoff": {"latitude": dlat, "longitude": dlon, "address": f"Dropoff {ride_id}"},
              "requested_vehicle_type": vtype, "estimated_fare": est_fare,
              "estimated_distance_km": distance_km, "payment_method": pmethod})
    events.append(e)

    t += random.uniform(5, 30)
    e = _envelope("DRIVER_ASSIGNED", city_id, ride_id, t)
    e.update({"driver_id": driver_id, "vehicle_id": vehicle_id,
              "eta_seconds": random.randint(60, 420),
              "driver_location": {"latitude": _jitter(clat, clon)[0],
                                  "longitude": _jitter(clat, clon)[1]}})
    events.append(e)

    t += random.uniform(120, 400)
    e = _envelope("DRIVER_ARRIVED", city_id, ride_id, t)
    e.update({"driver_id": driver_id, "wait_time_seconds": random.randint(30, 180),
              "location": {"latitude": plat, "longitude": plon}})
    events.append(e)

    t += random.uniform(30, 180)
    odo_start = round(random.uniform(10000, 90000), 1)
    e = _envelope("RIDE_STARTED", city_id, ride_id, t)
    e.update({"driver_id": driver_id, "rider_id": rider_id,
              "start_location": {"latitude": plat, "longitude": plon},
              "odometer_start_km": odo_start})
    events.append(e)

    # GPS pings interpolated pickup -> dropoff.
    n_pings = random.randint(3, 8)
    for i in range(1, n_pings + 1):
        frac = i / (n_pings + 1)
        t += duration_s / (n_pings + 1)
        e = _envelope("GPS_UPDATE", city_id, ride_id, t)
        e.update({"driver_id": driver_id,
                  "latitude": round(plat + (dlat - plat) * frac, 6),
                  "longitude": round(plon + (dlon - plon) * frac, 6),
                  "speed_kmph": round(random.uniform(0, 60), 1),
                  "heading_degrees": round(random.uniform(0, 360), 1),
                  "accuracy_meters": round(random.uniform(3, 12), 1)})
        events.append(e)

    t += random.uniform(5, 30)
    e = _envelope("RIDE_COMPLETED", city_id, ride_id, t)
    e.update({"driver_id": driver_id, "rider_id": rider_id,
              "distance_km": distance_km, "duration_seconds": duration_s,
              "fare_amount": fare, "surge_multiplier": surge,
              "end_location": {"latitude": dlat, "longitude": dlon},
              "odometer_end_km": round(odo_start + distance_km, 1)})
    events.append(e)

    t += random.uniform(5, 60)
    tip = round(random.choice([0, 0, 0, 10, 20, 30]), 2)
    tax = round(fare * 0.05, 2)
    e = _envelope("PAYMENT_COMPLETED", city_id, ride_id, t)
    e.update({"payment_id": f"PAY-{ride_id}", "rider_id": rider_id, "driver_id": driver_id,
              "amount": fare, "tip_amount": tip, "tax_amount": tax, "currency": "INR",
              "payment_method": pmethod,
              "payment_status": random.choices(["SUCCESS", "FAILED"], weights=[95, 5])[0]})
    events.append(e)
    return events


def main(argv=None):
    parser = argparse.ArgumentParser(description="Ride event simulator")
    parser.add_argument("--project", help="GCP project id (required unless --dry-run).")
    parser.add_argument("--topic", default="ride-events-topic")
    parser.add_argument("--rides", type=int, default=10, help="Number of rides to simulate.")
    parser.add_argument("--rate", type=float, default=10, help="Events per second.")
    parser.add_argument("--dry-run", action="store_true", help="Print events instead of publishing.")
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args(argv)

    if args.seed is not None:
        random.seed(args.seed)

    publisher = topic_path = None
    if not args.dry_run:
        if not args.project:
            parser.error("--project is required unless --dry-run")
        from google.cloud import pubsub_v1
        publisher = pubsub_v1.PublisherClient()
        topic_path = publisher.topic_path(args.project, args.topic)

    delay = 1.0 / args.rate if args.rate > 0 else 0
    total = 0
    for seq in range(1, args.rides + 1):
        for event in generate_ride_events(seq):
            data = json.dumps(event).encode("utf-8")
            if args.dry_run:
                print(data.decode("utf-8"))
            else:
                publisher.publish(topic_path, data,
                                  event_type=event["event_type"],
                                  city_id=str(event.get("city_id", "")))
            total += 1
            if delay:
                time.sleep(delay)
    print(f"# Generated {total} events across {args.rides} rides "
          f"({'dry-run' if args.dry_run else 'published to ' + args.topic}).")


if __name__ == "__main__":
    main()
