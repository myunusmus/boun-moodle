"""Tests for the Nager.Date integration. The HTTP call is always mocked."""
from datetime import date

import pytest
import requests

from app.services import holidays


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload, self.status_code = payload, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))

    def json(self):
        return self._payload


@pytest.fixture(autouse=True)
def clear_cache():
    holidays._cache.clear()


def test_holidays_endpoint(client, monkeypatch):
    payload = [{"date": "2026-10-29", "name": "Republic Day", "localName": "Cumhuriyet Bayramı"}]
    monkeypatch.setattr(holidays.requests, "get", lambda *a, **k: FakeResponse(payload))

    r = client.get("/api/v1/calendar/holidays?year=2026")
    assert r.status_code == 200
    assert r.get_json()["holidays"][0]["local_name"] == "Cumhuriyet Bayramı"


def test_holiday_on(app, monkeypatch):
    payload = [{"date": "2026-10-29", "name": "Republic Day", "localName": "Cumhuriyet Bayramı"}]
    monkeypatch.setattr(holidays.requests, "get", lambda *a, **k: FakeResponse(payload))
    assert holidays.holiday_on(date(2026, 10, 29))["name"] == "Republic Day"
    assert holidays.holiday_on(date(2026, 10, 30)) is None


def test_external_failure_returns_502(client, monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(holidays.requests, "get", boom)
    r = client.get("/api/v1/calendar/holidays?year=2026")
    assert r.status_code == 502
    assert r.get_json()["error"]["details"]["service"] == "nager.date"


@pytest.mark.parametrize("year", ["abc", "2026.5", "1800", "3000"])
def test_invalid_year_returns_400(client, monkeypatch, year):
    monkeypatch.setattr(holidays.requests, "get", lambda *a, **k: pytest.fail("no HTTP call expected"))
    r = client.get(f"/api/v1/calendar/holidays?year={year}")
    assert r.status_code == 400
