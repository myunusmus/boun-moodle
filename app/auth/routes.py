"""Auth endpoints under /api/v1/auth (owner: Person 2).

    POST /auth/register   201 + user JSON   | 400 invalid input | 409 e-mail / student no. taken
    POST /auth/login      200 + token JSON  | 400 missing fields | 401 wrong e-mail or password
    GET  /auth/me         200 + user JSON   | 401 not logged in

Registration rules:
    * Only Boğaziçi e-mail addresses are accepted. The role is derived from the
      domain and can NOT be chosen by the client:
        <name>@std.bogazici.edu.tr  -> "student"   (student_no optional, 10 digits)
        <name>@bogazici.edu.tr      -> "instructor"
      Admin accounts are never created through the API (use `flask seed` / SQL).
    * Passwords: 8..128 characters; only a salted hash is stored (User.set_password).
    * E-mails are stored lower-cased, so lookups are case-insensitive.

Login returns ``{"access_token", "token_type": "Bearer", "expires_in": <seconds>}``.
Send it as ``Authorization: Bearer <access_token>``. Wrong e-mail and wrong
password give the same 401 message, and an unknown e-mail still costs one hash
check, so the endpoint does not reveal which accounts exist.
"""
from __future__ import annotations

import re
from datetime import timedelta

from flask import Blueprint, current_app, jsonify
from flask_jwt_extended import create_access_token
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from ..api._validation import text_field
from ..errors import APIError
from ..extensions import db
from ..models import User
from ..models.user import STAFF_EMAIL_DOMAIN, STUDENT_EMAIL_DOMAIN
from ..utils import json_body, require_fields
from .decorators import current_user, login_required

bp = Blueprint("auth", __name__, url_prefix="/auth")

EMAIL_RE = re.compile(r"^[a-z0-9._%+-]+@([a-z0-9.-]+)$")
STUDENT_NO_RE = re.compile(r"^\d{10}$")
DOMAIN_ROLES = {STUDENT_EMAIL_DOMAIN: "student", STAFF_EMAIL_DOMAIN: "instructor"}
PASSWORD_MIN, PASSWORD_MAX = 8, 128

# Compared against when the e-mail is unknown, so a miss takes as long as a hit.
_DUMMY_HASH = generate_password_hash("timing-equaliser", method="pbkdf2:sha256")


def _normalize_email(raw) -> str:
    """Return the lower-cased e-mail, or raise 400 if it is not a valid address."""
    if not isinstance(raw, str):
        raise APIError(400, "'email' must be a string")
    email = raw.strip().lower()
    if len(email) > 255 or not EMAIL_RE.match(email):
        raise APIError(400, "'email' is not a valid e-mail address")
    return email


def _role_for_email(email: str) -> str:
    """Map a Boğaziçi e-mail domain to a role, or raise 400 for any other domain."""
    domain = email.rsplit("@", 1)[1]
    role = DOMAIN_ROLES.get(domain)
    if role is None:
        raise APIError(400, "Only Boğaziçi University e-mail addresses can register",
                       {"allowed_domains": sorted(DOMAIN_ROLES)})
    return role


def _validate_password(raw) -> str:
    """Return the password if it is a string of 8..128 characters, else raise 400."""
    if not isinstance(raw, str) or not PASSWORD_MIN <= len(raw) <= PASSWORD_MAX:
        raise APIError(400, f"'password' must be {PASSWORD_MIN} to {PASSWORD_MAX} characters long")
    return raw


def _token_lifetime_seconds() -> int:
    """Access-token lifetime from JWT_ACCESS_TOKEN_EXPIRES, in seconds."""
    expires = current_app.config["JWT_ACCESS_TOKEN_EXPIRES"]
    return int(expires.total_seconds()) if isinstance(expires, timedelta) else int(expires)


@bp.post("/register")
def register():
    """Create a student or instructor account; the role follows from the e-mail domain."""
    data = json_body()
    require_fields(data, ("email", "password", "full_name"))

    email = _normalize_email(data["email"])
    role = _role_for_email(email)
    password = _validate_password(data["password"])
    full_name = text_field(data, "full_name", max_len=120)

    student_no = None
    if role == "student" and data.get("student_no") not in (None, ""):
        student_no = str(data["student_no"]).strip()
        if not STUDENT_NO_RE.match(student_no):
            raise APIError(400, "'student_no' must be 10 digits")

    if db.session.scalar(select(User.id).where(User.email == email)) is not None:
        raise APIError(409, "An account with this e-mail already exists")

    user = User(email=email, full_name=full_name, role=role, student_no=student_no)
    user.set_password(password)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:   # concurrent duplicate e-mail, or student_no already taken
        db.session.rollback()
        raise APIError(409, "An account with this e-mail or student number already exists")

    return jsonify(user.to_dict()), 201


@bp.post("/login")
def login():
    """Exchange e-mail + password for a JWT access token."""
    data = json_body()
    require_fields(data, ("email", "password"))
    email, password = data["email"], data["password"]
    if not isinstance(email, str) or not isinstance(password, str):
        raise APIError(400, "'email' and 'password' must be strings")

    user = db.session.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None:
        check_password_hash(_DUMMY_HASH, password)
        raise APIError(401, "Invalid e-mail or password")
    if not user.check_password(password):
        raise APIError(401, "Invalid e-mail or password")

    token = create_access_token(identity=str(user.id), additional_claims={"role": user.role})
    return jsonify(access_token=token, token_type="Bearer",
                   expires_in=_token_lifetime_seconds()), 200


@bp.get("/me")
@login_required
def me():
    """Return the authenticated user's profile."""
    return jsonify(current_user().to_dict()), 200
