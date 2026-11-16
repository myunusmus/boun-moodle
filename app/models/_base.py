"""Shared column helpers."""
from datetime import datetime, timezone


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt):
    """Serialize a datetime (or None) as an ISO-8601 string."""
    return dt.isoformat() if dt else None
