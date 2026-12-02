"""Route decorators for authentication and role-based access control.

Roles: "student", "instructor", "admin" (see app/models/user.py).

How a request is authenticated (see `_resolve_user`):

1. JWT (production): header ``Authorization: Bearer <access_token>``, issued
   by ``POST /api/v1/auth/login``. The token's ``sub`` claim is the user id.
   The user is re-loaded from the database on every request, so the role in
   the database (not the ``role`` claim inside the token) is authoritative and
   a deleted account is locked out immediately.
2. Dev header (local development and tests only): when AUTH_DEV_MODE=true,
   ``X-Dev-User-Id: <user id>`` is accepted as well. MUST be false in production.

No credentials -> 401 "Authentication required". A malformed, expired or
wrongly signed token -> 401 "Invalid or expired token". Flask-JWT-Extended's
own error handlers (which answer 422 with a different JSON shape) are never
reached, so all auth errors use the uniform API error format.

After authentication the user id is also handed to PostgreSQL
(`db_context.set_db_user`) so the row-level security policies in
db/policies.sql know who is acting.
"""
from __future__ import annotations

from functools import wraps
from typing import Callable, Optional

from flask import current_app, g, request
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
from flask_jwt_extended.exceptions import JWTExtendedException, NoAuthorizationError
from jwt.exceptions import PyJWTError

from ..errors import APIError
from ..extensions import db
from ..models import User
from .db_context import set_db_user


def _user_from_dev_header() -> Optional[User]:
    """Return the user named by ``X-Dev-User-Id`` when AUTH_DEV_MODE is on, else None."""
    if not current_app.config.get("AUTH_DEV_MODE"):
        return None
    raw = request.headers.get("X-Dev-User-Id")
    if raw and raw.isdigit():
        return db.session.get(User, int(raw))
    return None


def _user_from_jwt() -> Optional[User]:
    """Return the user identified by a valid Bearer token, None if no token was sent.

    Raises APIError(401) if a token is present but invalid or expired.
    """
    try:
        verify_jwt_in_request()
    except NoAuthorizationError:
        return None
    except (JWTExtendedException, PyJWTError):
        raise APIError(401, "Invalid or expired token")

    identity = get_jwt_identity()
    if not isinstance(identity, str) or not identity.isdigit():
        raise APIError(401, "Invalid or expired token")
    return db.session.get(User, int(identity))


def _resolve_user() -> Optional[User]:
    """Return the authenticated user for this request, or None."""
    return _user_from_dev_header() or _user_from_jwt()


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
        set_db_user(user.id)   # for the PostgreSQL row-level security policies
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
