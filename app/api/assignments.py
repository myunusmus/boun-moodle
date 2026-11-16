"""Assignments (owner: Person 1).

    GET    /api/v1/courses/<cid>/assignments   200  enrolled students + course manager
    POST   /api/v1/courses/<cid>/assignments   201  course manager; body {title, due_at (ISO-8601), description?, max_points?}
    GET    /api/v1/assignments/<aid>           200 | 403 | 404
    PATCH  /api/v1/assignments/<aid>           200  course manager
    DELETE /api/v1/assignments/<aid>           204  course manager

External-service integration (with Person 3): on POST/PATCH call
`app.services.holidays.holiday_on(due_at.date())`. If it returns a holiday, still
save, but add `"warnings": ["Due date falls on a public holiday: <localName>"]`
to the response. If it raises ExternalServiceError, save anyway and add
`"warnings": ["Holiday check unavailable"]` - an outage must not block teaching.
"""
from flask import Blueprint

from ..auth import login_required, role_required
from ..errors import not_implemented

bp = Blueprint("assignments", __name__)


@bp.get("/courses/<int:course_id>/assignments")
@login_required
def list_assignments(course_id: int):
    not_implemented("Person 1")


@bp.post("/courses/<int:course_id>/assignments")
@role_required("instructor", "admin")
def create_assignment(course_id: int):
    not_implemented("Person 1")


@bp.get("/assignments/<int:assignment_id>")
@login_required
def get_assignment(assignment_id: int):
    not_implemented("Person 1")


@bp.patch("/assignments/<int:assignment_id>")
@role_required("instructor", "admin")
def update_assignment(assignment_id: int):
    not_implemented("Person 1")


@bp.delete("/assignments/<int:assignment_id>")
@role_required("instructor", "admin")
def delete_assignment(assignment_id: int):
    not_implemented("Person 1")
