"""Auth endpoints under /api/v1/auth (owner: Person 2).

    POST /auth/register   -> 201 + user JSON          (TODO)
    POST /auth/login      -> 200 + {"access_token"}   (TODO)
    GET  /auth/me         -> 200 + current user JSON  (works)
"""
from flask import Blueprint, jsonify

from ..errors import not_implemented
from .decorators import current_user, login_required

bp = Blueprint("auth", __name__, url_prefix="/auth")


@bp.post("/register")
def register():
    """Create an account.

    TODO(Person 2): body {email, password, full_name, student_no?}; validate the
    Boğaziçi e-mail domain (std.bogazici.edu.tr -> student); hash the password
    with user.set_password(); 400 on bad input, 409 if the e-mail exists.
    """
    not_implemented("Person 2")


@bp.post("/login")
def login():
    """Exchange e-mail + password for a JWT.

    TODO(Person 2): verify with user.check_password(); 401 on failure; return
    {"access_token": create_access_token(identity=str(user.id), additional_claims={"role": user.role})}.
    """
    not_implemented("Person 2")


@bp.get("/me")
@login_required
def me():
    """Return the authenticated user's profile."""
    return jsonify(current_user().to_dict()), 200
