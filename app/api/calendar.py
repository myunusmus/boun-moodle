"""Academic calendar helpers backed by the Nager.Date API (owner: Person 3).

    GET /api/v1/calendar/holidays?year=2026   200 | 400 | 502
"""
from __future__ import annotations

from datetime import date

from flask import Blueprint, jsonify, request

from ..errors import APIError
from ..services.holidays import get_holidays

bp = Blueprint("calendar", __name__, url_prefix="/calendar")


@bp.get("/holidays")
def list_holidays():
    """Turkish public holidays of a year (defaults to the current year)."""
    year = request.args.get("year", date.today().year, type=int)
    if not 2000 <= year <= 2100:
        raise APIError(400, "'year' must be between 2000 and 2100")
    return jsonify(year=year, country="TR", holidays=get_holidays(year)), 200
