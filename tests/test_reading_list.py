"""Tests for the Open Library integration and the reading-list endpoints.

Every HTTP call is mocked (see tests/test_holidays.py for the same pattern).
Seed ids (tests/conftest.py): admin=1, instructor=2, students=[3, 4],
courses=[1, 2]; courses 1 and 2 both belong to instructor 2.
"""
import pytest
import requests

from app.errors import ExternalServiceError
from app.extensions import db
from app.models import User
from app.services import openlibrary
from tests.conftest import as_user

ISBN = "9781449373320"


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload, self.status_code = payload, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))

    def json(self):
        return self._payload


def book_payload(isbn: str = ISBN) -> dict:
    """What Open Library returns for a known ISBN."""
    return {
        f"ISBN:{isbn}": {
            "title": "Designing Data-Intensive Applications",
            "authors": [{"name": "Martin Kleppmann"}],
            "publish_date": "March 2017",
            "cover": {"medium": "https://covers.openlibrary.org/b/id/1-M.jpg"},
        }
    }


@pytest.fixture(autouse=True)
def clear_cache():
    openlibrary._cache.clear()


@pytest.fixture()
def fake_api(monkeypatch):
    """Make every Open Library call succeed with `book_payload()`."""
    monkeypatch.setattr(
        openlibrary.requests, "get", lambda *a, **k: FakeResponse(book_payload())
    )


def add_book(client, course_id=1, user=2, isbn=ISBN):
    return client.post(
        f"/api/v1/courses/{course_id}/reading-list",
        json={"isbn": isbn},
        headers=as_user(user),
    )


def test_fetch_book_shape(app, fake_api):
    book = openlibrary.fetch_book(ISBN)
    assert book == {
        "isbn": ISBN,
        "title": "Designing Data-Intensive Applications",
        "authors": "Martin Kleppmann",
        "publish_year": 2017,
        "cover_url": "https://covers.openlibrary.org/b/id/1-M.jpg",
    }


def test_fetch_book_unknown_isbn_returns_none(app, monkeypatch):
    monkeypatch.setattr(openlibrary.requests, "get", lambda *a, **k: FakeResponse({}))
    assert openlibrary.fetch_book("9999999999999") is None


def test_fetch_book_external_failure(app, monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(openlibrary.requests, "get", boom)
    with pytest.raises(ExternalServiceError) as exc:
        openlibrary.fetch_book(ISBN)
    assert exc.value.status == 502
    assert exc.value.details["service"] == "openlibrary"


def test_list_requires_login(client, seed):
    assert client.get("/api/v1/courses/1/reading-list").status_code == 401


def test_list_unknown_course(client, seed):
    r = client.get("/api/v1/courses/999/reading-list", headers=as_user(3))
    assert r.status_code == 404


def test_list_is_paginated_and_empty(client, seed):
    r = client.get("/api/v1/courses/1/reading-list", headers=as_user(3))
    assert r.status_code == 200
    assert r.get_json() == {"items": [], "page": 1, "per_page": 20, "total": 0}


def test_add_book(client, seed, fake_api):
    r = add_book(client)
    assert r.status_code == 201
    body = r.get_json()
    assert body["isbn"] == ISBN
    assert body["title"] == "Designing Data-Intensive Applications"
    assert body["authors"] == "Martin Kleppmann"
    assert body["publish_year"] == 2017
    assert r.headers["Location"].endswith("/api/v1/courses/1/reading-list")

    listing = client.get("/api/v1/courses/1/reading-list", headers=as_user(3)).get_json()
    assert listing["total"] == 1
    assert listing["items"][0]["id"] == body["id"]


def test_add_book_normalizes_separators(client, seed, fake_api):
    r = add_book(client, isbn="978-1-4493-7332-0")
    assert r.status_code == 201
    assert r.get_json()["isbn"] == ISBN


def test_add_invalid_isbn(client, seed, fake_api):
    for bad in ("12345", "12345678901234", "abcdefghij", 42):
        r = add_book(client, isbn=bad)
        assert r.status_code == 400, bad


def test_add_unknown_isbn(client, seed, monkeypatch):
    monkeypatch.setattr(openlibrary.requests, "get", lambda *a, **k: FakeResponse({}))
    r = add_book(client, isbn="9999999999999")
    assert r.status_code == 404


def test_add_duplicate_conflicts(client, seed, fake_api):
    assert add_book(client).status_code == 201
    assert add_book(client).status_code == 409


def test_student_cannot_add(client, seed, fake_api):
    assert add_book(client, user=3).status_code == 403


def test_other_instructor_cannot_add(client, seed, app, fake_api):
    with app.app_context():
        other = User(email="other@bogazici.edu.tr", full_name="Other Hoca", role="instructor")
        other.set_password("demo1234")
        db.session.add(other)
        db.session.commit()
        other_id = other.id
    assert add_book(client, user=other_id).status_code == 403


def test_admin_can_add(client, seed, fake_api):
    assert add_book(client, user=1).status_code == 201


def test_external_failure_returns_502(client, seed, monkeypatch):
    def boom(*a, **k):
        raise requests.Timeout("slow")

    monkeypatch.setattr(openlibrary.requests, "get", boom)
    r = add_book(client)
    assert r.status_code == 502
    assert r.get_json()["error"]["details"]["service"] == "openlibrary"


def test_delete_book(client, seed, fake_api):
    item_id = add_book(client).get_json()["id"]
    r = client.delete(
        f"/api/v1/courses/1/reading-list/{item_id}", headers=as_user(2)
    )
    assert r.status_code == 204
    assert client.get(
        "/api/v1/courses/1/reading-list", headers=as_user(3)
    ).get_json()["total"] == 0
    # already gone
    assert client.delete(
        f"/api/v1/courses/1/reading-list/{item_id}", headers=as_user(2)
    ).status_code == 404


def test_delete_item_from_other_course_is_404(client, seed, fake_api):
    item_id = add_book(client, course_id=1).get_json()["id"]
    r = client.delete(
        f"/api/v1/courses/2/reading-list/{item_id}", headers=as_user(2)
    )
    assert r.status_code == 404


def test_student_cannot_delete(client, seed, fake_api):
    item_id = add_book(client).get_json()["id"]
    assert client.delete(
        f"/api/v1/courses/1/reading-list/{item_id}", headers=as_user(3)
    ).status_code == 403
