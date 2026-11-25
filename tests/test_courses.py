"""Tests for the reference Courses resource - use as a template for other resources."""
from tests.conftest import as_user


def test_health(client):
    assert client.get("/health").status_code == 200


def test_list_courses_is_public_and_paginated(client, seed):
    r = client.get("/api/v1/courses?term=2026-Fall&dept=cmpe")
    assert r.status_code == 200
    body = r.get_json()
    assert body["total"] == 1
    assert body["items"][0]["code"] == "CMPE 322"


def test_create_course_requires_auth(client, seed):
    r = client.post("/api/v1/courses", json={"code": "CMPE 150", "title": "Intro", "term": "2026-Fall"})
    assert r.status_code == 401
    assert r.get_json()["error"]["status"] == 401


def test_student_cannot_create_course(client, seed):
    r = client.post("/api/v1/courses", headers=as_user(seed["students"][0]),
                    json={"code": "CMPE 150", "title": "Intro", "term": "2026-Fall"})
    assert r.status_code == 403


def test_instructor_crud_flow(client, seed):
    h = as_user(seed["instructor"])
    r = client.post("/api/v1/courses", headers=h, json={"code": "cmpe150", "title": "Intro", "term": "2026-Fall"})
    assert r.status_code == 201
    course = r.get_json()
    assert course["code"] == "CMPE 150"
    assert r.headers["Location"].endswith(f"/api/v1/courses/{course['id']}")

    # duplicate code+term+section -> 409
    dup = client.post("/api/v1/courses", headers=h, json={"code": "CMPE 150", "title": "x", "term": "2026-Fall"})
    assert dup.status_code == 409

    r = client.patch(f"/api/v1/courses/{course['id']}", headers=h, json={"title": "Intro to Computing"})
    assert r.status_code == 200 and r.get_json()["title"] == "Intro to Computing"

    assert client.delete(f"/api/v1/courses/{course['id']}", headers=h).status_code == 204
    assert client.get(f"/api/v1/courses/{course['id']}").status_code == 404


def test_validation_errors(client, seed):
    h = as_user(seed["instructor"])
    assert client.post("/api/v1/courses", headers=h, json={"title": "x"}).status_code == 400
    assert client.post("/api/v1/courses", headers=h,
                       json={"code": "XX", "title": "x", "term": "2026-Fall"}).status_code == 400
    assert client.post("/api/v1/courses", headers=h,
                       json={"code": "CMPE 1", "title": "x", "term": "fall"}).status_code == 400


def test_unknown_course_returns_404(client, seed):
    r = client.get("/api/v1/courses/999")
    assert r.status_code == 404
    assert r.get_json()["error"]["message"] == "Course not found"


def test_course_text_fields_validated(client, seed):
    h = as_user(seed["instructor"])
    base = {"code": "CMPE 150", "term": "2026-Fall"}
    assert client.post("/api/v1/courses", headers=h, json={**base, "title": "a" * 201}).status_code == 400
    assert client.post("/api/v1/courses", headers=h, json={**base, "title": 5}).status_code == 400
    assert client.post("/api/v1/courses", headers=h,
                       json={**base, "title": "Intro", "description": ["x"]}).status_code == 400
