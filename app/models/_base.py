"""Shared column helpers."""
from datetime import datetime, timezone


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt):
    """Serialize a datetime (or None) as an ISO-8601 string with a UTC offset.

    Every datetime is stored in UTC. SQLite returns them without tzinfo and
    PostgreSQL returns them in the server's session time zone, so values are
    normalised to UTC to give clients the same output on every database.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()
