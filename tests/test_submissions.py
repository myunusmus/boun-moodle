"""Tests for the Submissions resource.

Assignments are inserted directly into the database so no holiday API call happens.
"""
from datetime import datetime, timedelta, timezone

import pytest

from app.extensions import db
from app.models import Assignment, Grade, Submission
from tests.conftest import as_user


def _assignment(course_id: int, due_in: timedelta) -> int:
    a = Assignment(course_id=course_id, title="HW", max_points=100,
                   due_at=datetime.now(timezone.utc) + due_in)
    db.session.add(a)
    db.session.commit()
    return a.id


@pytest.fixture()
def open_hw(seed):
    """An assignment in course 1 (student 3 enrolled) due in 3 days."""
    return _assignment(1, timedelta(days=3))


def test_submit_and_resubmit(client, seed, open_hw):
    h = as_user(seed["students"][0])
    r = client.post(f"/api/v1/assignments/{open_hw}/submissions", headers=h, json={"content": "v1"})
    assert r.status_code == 201
    sub = r.get_json()
    assert sub["is_late"] is False and sub["grade"] is None
    assert r.headers["Location"].endswith(f"/api/v1/submissions/{sub['id']}")

    r = client.post(f"/api/v1/assignments/{open_hw}/submissions", headers=h, json={"content": "v2"})
    assert r.status_code == 200
    assert r.get_json()["id"] == sub["id"] and r.get_json()["content"] == "v2"


def test_late_submission(client, seed):
    aid = _assignment(1, timedelta(hours=-1))
    r = client.post(f"/api/v1/assignments/{aid}/submissions", headers=as_user(seed["students"][0]),
                    json={"content": "sorry"})
    assert r.status_code == 201 and r.get_json()["is_late"] is True


def test_submit_rules(client, seed, open_hw):
    url = f"/api/v1/assignments/{open_hw}/submissions"
    assert client.post(url, json={"content": "x"}).status_code == 401
    assert client.post(url, headers=as_user(seed["instructor"]), json={"content": "x"}).status_code == 403
    # student 4 is not enrolled in course 1
    assert client.post(url, headers=as_user(seed["students"][1]), json={"content": "x"}).status_code == 403
    h = as_user(seed["students"][0])
    assert client.post(url, headers=h, json={}).status_code == 400
    assert client.post(url, headers=h, json={"content": "   "}).status_code == 400
    assert client.post(url, headers=h, json={"content": 5}).status_code == 400
    assert client.post("/api/v1/assignments/999/submissions", headers=h, json={"content": "x"}).status_code == 404


def test_cannot_resubmit_after_grading(client, seed, open_hw):
    h = as_user(seed["students"][0])
    sid = client.post(f"/api/v1/assignments/{open_hw}/submissions", headers=h, json={"content": "v1"}).get_json()["id"]
    db.session.add(Grade(submission_id=sid, points=90, graded_by=seed["instructor"]))
    db.session.commit()
    r = client.post(f"/api/v1/assignments/{open_hw}/submissions", headers=h, json={"content": "v2"})
    assert r.status_code == 409


def test_list_submissions(client, seed):
    aid = _assignment(2, timedelta(days=1))           # course 2: student 4 enrolled
    s1, s2 = seed["students"]
    db.session.add_all([
        Submission(assignment_id=aid, student_id=s2, content="mine"),
        Submission(assignment_id=aid, student_id=s1, content="someone else"),   # not realistic, but tests filtering
    ])
    db.session.commit()
    url = f"/api/v1/assignments/{aid}/submissions"

    assert client.get(url, headers=as_user(seed["instructor"])).get_json()["total"] == 2
    own = client.get(url, headers=as_user(s2)).get_json()
    assert own["total"] == 1 and own["items"][0]["content"] == "mine"
    assert client.get(url, headers=as_user(s1)).status_code == 403          # not enrolled in course 2
    assert client.get("/api/v1/assignments/999/submissions", headers=as_user(s2)).status_code == 404


def test_get_submission_access(client, seed, open_hw):
    s1, s2 = seed["students"]
    sid = client.post(f"/api/v1/assignments/{open_hw}/submissions", headers=as_user(s1),
                      json={"content": "answer"}).get_json()["id"]
    assert client.get(f"/api/v1/submissions/{sid}", headers=as_user(s1)).status_code == 200
    assert client.get(f"/api/v1/submissions/{sid}", headers=as_user(seed["instructor"])).status_code == 200
    assert client.get(f"/api/v1/submissions/{sid}", headers=as_user(s2)).status_code == 403
    assert client.get("/api/v1/submissions/999", headers=as_user(s1)).status_code == 404
