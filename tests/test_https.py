"""Tests for HTTPS hardening (app/auth/https.py): ProxyFix, HSTS, security headers.

Cloud Run forwards requests over HTTP with `X-Forwarded-Proto: https`; these
tests simulate that with the same header.
"""
import pytest

from app import create_app
from app.config import TestConfig
from app.extensions import db
from tests.conftest import as_user

BEHIND_CLOUD_RUN = {"X-Forwarded-Proto": "https", "X-Forwarded-For": "203.0.113.7"}


def test_hsts_sent_on_forwarded_https(client):
    r = client.get("/health", headers=BEHIND_CLOUD_RUN)
    assert r.status_code == 200
    assert r.headers["Strict-Transport-Security"] == "max-age=31536000; includeSubDomains"


def test_hsts_sent_on_direct_https(client):
    r = client.get("/health", base_url="https://localhost")
    assert "Strict-Transport-Security" in r.headers


def test_no_hsts_over_plain_http(client):
    r = client.get("/health")
    assert "Strict-Transport-Security" not in r.headers


def test_security_headers_on_every_response(client):
    for r in (client.get("/health"), client.get("/api/v1/does-not-exist")):
        assert r.headers["X-Content-Type-Options"] == "nosniff"
        assert r.headers["X-Frame-Options"] == "DENY"
        assert r.headers["Referrer-Policy"] == "no-referrer"


def test_headers_on_error_responses(client, seed):
    r = client.get("/api/v1/courses/999", headers={**as_user(3), **BEHIND_CLOUD_RUN})
    assert r.status_code == 404
    assert "Strict-Transport-Security" in r.headers


def test_absolute_urls_use_https_behind_proxy(app):
    from flask import url_for

    seen = {}

    @app.get("/_url")
    def _url():
        seen["url"] = url_for("health", _external=True)
        return "", 204

    app.test_client().get("/_url", headers=BEHIND_CLOUD_RUN)
    assert seen["url"].startswith("https://")


def test_proxy_fix_sets_client_ip(app):
    from flask import request

    seen = {}

    @app.get("/_ip")
    def _ip():
        seen["ip"], seen["secure"] = request.remote_addr, request.is_secure
        return "", 204

    app.test_client().get("/_ip", headers=BEHIND_CLOUD_RUN)
    assert seen == {"ip": "203.0.113.7", "secure": True}


def test_forwarded_host_is_not_trusted(app):
    from flask import url_for

    seen = {}

    @app.get("/_host")
    def _host():
        seen["url"] = url_for("health", _external=True)
        return "", 204

    app.test_client().get("/_host", headers={**BEHIND_CLOUD_RUN, "X-Forwarded-Host": "evil.example"})
    assert "evil.example" not in seen["url"]


@pytest.fixture()
def make_app():
    """Build an app with overridden HTTPS settings."""
    def _make(**overrides):
        config = type("Cfg", (TestConfig,), overrides)
        app = create_app(config)
        with app.app_context():
            db.create_all()
        return app
    return _make


def test_hsts_can_be_disabled(make_app):
    r = make_app(HSTS_MAX_AGE=0).test_client().get("/health", headers=BEHIND_CLOUD_RUN)
    assert "Strict-Transport-Security" not in r.headers


def test_forwarded_headers_ignored_without_proxy_fix(make_app):
    r = make_app(PROXY_FIX_HOPS=0).test_client().get("/health", headers=BEHIND_CLOUD_RUN)
    assert "Strict-Transport-Security" not in r.headers
