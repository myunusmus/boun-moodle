"""Shared column helpers."""
from datetime import datetime, timezone


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt):
    """Serialize a datetime (or None) as an ISO-8601 string with a UTC offset.

    Every datetime is stored in UTC. SQLite returns them without tzinfo, so a
    naive value is marked as UTC to give clients the same format as PostgreSQL.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()
