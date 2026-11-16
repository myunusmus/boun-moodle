"""Route decorators for authentication and role-based access control.

Roles: "student", "instructor", "admin" (see app/models/user.py).

Current state (skeleton):
    Only the DEV mode is implemented. When AUTH_DEV_MODE=true, a request is
    authenticated by the header ``X-Dev-User-Id: <user id>``. This lets Person 1
    and Person 3 build and test endpoints before real auth exists.

TODO(Person 2):
    * In `_resolve_user`, verify a JWT (flask_jwt_extended.verify_jwt_in_request
      + get_jwt_identity) and load the User. Keep the dev header only when
      AUTH_DEV_MODE is true.
    * Keep the public function names/behaviour below unchanged.
"""
from __future__ import annotations

from functools import wraps
from typing import Callable, Optional

from flask import current_app, g, request

from ..errors import APIError
from ..extensions import db
from ..models import User


def _resolve_user() -> Optional[User]:
    """Return the authenticated user for this request, or None."""
    if current_app.config.get("AUTH_DEV_MODE"):
        raw = request.headers.get("X-Dev-User-Id")
        if raw and raw.isdigit():
            return db.session.get(User, int(raw))

    # TODO(Person 2): JWT authentication goes here.
    return None


def current_user() -> Optional[User]:
    """The user authenticated by @login_required / @role_required (None otherwise)."""
    return g.get("current_user")


def login_required(fn: Callable) -> Callable:
    """Reject the request with 401 unless a user is authenticated."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = _resolve_user()
        if user is None:
            raise APIError(401, "Authentication required")
        g.current_user = user
        return fn(*args, **kwargs)

    return wrapper


def role_required(*roles: str) -> Callable:
    """Require authentication AND one of the given roles (403 otherwise).

    Usage:  @role_required("instructor", "admin")
    """

    def decorator(fn: Callable) -> Callable:
        @wraps(fn)
        @login_required
        def wrapper(*args, **kwargs):
            if current_user().role not in roles:
                raise APIError(403, "Insufficient permissions", {"required_roles": list(roles)})
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def ensure_course_manager(course) -> None:
    """Raise 403 unless the current user is the course's instructor or an admin."""
    user = current_user()
    if user is None:
        raise APIError(401, "Authentication required")
    if user.role == "admin":
        return
    if user.role == "instructor" and course.instructor_id == user.id:
        return
    raise APIError(403, "Only the course instructor or an admin can do this")
