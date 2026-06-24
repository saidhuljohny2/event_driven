"""Utility helpers shared across the Dataflow pipeline.

Keep this module dependency-light so it imports cleanly on Dataflow workers.
"""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timezone
from typing import Any, Optional

_LOGGER = logging.getLogger("ride_pipeline")


def configure_logging(level: int = logging.INFO) -> None:
    """Configure structured-ish logging for workers."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def parse_timestamp(value: Any) -> Optional[datetime]:
    """Parse an ISO-8601 timestamp into a timezone-aware UTC datetime.

    Accepts trailing 'Z', offsets, or naive timestamps (assumed UTC).
    Returns None if the value cannot be parsed.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        text = str(value).strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            # Fallback for epoch millis / seconds.
            try:
                num = float(text)
                # Heuristic: > 1e12 implies milliseconds.
                if num > 1e12:
                    num /= 1000.0
                dt = datetime.fromtimestamp(num, tz=timezone.utc)
            except (ValueError, OverflowError):
                return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def to_bq_timestamp(dt: Optional[datetime]) -> Optional[str]:
    """Format a datetime for BigQuery TIMESTAMP ingestion (ISO-8601 UTC)."""
    if dt is None:
        return None
    return dt.strftime("%Y-%m-%d %H:%M:%S.%f UTC")


def event_date(dt: Optional[datetime]) -> Optional[str]:
    """Return the partition date (YYYY-MM-DD) for a datetime."""
    if dt is None:
        return None
    return dt.strftime("%Y-%m-%d")


def record_hash(payload: dict) -> str:
    """Deterministic hash of a record, used as a fallback dedup / audit key."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def now_utc() -> datetime:
    return datetime.now(tz=timezone.utc)


def safe_json_loads(raw: bytes | str) -> Optional[dict]:
    """Parse JSON, returning None on failure (logged at debug)."""
    try:
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8")
        obj = json.loads(raw)
        return obj if isinstance(obj, dict) else None
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        _LOGGER.debug("Failed to parse JSON: %s", exc)
        return None
