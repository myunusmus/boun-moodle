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
    raw = request.args.get("year")
    if raw is None:
        year = date.today().year
    else:
        try:
            year = int(raw)
        except ValueError:
            raise APIError(400, "'year' must be an integer") from None
    if not 2000 <= year <= 2100:
        raise APIError(400, "'year' must be between 2000 and 2100")
    return jsonify(year=year, country="TR", holidays=get_holidays(year)), 200
