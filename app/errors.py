"""Uniform JSON error responses.

Every error returned by the API has the shape:

    {"error": {"status": 404, "message": "Course not found", "details": {...}}}

Raise `APIError(status, message, details)` anywhere in a request to produce one.
"""
from __future__ import annotations

from typing import Any, Optional

from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException


class APIError(Exception):
    """An error that should be returned to the client as JSON."""

    def __init__(self, status: int, message: str, details: Optional[Any] = None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.details = details


class ExternalServiceError(APIError):
    """An external REST service failed or timed out (-> 502 Bad Gateway)."""

    def __init__(self, service: str, message: str = "External service unavailable"):
        super().__init__(502, message, {"service": service})


def not_implemented(owner: str):
    """Placeholder for endpoints that are planned but not written yet (501)."""
    raise APIError(501, "Not implemented yet", {"owner": owner})


def _payload(status: int, message: str, details: Optional[Any] = None):
    body = {"status": status, "message": message}
    if details is not None:
        body["details"] = details
    return jsonify(error=body), status


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(APIError)
    def handle_api_error(err: APIError):
        return _payload(err.status, err.message, err.details)

    @app.errorhandler(HTTPException)
    def handle_http_exception(err: HTTPException):
        # 404 for unknown routes, 405 wrong method, abort(...), db.get_or_404, ...
        return _payload(err.code or 500, err.description or err.name)

    @app.errorhandler(Exception)
    def handle_unexpected(err: Exception):
        app.logger.exception("Unhandled error")
        return _payload(500, "Internal server error")
