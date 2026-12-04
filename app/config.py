"""Configuration classes. All secrets come from environment variables."""
from __future__ import annotations

import os
from datetime import timedelta


def _bool(name: str, default: str = "false") -> bool:
    return os.environ.get(name, default).strip().lower() in ("1", "true", "yes")


class Config:
    """Default (development / production) configuration."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-jwt-secret-change-me-at-least-32-bytes")
    # Tokens only come from the Authorization header (no cookies -> no CSRF surface).
    JWT_TOKEN_LOCATION = ["headers"]
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=int(os.environ.get("JWT_ACCESS_TOKEN_MINUTES", "60")))

    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///boun_moodle.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Development shortcut: authenticate with header "X-Dev-User-Id: <id>".
    # MUST be false in production. See app/auth/decorators.py.
    AUTH_DEV_MODE = _bool("AUTH_DEV_MODE")

    # HTTPS (app/auth/https.py). Cloud Run = 1 proxy (Google front end) that
    # terminates TLS and sets X-Forwarded-Proto/-For. 0 disables ProxyFix / HSTS.
    PROXY_FIX_HOPS = int(os.environ.get("PROXY_FIX_HOPS", "1"))
    HSTS_MAX_AGE = int(os.environ.get("HSTS_MAX_AGE", "31536000"))   # 1 year

    EXTERNAL_TIMEOUT = float(os.environ.get("EXTERNAL_TIMEOUT", "5"))
    HOLIDAY_COUNTRY_CODE = "TR"

    DEFAULT_PAGE_SIZE = 20
    MAX_PAGE_SIZE = 100



class TestConfig(Config):
    """Configuration used by pytest: in-memory SQLite, dev auth enabled."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    AUTH_DEV_MODE = True
