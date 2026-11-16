"""Grades (owner: Person 1).

    PUT /api/v1/submissions/<sid>/grade   201 (created) | 200 (updated)
        course manager; body {"points": 85, "feedback": "..."}; 400 if points < 0 or > max_points
    GET /api/v1/courses/<cid>/grades      200  course manager: every student's grades;
                                               student: only their own
"""
from flask import Blueprint

from ..auth import login_required, role_required
from ..errors import not_implemented

bp = Blueprint("grades", __name__)


@bp.put("/submissions/<int:submission_id>/grade")
@role_required("instructor", "admin")
def grade_submission(submission_id: int):
    not_implemented("Person 1")


@bp.get("/courses/<int:course_id>/grades")
@login_required
def course_grades(course_id: int):
    not_implemented("Person 1")
