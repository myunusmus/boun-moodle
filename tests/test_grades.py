"""Tests for the Grades resource. Data is inserted directly (no holiday API calls)."""
from datetime import datetime, timedelta, timezone

import pytest

from app.extensions import db
from app.models import Assignment, Enrollment, Submission
from tests.conftest import as_user


@pytest.fixture()
def subs(seed):
    """Course 1 assignment (max 50) with submissions from both students (student 4 enrolled too)."""
    s1, s2 = seed["students"]
    db.session.add(Enrollment(user_id=s2, course_id=1))
    a = Assignment(course_id=1, title="HW", max_points=50, due_at=datetime.now(timezone.utc) + timedelta(days=1))
    db.session.add(a)
    db.session.flush()
    sub1 = Submission(assignment_id=a.id, student_id=s1, content="a")
    sub2 = Submission(assignment_id=a.id, student_id=s2, content="b")
    db.session.add_all([sub1, sub2])
    db.session.commit()
    return {"s1": sub1.id, "s2": sub2.id}


def test_grade_create_then_update(client, seed, subs):
    h = as_user(seed["instructor"])
    url = f"/api/v1/submissions/{subs['s1']}/grade"
    r = client.put(url, headers=h, json={"points": 45, "feedback": "Good"})
    assert r.status_code == 201
    g = r.get_json()
    assert g["points"] == 45 and g["feedback"] == "Good" and g["graded_by"] == seed["instructor"]
    assert g["student_id"] == seed["students"][0]

    r = client.put(url, headers=h, json={"points": 50})
    assert r.status_code == 200 and r.get_json()["points"] == 50 and r.get_json()["id"] == g["id"]

    # grade is visible on the submission
    sub = client.get(f"/api/v1/submissions/{subs['s1']}", headers=as_user(seed["students"][0])).get_json()
    assert sub["grade"]["points"] == 50


def test_grade_validation(client, seed, subs):
    h = as_user(seed["instructor"])
    url = f"/api/v1/submissions/{subs['s1']}/grade"
    assert client.put(url, headers=h, json={}).status_code == 400
    assert client.put(url, headers=h, json={"points": -1}).status_code == 400
    assert client.put(url, headers=h, json={"points": 51}).status_code == 400      # max_points is 50
    assert client.put(url, headers=h, json={"points": "40"}).status_code == 400
    assert client.put(url, headers=h, json={"points": 40, "feedback": 3}).status_code == 400
    assert client.put("/api/v1/submissions/999/grade", headers=h, json={"points": 1}).status_code == 404


def test_grade_permissions(client, seed, subs):
    url = f"/api/v1/submissions/{subs['s1']}/grade"
    assert client.put(url, json={"points": 1}).status_code == 401
    assert client.put(url, headers=as_user(seed["students"][0]), json={"points": 50}).status_code == 403
    assert client.put(url, headers=as_user(seed["admin"]), json={"points": 10}).status_code == 201


def test_course_grades(client, seed, subs):
    h = as_user(seed["instructor"])
    client.put(f"/api/v1/submissions/{subs['s1']}/grade", headers=h, json={"points": 30})
    client.put(f"/api/v1/submissions/{subs['s2']}/grade", headers=h, json={"points": 40})

    assert client.get("/api/v1/courses/1/grades", headers=h).get_json()["total"] == 2
    own = client.get("/api/v1/courses/1/grades", headers=as_user(seed["students"][0])).get_json()
    assert own["total"] == 1 and own["items"][0]["points"] == 30

    # student 3 is not enrolled in course 2
    assert client.get("/api/v1/courses/2/grades", headers=as_user(seed["students"][0])).status_code == 403
    assert client.get("/api/v1/courses/999/grades", headers=h).status_code == 404
    assert client.get("/api/v1/courses/1/grades").status_code == 401


def test_non_finite_points_rejected(client, seed, subs):
    h = {**as_user(seed["instructor"]), "Content-Type": "application/json"}
    url = f"/api/v1/submissions/{subs['s1']}/grade"
    assert client.put(url, headers=h, data='{"points": NaN}').status_code == 400
    assert client.put(url, headers=h, data='{"points": Infinity}').status_code == 400
