"""Grades (owner: Person 1).

    PUT /api/v1/submissions/<sid>/grade   201 (created) | 200 (updated)
        course manager; body {"points": 85, "feedback": "..."}
        400 if points is not a number or points < 0 or > max_points | 403 | 404
    GET /api/v1/courses/<cid>/grades      200  paginated; course manager: every student's grades;
                                               enrolled student: only their own; else 403
"""
from __future__ import annotations

from flask import Blueprint, jsonify, url_for
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..auth import current_user, ensure_course_manager, login_required, role_required
from ..errors import APIError
from ..extensions import db
from ..models import Assignment, Course, Grade, Submission
from ..models._base import utcnow
from ..utils import json_body, paginate, require_fields
from ._access import is_course_manager, is_enrolled
from ._validation import finite_number, text_field

bp = Blueprint("grades", __name__)


@bp.put("/submissions/<int:submission_id>/grade")
@role_required("instructor", "admin")
def grade_submission(submission_id: int):
    """Create or replace the grade of a submission (course manager only)."""
    submission = db.get_or_404(Submission, submission_id, description="Submission not found")
    assignment = submission.assignment
    ensure_course_manager(assignment.course)

    data = json_body()
    require_fields(data, ("points",))
    points = finite_number(data["points"], "points")
    if not 0 <= points <= assignment.max_points:
        raise APIError(400, f"'points' must be between 0 and {assignment.max_points:g}")
    feedback = text_field(data, "feedback", required=False) or None

    grade = submission.grade
    created = grade is None
    if created:
        grade = Grade(submission_id=submission.id)
        db.session.add(grade)
    grade.points = points
    grade.feedback = feedback
    grade.graded_by = current_user().id
    grade.graded_at = utcnow()
    try:
        db.session.commit()
    except IntegrityError:          # another request graded it at the same moment
        db.session.rollback()
        raise APIError(409, "This submission was graded concurrently, please retry")

    response = jsonify(grade.to_dict())
    response.status_code = 201 if created else 200
    if created:
        response.headers["Location"] = url_for("api.submissions.get_submission", submission_id=submission.id)
    return response


@bp.get("/courses/<int:course_id>/grades")
@login_required
def course_grades(course_id: int):
    """Grade book of a course: all grades for the manager, own grades for an enrolled student."""
    course = db.get_or_404(Course, course_id, description="Course not found")
    user = current_user()
    query = (
        select(Grade)
        .join(Submission, Grade.submission_id == Submission.id)
        .join(Assignment, Submission.assignment_id == Assignment.id)
        .where(Assignment.course_id == course.id)
        .order_by(Assignment.due_at, Submission.student_id)
    )
    if not is_course_manager(user, course):
        if not is_enrolled(user, course):
            raise APIError(403, "Only enrolled students and the course instructor can see grades")
        query = query.where(Submission.student_id == user.id)
    return jsonify(paginate(query)), 200
