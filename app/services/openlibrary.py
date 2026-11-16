"""Book metadata from the Open Library API (owner: Person 3).

API docs: https://openlibrary.org/dev/docs/api/books   (free, no API key)
Suggested endpoint:
    GET https://openlibrary.org/api/books?bibkeys=ISBN:<isbn>&format=json&jscmd=data
    -> {"ISBN:<isbn>": {"title": ..., "authors": [{"name": ...}], "publish_date": ..., "cover": {"medium": url}}}
    An unknown ISBN returns {} (HTTP 200).

TODO(Person 3): implement `fetch_book` following app/services/holidays.py.
"""
from __future__ import annotations

from typing import Optional


def fetch_book(isbn: str) -> Optional[dict]:
    """Return {"isbn", "title", "authors", "publish_year", "cover_url"} or None if not found.

    Raise ExternalServiceError("openlibrary") on network errors / non-2xx.
    """
    raise NotImplementedError("TODO(Person 3)")
