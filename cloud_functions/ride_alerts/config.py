"""Configuration for the ride alerts Cloud Function (env-driven)."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    project_id: str
    alert_topic: str
    # Driver considered stationary if speed <= this (km/h).
    stationary_speed_kmph: float
    # Alert if a driver is stationary for longer than this (seconds).
    stationary_threshold_seconds: int
    # Alert if a ride runs longer than this (seconds).
    ride_duration_threshold_seconds: int
    # Grace period after completion before a missing payment is alerted (seconds).
    payment_grace_seconds: int
    # Surge: requests within the window that trigger an alert, per city.
    surge_window_seconds: int
    surge_request_threshold: int

    @staticmethod
    def from_env() -> "Config":
        return Config(
            project_id=os.environ.get("PROJECT_ID", ""),
            alert_topic=os.environ.get("ALERT_TOPIC", "ride-alerts-topic"),
            stationary_speed_kmph=float(os.environ.get("STATIONARY_SPEED_KMPH", "3")),
            stationary_threshold_seconds=int(os.environ.get("STATIONARY_THRESHOLD_SECONDS", "300")),
            ride_duration_threshold_seconds=int(os.environ.get("RIDE_DURATION_THRESHOLD_SECONDS", "7200")),
            payment_grace_seconds=int(os.environ.get("PAYMENT_GRACE_SECONDS", "600")),
            surge_window_seconds=int(os.environ.get("SURGE_WINDOW_SECONDS", "300")),
            surge_request_threshold=int(os.environ.get("SURGE_REQUEST_THRESHOLD", "50")),
        )
