"""Submissions (owner: Person 1).

    POST /api/v1/assignments/<aid>/submissions   201 (first) | 200 (re-submit updates)
         student enrolled in the course; body {"content": "..."}; set is_late if now > due_at
         403 if not enrolled
    GET  /api/v1/assignments/<aid>/submissions   200  course manager: all; student: only own
    GET  /api/v1/submissions/<sid>               200  owner student or course manager, else 403
"""
from flask import Blueprint

from ..auth import login_required, role_required
from ..errors import not_implemented

bp = Blueprint("submissions", __name__)


@bp.post("/assignments/<int:assignment_id>/submissions")
@role_required("student")
def submit(assignment_id: int):
    not_implemented("Person 1")


@bp.get("/assignments/<int:assignment_id>/submissions")
@login_required
def list_submissions(assignment_id: int):
    not_implemented("Person 1")


@bp.get("/submissions/<int:submission_id>")
@login_required
def get_submission(submission_id: int):
    not_implemented("Person 1")
