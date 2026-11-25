"""Tests for registration, login and JWT authentication (app/auth/)."""
from datetime import timedelta

import pytest
from flask_jwt_extended import create_access_token

from app.extensions import db
from app.models import User

REGISTER = "/api/v1/auth/register"
LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/me"


def bearer(token: str) -> dict:
    """Authorization header for a JWT access token."""
    return {"Authorization": f"Bearer {token}"}


def login_token(client, email: str, password: str = "demo1234") -> str:
    """Log in and return the access token (asserts success)."""
    r = client.post(LOGIN, json={"email": email, "password": password})
    assert r.status_code == 200, r.get_json()
    return r.get_json()["access_token"]


# --- register -----------------------------------------------------------------

def test_register_student(client, seed):
    r = client.post(REGISTER, json={"email": "  Mehmet.Oz@STD.bogazici.edu.tr ", "password": "s3cretpass",
                                    "full_name": "Mehmet Öz", "student_no": "2023400007"})
    assert r.status_code == 201
    body = r.get_json()
    assert body["email"] == "mehmet.oz@std.bogazici.edu.tr"
    assert body["role"] == "student"
    assert body["student_no"] == "2023400007"
    assert "password" not in body and "password_hash" not in body

    user = db.session.get(User, body["id"])
    assert user.password_hash and "s3cretpass" not in user.password_hash
    assert user.check_password("s3cretpass")


def test_register_staff_becomes_instructor_and_role_cannot_be_chosen(client, seed):
    r = client.post(REGISTER, json={"email": "can.ak@bogazici.edu.tr", "password": "s3cretpass",
                                    "full_name": "Dr. Can Ak", "role": "admin", "student_no": "2023400008"})
    assert r.status_code == 201
    assert r.get_json()["role"] == "instructor"
    assert r.get_json()["student_no"] is None


@pytest.mark.parametrize("payload, missing", [
    ({}, ["email", "password", "full_name"]),
    ({"email": "a@std.bogazici.edu.tr", "password": "s3cretpass"}, ["full_name"]),
])
def test_register_missing_fields(client, payload, missing):
    r = client.post(REGISTER, json=payload)
    assert r.status_code == 400
    assert r.get_json()["error"]["details"]["missing"] == missing


@pytest.mark.parametrize("payload", [
    {"email": "someone@gmail.com", "password": "s3cretpass", "full_name": "X"},          # foreign domain
    {"email": "x@evil.bogazici.edu.tr", "password": "s3cretpass", "full_name": "X"},     # sub-domain
    {"email": "not-an-email", "password": "s3cretpass", "full_name": "X"},
    {"email": 123, "password": "s3cretpass", "full_name": "X"},
    {"email": "a@std.bogazici.edu.tr", "password": "short", "full_name": "X"},
    {"email": "a@std.bogazici.edu.tr", "password": "x" * 129, "full_name": "X"},
    {"email": "a@std.bogazici.edu.tr", "password": 12345678, "full_name": "X"},
    {"email": "a@std.bogazici.edu.tr", "password": "s3cretpass", "full_name": "X" * 121},
    {"email": "a@std.bogazici.edu.tr", "password": "s3cretpass", "full_name": "X", "student_no": "12ab"},
])
def test_register_invalid_input(client, payload):
    assert client.post(REGISTER, json=payload).status_code == 400


def test_register_non_json_body(client):
    assert client.post(REGISTER, data="email=x", content_type="text/plain").status_code == 400


def test_register_duplicate_email_is_case_insensitive(client, seed):
    r = client.post(REGISTER, json={"email": "ALI.KAYA@std.bogazici.edu.tr", "password": "s3cretpass",
                                    "full_name": "Ali Kaya 2"})
    assert r.status_code == 409


def test_register_duplicate_student_no(client, seed):
    r = client.post(REGISTER, json={"email": "new@std.bogazici.edu.tr", "password": "s3cretpass",
                                    "full_name": "New", "student_no": "2022400001"})
    assert r.status_code == 409


# --- login --------------------------------------------------------------------

def test_login_returns_token_that_authenticates(client, seed):
    r = client.post(LOGIN, json={"email": "Ali.Kaya@std.bogazici.edu.tr", "password": "demo1234"})
    assert r.status_code == 200
    body = r.get_json()
    assert body["token_type"] == "Bearer"
    assert body["expires_in"] == 3600

    me = client.get(ME, headers=bearer(body["access_token"]))
    assert me.status_code == 200
    assert me.get_json()["id"] == seed["students"][0]


def test_register_then_login(client, seed):
    client.post(REGISTER, json={"email": "elif@std.bogazici.edu.tr", "password": "s3cretpass", "full_name": "Elif"})
    token = login_token(client, "elif@std.bogazici.edu.tr", "s3cretpass")
    assert client.get(ME, headers=bearer(token)).get_json()["email"] == "elif@std.bogazici.edu.tr"


