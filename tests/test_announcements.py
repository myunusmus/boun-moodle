"""Tests for the Announcements resource."""
from tests.conftest import as_user


def _post(client, seed, course_id=1, user=None, **body):
    payload = {"title": "Midterm", "body": "Midterm is on Dec 10.", **body}
    return client.post(f"/api/v1/courses/{course_id}/announcements",
                       headers=as_user(user or seed["instructor"]), json=payload)


def test_create_list_get_delete(client, seed):
    r = _post(client, seed)
    assert r.status_code == 201
    a = r.get_json()
    assert a["author_id"] == seed["instructor"] and a["title"] == "Midterm"
    assert r.headers["Location"].endswith(f"/api/v1/announcements/{a['id']}")
    _post(client, seed, title="Second")

    r = client.get("/api/v1/courses/1/announcements", headers=as_user(seed["students"][0]))
    assert r.status_code == 200
    assert [x["title"] for x in r.get_json()["items"]] == ["Second", "Midterm"]

    assert client.get(f"/api/v1/announcements/{a['id']}", headers=as_user(seed["students"][0])).status_code == 200
    assert client.delete(f"/api/v1/announcements/{a['id']}", headers=as_user(seed["instructor"])).status_code == 204
    assert client.get(f"/api/v1/announcements/{a['id']}", headers=as_user(seed["instructor"])).status_code == 404


def test_create_validation_and_permissions(client, seed):
    assert _post(client, seed, title="").status_code == 400
    assert _post(client, seed, body="   ").status_code == 400
    assert _post(client, seed, title=5).status_code == 400
    assert _post(client, seed, user=seed["students"][0]).status_code == 403
    assert _post(client, seed, course_id=999).status_code == 404
    r = client.post("/api/v1/courses/1/announcements", json={"title": "x", "body": "y"})
    assert r.status_code == 401


def test_visibility(client, seed):
    aid = _post(client, seed).get_json()["id"]
    outsider = seed["students"][1]           # not enrolled in course 1
    assert client.get("/api/v1/courses/1/announcements", headers=as_user(outsider)).status_code == 403
    assert client.get(f"/api/v1/announcements/{aid}", headers=as_user(outsider)).status_code == 403
    assert client.get("/api/v1/courses/999/announcements", headers=as_user(seed["admin"])).status_code == 404


def test_delete_permissions(client, seed):
    aid = _post(client, seed).get_json()["id"]
    assert client.delete(f"/api/v1/announcements/{aid}", headers=as_user(seed["students"][0])).status_code == 403
    assert client.delete("/api/v1/announcements/999", headers=as_user(seed["admin"])).status_code == 404
    assert client.delete(f"/api/v1/announcements/{aid}", headers=as_user(seed["admin"])).status_code == 204


def test_long_title_rejected(client, seed):
    assert _post(client, seed, title="a" * 201).status_code == 400
