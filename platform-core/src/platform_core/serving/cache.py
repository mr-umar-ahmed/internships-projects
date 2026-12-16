"""Cache abstraction supporting Redis and an in-memory TTL fallback."""

from __future__ import annotations

import threading
import time
from typing import Protocol

import redis


class CacheBackend(Protocol):
    """Minimal key-value cache interface."""

    def get(self, key: str) -> str | None: ...

    def set(self, key: str, value: str, *, ttl_seconds: int = 300) -> None: ...

    def delete(self, key: str) -> None: ...


class InMemoryTTLCache:
    """Thread-safe TTL cache for offline/laptop execution without Redis."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[str, float]] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> str | None:
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            value, expires_at = entry
            if time.monotonic() > expires_at:
                del self._store[key]
                return None
            return value

    def set(self, key: str, value: str, *, ttl_seconds: int = 300) -> None:
        with self._lock:
            self._store[key] = (value, time.monotonic() + ttl_seconds)

    def delete(self, key: str) -> None:
        with self._lock:
            self._store.pop(key, None)


class RedisCacheBackend:
    """Redis cache adapter using `redis-py` with safe decode_responses."""

    def __init__(self, redis_url: str) -> None:
        self._client: redis.Redis = redis.Redis.from_url(
            redis_url, decode_responses=True, socket_timeout=1.5
        )

    def get(self, key: str) -> str | None:
        val = self._client.get(key)
        return str(val) if val is not None else None

    def set(self, key: str, value: str, *, ttl_seconds: int = 300) -> None:
        self._client.setex(name=key, time=ttl_seconds, value=value)

    def delete(self, key: str) -> None:
        self._client.delete(key)
