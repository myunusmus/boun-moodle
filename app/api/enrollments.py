"""Enrollments (owner: Person 1). Follow the patterns in courses.py.

    POST   /api/v1/courses/<cid>/enrollments          201 | 404 | 409
        student: enrols themself (body optional); admin: body {"user_id": ...}
    GET    /api/v1/courses/<cid>/enrollments          200  course manager only -> paginated list
    DELETE /api/v1/courses/<cid>/enrollments/<uid>    204  student (self) or course manager
    PUT    /api/v1/courses/<cid>/enrollments/<uid>/letter-grade
                                                      200  course manager; body {"letter_grade": "BA"}
                                                           400 if not in models.LETTER_GRADES
    GET    /api/v1/users/me/courses                   200  courses of the current user
"""
from flask import Blueprint

from ..auth import login_required, role_required
from ..errors import not_implemented

bp = Blueprint("enrollments", __name__)


@bp.post("/courses/<int:course_id>/enrollments")
@login_required
def enroll(course_id: int):
    not_implemented("Person 1")


@bp.get("/courses/<int:course_id>/enrollments")
@role_required("instructor", "admin")
def list_enrollments(course_id: int):
    not_implemented("Person 1")


@bp.delete("/courses/<int:course_id>/enrollments/<int:user_id>")
@login_required
def unenroll(course_id: int, user_id: int):
    not_implemented("Person 1")


@bp.put("/courses/<int:course_id>/enrollments/<int:user_id>/letter-grade")
@role_required("instructor", "admin")
def set_letter_grade(course_id: int, user_id: int):
    not_implemented("Person 1")


@bp.get("/users/me/courses")
@login_required
def my_courses():
    not_implemented("Person 1")