@pytest.mark.parametrize("email, password", [
    ("ali.kaya@std.bogazici.edu.tr", "wrong-password"),
    ("nobody@std.bogazici.edu.tr", "demo1234"),
])
def test_login_wrong_credentials_same_401(client, seed, email, password):
    r = client.post(LOGIN, json={"email": email, "password": password})
    assert r.status_code == 401
    assert r.get_json()["error"]["message"] == "Invalid e-mail or password"


def test_login_missing_or_bad_fields(client, seed):
    assert client.post(LOGIN, json={"email": "ali.kaya@std.bogazici.edu.tr"}).status_code == 400
    assert client.post(LOGIN, json={"email": ["x"], "password": "demo1234"}).status_code == 400


# --- JWT on protected routes ----------------------------------------------------

def test_no_credentials_is_401(client):
    r = client.get(ME)
    assert r.status_code == 401
    assert r.get_json()["error"]["message"] == "Authentication required"


@pytest.mark.parametrize("headers", [
    {"Authorization": "Bearer not.a.jwt"},
    {"Authorization": "Bearer"},
    {"Authorization": "Basic dXNlcjpwYXNz"},
])
def test_malformed_token_is_401_in_api_error_format(client, seed, headers):
    r = client.get(ME, headers=headers)
    assert r.status_code == 401
    assert r.get_json()["error"]["status"] == 401


def test_expired_token_is_401(app, client, seed):
    token = create_access_token(identity=str(seed["students"][0]), expires_delta=timedelta(seconds=-1))
    r = client.get(ME, headers=bearer(token))
    assert r.status_code == 401
    assert r.get_json()["error"]["message"] == "Invalid or expired token"


def test_token_signed_with_other_key_is_401(app, client, seed):
    real_key = app.config["JWT_SECRET_KEY"]
    app.config["JWT_SECRET_KEY"] = "attacker-key-attacker-key-attacker-key"
    forged = create_access_token(identity=str(seed["admin"]), additional_claims={"role": "admin"})
    app.config["JWT_SECRET_KEY"] = real_key
    assert client.get(ME, headers=bearer(forged)).status_code == 401


def test_token_of_deleted_user_is_401(client, seed):
    r = client.post(REGISTER, json={"email": "gone@std.bogazici.edu.tr", "password": "s3cretpass", "full_name": "Gone"})
    token = login_token(client, "gone@std.bogazici.edu.tr", "s3cretpass")
    db.session.delete(db.session.get(User, r.get_json()["id"]))
    db.session.commit()
    assert client.get(ME, headers=bearer(token)).status_code == 401


def test_role_comes_from_database_not_token_claim(client, seed):
    """A student token with a forged 'role: instructor' claim still gets 403."""
    token = create_access_token(identity=str(seed["students"][0]), additional_claims={"role": "instructor"})
    r = client.post("/api/v1/courses", headers=bearer(token),
                    json={"code": "CMPE 150", "title": "Intro", "term": "2026-Fall"})
    assert r.status_code == 403


def test_jwt_works_for_role_protected_route(client, seed):
    token = login_token(client, "ayse.yilmaz@bogazici.edu.tr")
    r = client.post("/api/v1/courses", headers=bearer(token),
                    json={"code": "CMPE 150", "title": "Intro", "term": "2026-Fall"})
    assert r.status_code == 201


def test_dev_header_rejected_when_dev_mode_off(app, client, seed):
    app.config["AUTH_DEV_MODE"] = False
    assert client.get(ME, headers={"X-Dev-User-Id": str(seed["admin"])}).status_code == 401


# --- production secret check ------------------------------------------------------

def _prod_config(**overrides):
    """A production-like config class (dev mode and testing off) with the given overrides."""
    from app.config import Config
    attrs = {"AUTH_DEV_MODE": False, "TESTING": False, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"}
    attrs.update(overrides)
    return type("ProdConfig", (Config,), attrs)


@pytest.mark.parametrize("overrides", [
    {},                                                                  # config.py defaults
    {"SECRET_KEY": "x" * 40, "JWT_SECRET_KEY": "change-me-too"},         # .env.example value
    {"SECRET_KEY": "x" * 40, "JWT_SECRET_KEY": "too-short"},
    {"SECRET_KEY": "change-me", "JWT_SECRET_KEY": "k" * 40},
])
def test_production_refuses_weak_secrets(overrides):
    from app import create_app
    with pytest.raises(RuntimeError, match="insecure secrets"):
        create_app(_prod_config(**overrides))


def test_production_starts_with_strong_secrets():
    from app import create_app
    app = create_app(_prod_config(SECRET_KEY="s" * 40, JWT_SECRET_KEY="k" * 40))
    assert app.config["AUTH_DEV_MODE"] is False
