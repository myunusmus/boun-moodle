"""Small helpers shared by the API endpoints: JSON body parsing, validation, pagination."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Iterable

from flask import current_app, request

from .errors import APIError


def json_body() -> Dict[str, Any]:
    """Return the request JSON object or raise 400."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise APIError(400, "Request body must be a JSON object")
    return data


def require_fields(data: Dict[str, Any], fields: Iterable[str]) -> None:
    """Raise 400 listing every required field that is missing or empty."""
    missing = [f for f in fields if data.get(f) in (None, "")]
    if missing:
        raise APIError(400, "Missing required fields", {"missing": missing})


def parse_datetime(value: str, field: str) -> datetime:
    """Parse an ISO-8601 string such as '2026-12-01T23:59:00+03:00' or raise 400."""
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        raise APIError(400, f"'{field}' must be an ISO-8601 datetime")


def paginate(query, serializer=lambda o: o.to_dict()) -> Dict[str, Any]:
    """Paginate a SQLAlchemy select() using ?page= & ?per_page= query parameters."""
    from .extensions import db

    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", current_app.config["DEFAULT_PAGE_SIZE"], type=int)
    if page < 1 or per_page < 1:
        raise APIError(400, "page and per_page must be positive integers")
    per_page = min(per_page, current_app.config["MAX_PAGE_SIZE"])

    result = db.paginate(query, page=page, per_page=per_page, error_out=False)
    return {
        "items": [serializer(o) for o in result.items],
        "page": result.page,
        "per_page": result.per_page,
        "total": result.total,
    }
