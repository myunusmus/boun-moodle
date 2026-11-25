"""Tests for the Enrollments resource.

Seed: student 3 is enrolled in course 1 (CMPE 322), student 4 in course 2 (DSAI 523);
instructor 2 teaches both courses.
"""
from tests.conftest import as_user


def test_student_self_enrol_and_duplicate(client, seed):
    s1 = seed["students"][0]
    r = client.post("/api/v1/courses/2/enrollments", headers=as_user(s1))
    assert r.status_code == 201
    body = r.get_json()
    assert body["user_id"] == s1 and body["course_id"] == 2
    assert body["user"]["full_name"] == "Ali Kaya"
    assert r.headers["Location"].endswith("/api/v1/courses/2/enrollments")

    dup = client.post("/api/v1/courses/2/enrollments", headers=as_user(s1))
    assert dup.status_code == 409


def test_enrol_requires_auth_and_existing_course(client, seed):
    assert client.post("/api/v1/courses/2/enrollments").status_code == 401
    r = client.post("/api/v1/courses/999/enrollments", headers=as_user(seed["students"][0]))
    assert r.status_code == 404


def test_student_cannot_enrol_someone_else(client, seed):
    s1, s2 = seed["students"]
    r = client.post("/api/v1/courses/1/enrollments", headers=as_user(s1), json={"user_id": s2})
    assert r.status_code == 403


def test_instructor_cannot_enrol(client, seed):
    r = client.post("/api/v1/courses/1/enrollments", headers=as_user(seed["instructor"]))
    assert r.status_code == 403


def test_admin_enrols_student(client, seed):
    h = as_user(seed["admin"])
    assert client.post("/api/v1/courses/1/enrollments", headers=h).status_code == 400   # user_id missing
    assert client.post("/api/v1/courses/1/enrollments", headers=h, json={"user_id": "x"}).status_code == 400
    assert client.post("/api/v1/courses/1/enrollments", headers=h, json={"user_id": 999}).status_code == 404
    # instructors cannot be enrolled
    assert client.post("/api/v1/courses/1/enrollments", headers=h,
                       json={"user_id": seed["instructor"]}).status_code == 400
    r = client.post("/api/v1/courses/1/enrollments", headers=h, json={"user_id": seed["students"][1]})
    assert r.status_code == 201


def test_list_enrollments_manager_only(client, seed):
    r = client.get("/api/v1/courses/1/enrollments", headers=as_user(seed["instructor"]))
    assert r.status_code == 200
    body = r.get_json()
    assert body["total"] == 1 and body["items"][0]["user_id"] == seed["students"][0]

    assert client.get("/api/v1/courses/1/enrollments",
                      headers=as_user(seed["students"][0])).status_code == 403
    assert client.get("/api/v1/courses/999/enrollments",
                      headers=as_user(seed["instructor"])).status_code == 404


def test_other_instructor_is_not_manager(client, seed, app):
    from app.extensions import db
    from app.models import User

    other = User(email="other@bogazici.edu.tr", full_name="Other Hoca", role="instructor")
    db.session.add(other)
    db.session.commit()
    r = client.get("/api/v1/courses/1/enrollments", headers=as_user(other.id))
    assert r.status_code == 403


def test_unenrol_self_and_permissions(client, seed):
    s1, s2 = seed["students"]
    # another student cannot remove s1
    assert client.delete(f"/api/v1/courses/1/enrollments/{s1}", headers=as_user(s2)).status_code == 403
    # not enrolled -> 404
    assert client.delete(f"/api/v1/courses/1/enrollments/{s2}", headers=as_user(s2)).status_code == 404
    assert client.delete(f"/api/v1/courses/1/enrollments/{s1}", headers=as_user(s1)).status_code == 204
    assert client.delete(f"/api/v1/courses/1/enrollments/{s1}", headers=as_user(s1)).status_code == 404


def test_manager_unenrols_student(client, seed):
    s2 = seed["students"][1]
    r = client.delete(f"/api/v1/courses/2/enrollments/{s2}", headers=as_user(seed["instructor"]))
    assert r.status_code == 204


def test_letter_grade(client, seed):
    s1 = seed["students"][0]
    h = as_user(seed["instructor"])
    url = f"/api/v1/courses/1/enrollments/{s1}/letter-grade"

    r = client.put(url, headers=h, json={"letter_grade": "ba"})
    assert r.status_code == 200 and r.get_json()["letter_grade"] == "BA"
    assert client.put(url, headers=h, json={"letter_grade": "A+"}).status_code == 400
    assert client.put(url, headers=h, json={}).status_code == 400
    assert client.put(url, headers=h, json={"letter_grade": None}).get_json()["letter_grade"] is None

    assert client.put(url, headers=as_user(s1), json={"letter_grade": "AA"}).status_code == 403
    assert client.put(f"/api/v1/courses/1/enrollments/{seed['students'][1]}/letter-grade",
                      headers=h, json={"letter_grade": "AA"}).status_code == 404


def test_my_courses(client, seed):
    r = client.get("/api/v1/users/me/courses", headers=as_user(seed["students"][0]))
    assert r.status_code == 200
    assert [c["code"] for c in r.get_json()["items"]] == ["CMPE 322"]

    r = client.get("/api/v1/users/me/courses", headers=as_user(seed["instructor"]))
    assert r.get_json()["total"] == 2

    assert client.get("/api/v1/users/me/courses").status_code == 401


def test_admin_sees_all_courses(client, seed):
    r = client.get("/api/v1/users/me/courses", headers=as_user(seed["admin"]))
    assert r.status_code == 200 and r.get_json()["total"] == 2
