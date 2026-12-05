"""HTTPS hardening (owner: Person 2).

Cloud Run terminates TLS at Google's front end and forwards the request to the
container over plain HTTP, adding `X-Forwarded-Proto: https` and
`X-Forwarded-For: <client ip>`. Cloud Run itself redirects `http://` to
`https://`, so this module does not redirect; it makes the app aware of HTTPS
and tells browsers to stay on it:

* `ProxyFix` trusts the forwarded headers from `PROXY_FIX_HOPS` proxies, so
  `request.is_secure`, `request.remote_addr` and absolute URLs (for example the
  `Location` header of a 201) use the original `https` scheme and client IP.
* `Strict-Transport-Security` (HSTS) is sent on every HTTPS response, so a
  browser that has seen the API once refuses to talk to it over plain HTTP.
  It is not sent over plain HTTP (browsers ignore it there, RFC 6797 §8.1).
* A few cheap security headers for a JSON API: `X-Content-Type-Options`,
  `X-Frame-Options` and `Referrer-Policy`.

Settings (app/config.py, environment variables of the same name):
    PROXY_FIX_HOPS  number of trusted proxies in front of the app (Cloud Run: 1,
                    0 disables ProxyFix)
    HSTS_MAX_AGE    seconds browsers remember HTTPS-only (0 disables HSTS)
"""
from __future__ import annotations

from flask import Flask, Response, request
from werkzeug.middleware.proxy_fix import ProxyFix

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}


def init_https(app: Flask) -> None:
    """Install ProxyFix and the HSTS / security-header hook on `app`."""
    hops = int(app.config.get("PROXY_FIX_HOPS", 0))
    if hops > 0:
        # Only the headers Cloud Run actually sets. X-Forwarded-Host/-Port are not
        # trusted: a client could send them and poison absolute URLs.
        app.wsgi_app = ProxyFix(  # type: ignore[method-assign]
            app.wsgi_app, x_for=hops, x_proto=hops, x_host=0, x_port=0
        )

    max_age = int(app.config.get("HSTS_MAX_AGE", 0))
    hsts = f"max-age={max_age}; includeSubDomains" if max_age > 0 else None

    @app.after_request
    def add_security_headers(response: Response) -> Response:
        """Add HSTS (HTTPS only) and the static security headers."""
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        if hsts and request.is_secure:
            response.headers.setdefault("Strict-Transport-Security", hsts)
        return response
