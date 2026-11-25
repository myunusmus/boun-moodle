"""Submissions (owner: Person 1).

    POST /api/v1/assignments/<aid>/submissions   201 (first) | 200 (re-submit updates)
         student enrolled in the course; body {"content": "..."}; is_late = now > due_at
         400 empty content | 403 not enrolled | 404 assignment missing
         409 the submission is already graded (re-submitting would invalidate the grade)
    GET  /api/v1/assignments/<aid>/submissions   200  course manager: all; enrolled student: only own
    GET  /api/v1/submissions/<sid>               200  owner student or course manager, else 403
"""
from __future__ import annotations

from flask import Blueprint, jsonify, url_for
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..auth import current_user, login_required, role_required
from ..errors import APIError
from ..extensions import db
from ..models import Assignment, Submission
from ..models._base import utcnow
from ..utils import json_body, paginate, require_fields
from ._access import is_course_manager, is_enrolled, stored_utc

bp = Blueprint("submissions", __name__)


@bp.post("/assignments/<int:assignment_id>/submissions")
@role_required("student")
def submit(assignment_id: int):
    """Submit (or re-submit) the current student's answer to an assignment."""
    assignment = db.get_or_404(Assignment, assignment_id, description="Assignment not found")
    student = current_user()
    if not is_enrolled(student, assignment.course):
        raise APIError(403, "You are not enrolled in this course")

    data = json_body()
    require_fields(data, ("content",))
    content = data["content"]
    if not isinstance(content, str) or not content.strip():
        raise APIError(400, "'content' must be a non-empty string")

    submission = db.session.scalar(
        select(Submission).where(Submission.assignment_id == assignment.id, Submission.student_id == student.id)
    )
    created = submission is None
    if created:
        submission = Submission(assignment_id=assignment.id, student_id=student.id)
        db.session.add(submission)
    elif submission.grade is not None:
        raise APIError(409, "This submission has already been graded and cannot be changed")

    now = utcnow()
    submission.content = content.strip()
    submission.submitted_at = now
    submission.is_late = now > stored_utc(assignment.due_at)
    try:
        db.session.commit()
    except IntegrityError:          # a parallel first submission won the unique constraint
        db.session.rollback()
        raise APIError(409, "A submission was created concurrently, please retry")

    response = jsonify(submission.to_dict())
    if created:
        response.status_code = 201
        response.headers["Location"] = url_for("api.submissions.get_submission", submission_id=submission.id)
    else:
        response.status_code = 200
    return response


@bp.get("/assignments/<int:assignment_id>/submissions")
@login_required
def list_submissions(assignment_id: int):
    """Course manager: every submission; enrolled student: only their own."""
    assignment = db.get_or_404(Assignment, assignment_id, description="Assignment not found")
    user = current_user()
    query = select(Submission).where(Submission.assignment_id == assignment.id).order_by(Submission.submitted_at)
    if not is_course_manager(user, assignment.course):
        if not is_enrolled(user, assignment.course):
            raise APIError(403, "Only enrolled students and the course instructor can see submissions")
        query = query.where(Submission.student_id == user.id)
    return jsonify(paginate(query)), 200


@bp.get("/submissions/<int:submission_id>")
@login_required
def get_submission(submission_id: int):
    """One submission (with its grade); visible to its author and the course manager."""
    submission = db.get_or_404(Submission, submission_id, description="Submission not found")
    user = current_user()
    if submission.student_id != user.id and not is_course_manager(user, submission.assignment.course):
        raise APIError(403, "You can only view your own submissions")
    return jsonify(submission.to_dict()), 200
