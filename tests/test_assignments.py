"""Tests for the Assignments resource, including the Nager.Date holiday warning.

The holiday service is always mocked: `holidays.holiday_on` is replaced per test.
"""
import pytest

from app.errors import ExternalServiceError
from app.services import holidays
from tests.conftest import as_user

REPUBLIC_DAY = {"date": "2026-10-29", "name": "Republic Day", "local_name": "Cumhuriyet Bayramı"}


@pytest.fixture(autouse=True)
def no_holidays(monkeypatch):
    """Default: the holiday API answers 'no holiday' without any network call."""
    monkeypatch.setattr(holidays, "holiday_on", lambda day: None)


def _create(client, seed, course_id=1, **overrides):
    body = {"title": "HW1", "due_at": "2026-12-01T23:59:00+03:00", "max_points": 50, **overrides}
    return client.post(f"/api/v1/courses/{course_id}/assignments", headers=as_user(seed["instructor"]), json=body)


def test_create_and_get_assignment(client, seed):
    r = _create(client, seed)
    assert r.status_code == 201
    a = r.get_json()
    assert a["title"] == "HW1" and a["max_points"] == 50 and a["warnings"] == []
    assert a["due_at"] == "2026-12-01T20:59:00+00:00"      # stored in UTC
    assert r.headers["Location"].endswith(f"/api/v1/assignments/{a['id']}")

    # enrolled student can read
    r = client.get(f"/api/v1/assignments/{a['id']}", headers=as_user(seed["students"][0]))
    assert r.status_code == 200 and r.get_json()["id"] == a["id"]


def test_naive_due_at_is_istanbul_time(client, seed):
    r = _create(client, seed, due_at="2026-12-01T23:59:00")
    assert r.get_json()["due_at"] == "2026-12-01T20:59:00+00:00"


def test_holiday_warning(client, seed, monkeypatch):
    seen = []

    def fake(day):
        seen.append(day.isoformat())
        return REPUBLIC_DAY

    monkeypatch.setattr(holidays, "holiday_on", fake)
    # 01:00 Istanbul on Oct 29 is still Oct 28 in UTC - the check must use the Istanbul date
    r = _create(client, seed, due_at="2026-10-29T01:00:00+03:00")
    assert r.status_code == 201
    assert r.get_json()["warnings"] == ["Due date falls on a public holiday: Cumhuriyet Bayramı"]
    assert seen == ["2026-10-29"]


def test_holiday_api_down_still_saves(client, seed, monkeypatch):
    def down(day):
        raise ExternalServiceError("nager.date")

    monkeypatch.setattr(holidays, "holiday_on", down)
    r = _create(client, seed)
    assert r.status_code == 201
    assert r.get_json()["warnings"] == ["Holiday check unavailable"]
    assert client.get("/api/v1/courses/1/assignments", headers=as_user(seed["instructor"])).get_json()["total"] == 1


def test_create_validation(client, seed):
    assert _create(client, seed, title="").status_code == 400
    assert _create(client, seed, due_at="next friday").status_code == 400
    assert _create(client, seed, due_at=12345).status_code == 400
    assert _create(client, seed, max_points=0).status_code == 400
    assert _create(client, seed, max_points=True).status_code == 400
    r = client.post("/api/v1/courses/1/assignments", headers=as_user(seed["instructor"]), json={"title": "x"})
    assert r.status_code == 400 and r.get_json()["error"]["details"]["missing"] == ["due_at"]


def test_create_permissions(client, seed):
    r = client.post("/api/v1/courses/1/assignments", json={"title": "x", "due_at": "2026-12-01T10:00:00"})
    assert r.status_code == 401
    r = client.post("/api/v1/courses/1/assignments", headers=as_user(seed["students"][0]),
                    json={"title": "x", "due_at": "2026-12-01T10:00:00"})
    assert r.status_code == 403
    assert _create(client, seed, course_id=999).status_code == 404


def test_list_visibility(client, seed):
    _create(client, seed, title="Later", due_at="2026-12-20T10:00:00")
    _create(client, seed, title="Sooner", due_at="2026-12-05T10:00:00")

    r = client.get("/api/v1/courses/1/assignments", headers=as_user(seed["students"][0]))
    assert r.status_code == 200
    assert [a["title"] for a in r.get_json()["items"]] == ["Sooner", "Later"]

    # student 4 is not enrolled in course 1
    assert client.get("/api/v1/courses/1/assignments", headers=as_user(seed["students"][1])).status_code == 403
    assert client.get("/api/v1/courses/999/assignments", headers=as_user(seed["admin"])).status_code == 404


def test_get_forbidden_and_missing(client, seed):
    aid = _create(client, seed).get_json()["id"]
    assert client.get(f"/api/v1/assignments/{aid}", headers=as_user(seed["students"][1])).status_code == 403
    assert client.get("/api/v1/assignments/999", headers=as_user(seed["admin"])).status_code == 404


def test_patch_assignment(client, seed, monkeypatch):
    aid = _create(client, seed).get_json()["id"]
    h = as_user(seed["instructor"])

    r = client.patch(f"/api/v1/assignments/{aid}", headers=h, json={"title": "HW1 (updated)"})
    assert r.status_code == 200
    assert r.get_json()["title"] == "HW1 (updated)" and r.get_json()["warnings"] == []

    monkeypatch.setattr(holidays, "holiday_on", lambda day: REPUBLIC_DAY)
    r = client.patch(f"/api/v1/assignments/{aid}", headers=h, json={"due_at": "2026-10-29T17:00:00+03:00"})
    assert r.status_code == 200 and len(r.get_json()["warnings"]) == 1

    assert client.patch(f"/api/v1/assignments/{aid}", headers=h, json={"course_id": 2}).status_code == 400
    assert client.patch(f"/api/v1/assignments/{aid}", headers=h, json={"max_points": -1}).status_code == 400
    assert client.patch(f"/api/v1/assignments/{aid}", headers=as_user(seed["students"][0]),
                        json={"title": "hacked"}).status_code == 403
    assert client.patch("/api/v1/assignments/999", headers=h, json={"title": "x"}).status_code == 404


def test_delete_assignment(client, seed):
    aid = _create(client, seed).get_json()["id"]
    assert client.delete(f"/api/v1/assignments/{aid}", headers=as_user(seed["students"][0])).status_code == 403
    assert client.delete(f"/api/v1/assignments/{aid}", headers=as_user(seed["instructor"])).status_code == 204
    assert client.get(f"/api/v1/assignments/{aid}", headers=as_user(seed["instructor"])).status_code == 404


def test_bad_input_never_reaches_the_database(client, seed):
    """Regression: these used to return 500 or store junk (and would 500 on PostgreSQL)."""
    h = {**as_user(seed["instructor"]), "Content-Type": "application/json"}
    base = '{"title": "x", "due_at": "2026-12-01T10:00:00", "max_points": %s}'
    assert client.post("/api/v1/courses/1/assignments", headers=h, data=base % "NaN").status_code == 400
    assert client.post("/api/v1/courses/1/assignments", headers=h, data=base % "Infinity").status_code == 400
    assert _create(client, seed, title={"a": 1}).status_code == 400
    assert _create(client, seed, description={"a": 1}).status_code == 400
    assert _create(client, seed, title="a" * 201).status_code == 400       # VARCHAR(200)
    assert _create(client, seed, title="a" * 200).status_code == 201
