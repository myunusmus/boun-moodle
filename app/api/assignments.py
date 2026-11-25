"""Assignments (owner: Person 1).

    GET    /api/v1/courses/<cid>/assignments   200  enrolled students + course manager (ordered by due date)
    POST   /api/v1/courses/<cid>/assignments   201  course manager; body {title, due_at (ISO-8601), description?, max_points?}
    GET    /api/v1/assignments/<aid>           200 | 403 | 404
    PATCH  /api/v1/assignments/<aid>           200  course manager
    DELETE /api/v1/assignments/<aid>           204  course manager

`due_at` without a UTC offset is read as Istanbul time (UTC+3) and stored in UTC.

External-service integration (with Person 3): on POST, and on PATCH when
`due_at` changes, call `app.services.holidays.holiday_on(<due date in Istanbul>)`.
The response always carries a `"warnings"` list:
  * the due date is a Turkish public holiday ->
        ["Due date falls on a public holiday: <local_name>"]
  * Nager.Date is down (ExternalServiceError) -> the assignment is still saved,
        ["Holiday check unavailable"] - an outage must not block teaching.
"""
from __future__ import annotations

from typing import List

from flask import Blueprint, current_app, jsonify, url_for
from sqlalchemy import select

from ..auth import ensure_course_manager, login_required, role_required
from ..errors import APIError, ExternalServiceError
from ..extensions import db
from ..models import Assignment, Course
from ..services import holidays
from ..utils import json_body, paginate, parse_datetime, require_fields
from ._access import ensure_can_view_course, local_date, to_utc

bp = Blueprint("assignments", __name__)

UPDATABLE = ("title", "description", "due_at", "max_points")


def _validate_and_apply(assignment: Assignment, data: dict) -> None:
    """Validate fields present in `data` and copy them onto `assignment`."""
    if "title" in data:
        title = str(data["title"] or "").strip()
        if not title:
            raise APIError(400, "'title' must not be empty")
        assignment.title = title
    if "description" in data:
        assignment.description = data["description"]
    if "due_at" in data:
        if not isinstance(data["due_at"], str):
            raise APIError(400, "'due_at' must be an ISO-8601 datetime")
        assignment.due_at = to_utc(parse_datetime(data["due_at"], "due_at"))
    if "max_points" in data:
        value = data["max_points"]
        if not isinstance(value, (int, float)) or isinstance(value, bool) or value <= 0:
            raise APIError(400, "'max_points' must be a positive number")
        assignment.max_points = float(value)


def holiday_warnings(assignment: Assignment) -> List[str]:
    """Check the due date against Turkish public holidays (Nager.Date) and return warnings."""
    try:
        holiday = holidays.holiday_on(local_date(assignment.due_at))
    except ExternalServiceError:
        current_app.logger.warning("Holiday check skipped for assignment %s", assignment.id)
        return ["Holiday check unavailable"]
    if holiday:
        name = holiday.get("local_name") or holiday.get("name")
        return [f"Due date falls on a public holiday: {name}"]
    return []


def _get_managed_assignment(assignment_id: int) -> Assignment:
    """Load an assignment (404) and require the current user to manage its course (403)."""
    assignment = db.get_or_404(Assignment, assignment_id, description="Assignment not found")
    ensure_course_manager(assignment.course)
    return assignment


@bp.get("/courses/<int:course_id>/assignments")
@login_required
def list_assignments(course_id: int):
    """Paginated assignments of a course, soonest due first."""
    course = db.get_or_404(Course, course_id, description="Course not found")
    ensure_can_view_course(course)
    query = select(Assignment).where(Assignment.course_id == course.id).order_by(Assignment.due_at, Assignment.id)
    return jsonify(paginate(query)), 200


@bp.post("/courses/<int:course_id>/assignments")
@role_required("instructor", "admin")
def create_assignment(course_id: int):
    """Create an assignment; warns (but still saves) if it is due on a public holiday."""
    course = db.get_or_404(Course, course_id, description="Course not found")
    ensure_course_manager(course)
    data = json_body()
    require_fields(data, ("title", "due_at"))

    assignment = Assignment(course_id=course.id)
    _validate_and_apply(assignment, data)
    db.session.add(assignment)
    db.session.commit()

    response = jsonify({**assignment.to_dict(), "warnings": holiday_warnings(assignment)})
    response.status_code = 201
    response.headers["Location"] = url_for("api.assignments.get_assignment", assignment_id=assignment.id)
    return response


@bp.get("/assignments/<int:assignment_id>")
@login_required
def get_assignment(assignment_id: int):
    """One assignment; visible to enrolled students and the course manager."""
    assignment = db.get_or_404(Assignment, assignment_id, description="Assignment not found")
    ensure_can_view_course(assignment.course)
    return jsonify(assignment.to_dict()), 200


@bp.patch("/assignments/<int:assignment_id>")
@role_required("instructor", "admin")
def update_assignment(assignment_id: int):
    """Partially update an assignment; re-checks holidays only when due_at changes."""
    assignment = _get_managed_assignment(assignment_id)
    data = json_body()
    unknown = sorted(set(data) - set(UPDATABLE))
    if unknown:
        raise APIError(400, "Unknown or read-only fields", {"fields": unknown})
    _validate_and_apply(assignment, data)
    db.session.commit()

    warnings = holiday_warnings(assignment) if "due_at" in data else []
    return jsonify({**assignment.to_dict(), "warnings": warnings}), 200


@bp.delete("/assignments/<int:assignment_id>")
@role_required("instructor", "admin")
def delete_assignment(assignment_id: int):
    """Delete an assignment together with its submissions and grades."""
    assignment = _get_managed_assignment(assignment_id)
    db.session.delete(assignment)
    db.session.commit()
    return "", 204
