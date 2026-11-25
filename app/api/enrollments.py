"""Enrollments (owner: Person 1). Follows the patterns in courses.py.

    POST   /api/v1/courses/<cid>/enrollments          201 | 400 | 403 | 404 | 409
        student: enrols themself (body optional, may not name another user)
        admin:   body {"user_id": ...} - must reference a student
        instructor: 403 (instructors teach courses, they do not enrol)
    GET    /api/v1/courses/<cid>/enrollments          200  course manager only -> paginated list
    DELETE /api/v1/courses/<cid>/enrollments/<uid>    204  the student themself or the course manager
    PUT    /api/v1/courses/<cid>/enrollments/<uid>/letter-grade
                                                      200  course manager; body {"letter_grade": "BA"}
                                                           400 if not in models.LETTER_GRADES
                                                           (null clears the grade)
    GET    /api/v1/users/me/courses                   200  paginated courses of the current user:
                                                           student -> enrolled courses,
                                                           instructor -> courses they teach,
                                                           admin -> every course
"""
from __future__ import annotations

from flask import Blueprint, jsonify, request, url_for
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..auth import current_user, ensure_course_manager, login_required, role_required
from ..errors import APIError
from ..extensions import db
from ..models import LETTER_GRADES, Course, Enrollment, User
from ..utils import json_body, paginate, require_fields
from ._access import is_course_manager

bp = Blueprint("enrollments", __name__)


def _get_enrollment_or_404(course_id: int, user_id: int) -> Enrollment:
    """Return the enrollment of `user_id` in `course_id` or raise 404."""
    enrollment = db.session.scalar(
        select(Enrollment).where(Enrollment.course_id == course_id, Enrollment.user_id == user_id)
    )
    if enrollment is None:
        raise APIError(404, "Enrollment not found")
    return enrollment


def _resolve_target_student(user: User) -> User:
    """Decide who is being enrolled: students enrol themselves, admins pass user_id."""
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        raise APIError(400, "Request body must be a JSON object")

    if user.role == "student":
        if data.get("user_id") not in (None, user.id):
            raise APIError(403, "Students can only enrol themselves")
        return user

    if user.role == "admin":
        require_fields(data, ("user_id",))
        target_id = data["user_id"]
        if not isinstance(target_id, int) or isinstance(target_id, bool):
            raise APIError(400, "'user_id' must be an integer")
        target = db.get_or_404(User, target_id, description="User not found")
        if target.role != "student":
            raise APIError(400, "Only students can be enrolled in a course")
        return target

    raise APIError(403, "Instructors cannot enrol in courses")


@bp.post("/courses/<int:course_id>/enrollments")
@login_required
def enroll(course_id: int):
    """Enrol a student in a course (self-enrolment for students, any student for admins)."""
    course = db.get_or_404(Course, course_id, description="Course not found")
    student = _resolve_target_student(current_user())

    enrollment = Enrollment(user_id=student.id, course_id=course.id)
    db.session.add(enrollment)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise APIError(409, "The student is already enrolled in this course")

    response = jsonify(enrollment.to_dict())
    response.status_code = 201
    response.headers["Location"] = url_for("api.enrollments.list_enrollments", course_id=course.id)
    return response


@bp.get("/courses/<int:course_id>/enrollments")
@role_required("instructor", "admin")
def list_enrollments(course_id: int):
    """Paginated class list of a course (course manager only)."""
    course = db.get_or_404(Course, course_id, description="Course not found")
    ensure_course_manager(course)
    query = (
        select(Enrollment)
        .join(User, Enrollment.user_id == User.id)
        .where(Enrollment.course_id == course.id)
        .order_by(User.full_name)
    )
    return jsonify(paginate(query)), 200


@bp.delete("/courses/<int:course_id>/enrollments/<int:user_id>")
@login_required
def unenroll(course_id: int, user_id: int):
    """Remove a student from a course: the student themself or the course manager."""
    course = db.get_or_404(Course, course_id, description="Course not found")
    user = current_user()
    if user.id != user_id and not is_course_manager(user, course):
        raise APIError(403, "You can only unenrol yourself")
    enrollment = _get_enrollment_or_404(course.id, user_id)
    db.session.delete(enrollment)
    db.session.commit()
    return "", 204


@bp.put("/courses/<int:course_id>/enrollments/<int:user_id>/letter-grade")
@role_required("instructor", "admin")
def set_letter_grade(course_id: int, user_id: int):
    """Set (or clear with null) the end-of-term letter grade of an enrolled student."""
    course = db.get_or_404(Course, course_id, description="Course not found")
    ensure_course_manager(course)
    data = json_body()
    if "letter_grade" not in data:
        raise APIError(400, "Missing required fields", {"missing": ["letter_grade"]})

    grade = data["letter_grade"]
    if grade is not None:
        grade = str(grade).strip().upper()
        if grade not in LETTER_GRADES:
            raise APIError(400, "Invalid letter grade", {"allowed": list(LETTER_GRADES)})

    enrollment = _get_enrollment_or_404(course.id, user_id)
    enrollment.letter_grade = grade
    db.session.commit()
    return jsonify(enrollment.to_dict()), 200


@bp.get("/users/me/courses")
@login_required
def my_courses():
    """Courses of the current user: enrolled (student), taught (instructor) or all (admin)."""
    user = current_user()
    query = select(Course).order_by(Course.term.desc(), Course.code, Course.section)
    if user.role == "student":
        query = query.join(Enrollment, Enrollment.course_id == Course.id).where(Enrollment.user_id == user.id)
    elif user.role == "instructor":
        query = query.where(Course.instructor_id == user.id)
    # admin: every course (admins manage all of them)
    return jsonify(paginate(query)), 200
