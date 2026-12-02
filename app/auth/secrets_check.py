"""Start-up check that production never runs with placeholder secrets (owner: Person 2).

`check_secrets(app)` is called by `create_app()`. Outside development and
tests (i.e. TESTING is false AND AUTH_DEV_MODE is false, as on Cloud Run) the
app refuses to start if:

    * SECRET_KEY or JWT_SECRET_KEY is missing or still a placeholder value from
      config.py / .env.example, or
    * JWT_SECRET_KEY is shorter than 32 bytes (RFC 7518 minimum for HS256).

Anyone who knows the JWT key can forge a token for any user, so failing loudly
at start-up is safer than serving traffic with a guessable key.
"""
from __future__ import annotations

from flask import Flask

MIN_JWT_KEY_BYTES = 32

# Defaults from app/config.py and .env.example.
PLACEHOLDER_SECRETS = frozenset({
    "dev-secret-change-me",
    "dev-jwt-secret-change-me",
    "dev-jwt-secret-change-me-at-least-32-bytes",
    "change-me",
    "change-me-too",
})


def check_secrets(app: Flask) -> None:
    """Raise RuntimeError if a production app is configured with weak or placeholder secrets."""
    if app.config.get("TESTING") or app.config.get("AUTH_DEV_MODE"):
        return

    problems = []
    for name in ("SECRET_KEY", "JWT_SECRET_KEY"):
        value = app.config.get(name)
        if not value or value in PLACEHOLDER_SECRETS:
            problems.append(f"{name} is not set or is a placeholder")
    jwt_key = app.config.get("JWT_SECRET_KEY") or ""
    if len(jwt_key.encode()) < MIN_JWT_KEY_BYTES:
        problems.append(f"JWT_SECRET_KEY must be at least {MIN_JWT_KEY_BYTES} bytes")

    if problems:
        raise RuntimeError(
            "Refusing to start with insecure secrets (AUTH_DEV_MODE is false): "
            + "; ".join(problems)
            + ". Generate one with: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
        )
