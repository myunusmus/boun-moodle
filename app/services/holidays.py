"""Turkish public holidays from the Nager.Date API - REFERENCE IMPLEMENTATION (Person 3).

API docs: https://date.nager.at/Api   (free, no API key)
Endpoint: GET https://date.nager.at/api/v3/PublicHolidays/{year}/{countryCode}

Used by:
  * GET /api/v1/calendar/holidays            (app/api/calendar.py)
  * assignment due-date warnings             (app/api/assignments.py, Person 1)
"""
from __future__ import annotations

from datetime import date
from typing import Dict, List, Optional

import requests
from flask import current_app

from ..errors import ExternalServiceError

BASE_URL = "https://date.nager.at/api/v3/PublicHolidays"

# Simple per-process cache: holidays of a year never change. Only successful
# responses are cached, so a temporary outage is retried on the next call.
_cache: Dict[tuple, List[dict]] = {}


def get_holidays(year: int, country_code: Optional[str] = None) -> List[dict]:
    """Return [{"date": "2026-10-29", "name": "Republic Day", "local_name": "Cumhuriyet Bayramı"}, ...]."""
    country_code = country_code or current_app.config["HOLIDAY_COUNTRY_CODE"]
    key = (year, country_code)
    if key in _cache:
        return _cache[key]

    try:
        resp = requests.get(
            f"{BASE_URL}/{year}/{country_code}",
            timeout=current_app.config["EXTERNAL_TIMEOUT"],
        )
        resp.raise_for_status()
        raw = resp.json()
    except (requests.RequestException, ValueError) as exc:
        current_app.logger.warning("Nager.Date request failed: %s", exc)
        raise ExternalServiceError("nager.date")

    holidays = [
        {"date": h["date"], "name": h.get("name"), "local_name": h.get("localName")}
        for h in raw
    ]
    _cache[key] = holidays
    return holidays


def holiday_on(day: date) -> Optional[dict]:
    """Return the holiday on `day`, or None. Raises ExternalServiceError if the API is down."""
    iso_day = day.isoformat()
    for h in get_holidays(day.year):
        if h["date"] == iso_day:
            return h
    return None
