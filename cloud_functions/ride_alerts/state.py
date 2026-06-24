"""State store abstraction for stateful alert detection.

Provides a Firestore-backed store for production and an in-memory store for
unit tests. Detectors use a small key/value + counter API so they remain
agnostic to the backend.
"""
from __future__ import annotations

import time
from typing import Dict, Optional, Protocol


class StateStore(Protocol):
    def get(self, collection: str, key: str) -> Optional[dict]: ...
    def set(self, collection: str, key: str, value: dict) -> None: ...
    def delete(self, collection: str, key: str) -> None: ...
    def incr_window(self, collection: str, key: str, window_seconds: int) -> int: ...


class InMemoryStateStore:
    """Non-persistent store for tests / local runs."""

    def __init__(self) -> None:
        self._data: Dict[str, dict] = {}
        self._windows: Dict[str, list] = {}

    def get(self, collection: str, key: str) -> Optional[dict]:
        return self._data.get(f"{collection}/{key}")

    def set(self, collection: str, key: str, value: dict) -> None:
        self._data[f"{collection}/{key}"] = value

    def delete(self, collection: str, key: str) -> None:
        self._data.pop(f"{collection}/{key}", None)

    def incr_window(self, collection: str, key: str, window_seconds: int) -> int:
        now = time.time()
        bucket = self._windows.setdefault(f"{collection}/{key}", [])
        bucket.append(now)
        cutoff = now - window_seconds
        bucket[:] = [t for t in bucket if t >= cutoff]
        return len(bucket)


class FirestoreStateStore:
    """Firestore-backed store (lazy client init for cold-start friendliness)."""

    def __init__(self, project_id: str) -> None:
        self._project_id = project_id
        self._client = None

    @property
    def client(self):
        if self._client is None:
            from google.cloud import firestore  # imported lazily

            self._client = firestore.Client(project=self._project_id)
        return self._client

    def get(self, collection: str, key: str) -> Optional[dict]:
        doc = self.client.collection(collection).document(key).get()
        return doc.to_dict() if doc.exists else None

    def set(self, collection: str, key: str, value: dict) -> None:
        self.client.collection(collection).document(key).set(value)

    def delete(self, collection: str, key: str) -> None:
        self.client.collection(collection).document(key).delete()

    def incr_window(self, collection: str, key: str, window_seconds: int) -> int:
        """Append a timestamp and return count within the rolling window."""
        from google.cloud import firestore

        now = time.time()
        ref = self.client.collection(collection).document(key)

        @firestore.transactional
        def _txn(txn):
            snap = ref.get(transaction=txn)
            events = snap.to_dict().get("events", []) if snap.exists else []
            events.append(now)
            cutoff = now - window_seconds
            events = [t for t in events if t >= cutoff]
            txn.set(ref, {"events": events})
            return len(events)

        return _txn(self.client.transaction())
