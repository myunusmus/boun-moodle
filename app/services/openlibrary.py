"""Book metadata from the Open Library API (owner: Person 3).

API docs: https://openlibrary.org/dev/docs/api/books   (free, no API key)
Endpoint:
    GET https://openlibrary.org/api/books?bibkeys=ISBN:<isbn>&format=json&jscmd=data
    -> {"ISBN:<isbn>": {"title": ..., "authors": [{"name": ...}],
                        "publish_date": ..., "cover": {"medium": url}}}
    An unknown ISBN returns {} (HTTP 200).

Used by:
  * POST /api/v1/courses/<cid>/reading-list   (app/api/reading_list.py)

As with app/services/holidays.py: always a timeout, failures become
ExternalServiceError (-> 502), and successful lookups are cached for the life
of the process because book metadata does not change.
"""
from __future__ import annotations

import re
from typing import Dict, Optional

import requests
from flask import current_app

from ..errors import ExternalServiceError

BASE_URL = "https://openlibrary.org/api/books"

# Only successful lookups are cached, so a temporary outage is retried.
_cache: Dict[str, dict] = {}

_YEAR_RE = re.compile(r"\b(1[5-9]\d{2}|20\d{2}|21\d{2})\b")


def _text(value, max_len: int) -> Optional[str]:
    """Return a stripped string cut to `max_len`, or None if empty / not a string."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value[:max_len] if value else None


def _publish_year(raw) -> Optional[int]:
    """Extract the year from Open Library's free-form `publish_date` ('March 2009' -> 2009)."""
    if not isinstance(raw, str):
        return None
    match = _YEAR_RE.search(raw)
    return int(match.group(1)) if match else None


def _cover_url(book: dict) -> Optional[str]:
    """Return the best available cover URL, or None."""
    cover = book.get("cover")
    if not isinstance(cover, dict):
        return None
    for key in ("medium", "small", "large", "thumbnail"):
        url = cover.get(key)
        if isinstance(url, str) and url:
            return url[:500]
    return None


def fetch_book(isbn: str) -> Optional[dict]:
    """Return {"isbn", "title", "authors", "publish_year", "cover_url"} or None if not found.

    Raise ExternalServiceError("openlibrary") on network errors / non-2xx.
    """
    if isbn in _cache:
        return _cache[isbn]

    try:
        resp = requests.get(
            BASE_URL,
            params={"bibkeys": f"ISBN:{isbn}", "format": "json", "jscmd": "data"},
            timeout=current_app.config["EXTERNAL_TIMEOUT"],
        )
        resp.raise_for_status()
        raw = resp.json()
    except (requests.RequestException, ValueError) as exc:
        current_app.logger.warning("Open Library request failed: %s", exc)
        raise ExternalServiceError("openlibrary")

    book = raw.get(f"ISBN:{isbn}") if isinstance(raw, dict) else None
    if not isinstance(book, dict):
        return None   # unknown ISBN: Open Library answers {} with HTTP 200

    authors = ", ".join(
        a["name"] for a in book.get("authors") or []
        if isinstance(a, dict) and isinstance(a.get("name"), str)
    )
    result = {
        "isbn": isbn,
        "title": _text(book.get("title"), 300),
        "authors": _text(authors, 300),
        "publish_year": _publish_year(book.get("publish_date")),
        "cover_url": _cover_url(book),
    }
    _cache[isbn] = result
    return result
