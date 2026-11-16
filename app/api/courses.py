"""Courses resource - REFERENCE IMPLEMENTATION (owner: Person 1).

Copy this file's patterns (validation, status codes, permission checks,
pagination, Location header, IntegrityError -> 409) for the other resources.

    GET    /api/v1/courses              200  public catalogue, filters: term, dept, instructor_id
    POST   /api/v1/courses              201  instructor/admin
    GET    /api/v1/courses/<id>         200 | 404
    PATCH  /api/v1/courses/<id>         200 | 400 | 403 | 404 | 409
    DELETE /api/v1/courses/<id>         204 | 403 | 404
"""
from __future__ import annotations

import re

from flask import Blueprint, jsonify, request, url_for
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..auth import current_user, ensure_course_manager, role_required
from ..errors import APIError
from ..extensions import db
from ..models import Course, User
from ..utils import json_body, paginate, require_fields

bp = Blueprint("courses", __name__)

CODE_RE = re.compile(r"^([A-Z]{2,4})\s*(\d{3}[A-Z]?)$")     # CMPE 322, DSAI523, HIST105A
TERM_RE = re.compile(r"^\d{4}-(Fall|Spring|Summer)$")       # 2026-Fall

UPDATABLE = ("code", "title", "description", "credits", "term", "section")


def _normalize_code(raw) -> str:
    m = CODE_RE.match(str(raw).strip().upper())
    if not m:
        raise APIError(400, "Invalid course code, expected e.g. 'CMPE 322'")
    return f"{m.group(1)} {m.group(2)}"


def _validate_and_apply(course: Course, data: dict) -> None:
    """Validate fields present in `data` and copy them onto `course`."""
    if "code" in data:
        course.code = _normalize_code(data["code"])
    if "title" in data:
        if not str(data["title"]).strip():
            raise APIError(400, "'title' must not be empty")
        course.title = str(data["title"]).strip()
    if "description" in data:
        course.description = data["description"]
    if "term" in data:
        if not TERM_RE.match(str(data["term"])):
            raise APIError(400, "Invalid term, expected e.g. '2026-Fall'")
        course.term = data["term"]
    for int_field in ("credits", "section"):
        if int_field in data:
            value = data[int_field]
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise APIError(400, f"'{int_field}' must be a non-negative integer")
            setattr(course, int_field, value)


def _commit_or_conflict() -> None:
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise APIError(409, "A course with this code, term and section already exists")


@bp.get("/courses")
def list_courses():
    """List courses. Query params: term, dept (e.g. CMPE), instructor_id, page, per_page."""
    query = select(Course).order_by(Course.term.desc(), Course.code, Course.section)
    if term := request.args.get("term"):
        query = query.where(Course.term == term)
    if dept := request.args.get("dept"):
        query = query.where(Course.code.startswith(dept.strip().upper() + " "))
    if (instructor_id := request.args.get("instructor_id", type=int)) is not None:
        query = query.where(Course.instructor_id == instructor_id)
    return jsonify(paginate(query)), 200


@bp.post("/courses")
@role_required("instructor", "admin")
def create_course():
    """Create a course section. Instructors become its instructor; admins may pass instructor_id."""
    data = json_body()
    require_fields(data, ("code", "title", "term"))

    user = current_user()
    instructor_id = user.id
    if user.role == "admin" and data.get("instructor_id") is not None:
        instructor = db.session.get(User, data["instructor_id"])
        if instructor is None or instructor.role != "instructor":
            raise APIError(400, "'instructor_id' must reference an instructor")
        instructor_id = instructor.id

    course = Course(instructor_id=instructor_id)
    _validate_and_apply(course, data)
    db.session.add(course)
    _commit_or_conflict()

    response = jsonify(course.to_dict())
    response.status_code = 201
    response.headers["Location"] = url_for("api.courses.get_course", course_id=course.id)
    return response


@bp.get("/courses/<int:course_id>")
def get_course(course_id: int):
    course = db.get_or_404(Course, course_id, description="Course not found")
    return jsonify(course.to_dict()), 200


@bp.patch("/courses/<int:course_id>")
@role_required("instructor", "admin")
def update_course(course_id: int):
    course = db.get_or_404(Course, course_id, description="Course not found")
    ensure_course_manager(course)
    data = json_body()
    unknown = sorted(set(data) - set(UPDATABLE))
    if unknown:
        raise APIError(400, "Unknown or read-only fields", {"fields": unknown})
    _validate_and_apply(course, data)
    _commit_or_conflict()
    return jsonify(course.to_dict()), 200


@bp.delete("/courses/<int:course_id>")
@role_required("instructor", "admin")
def delete_course(course_id: int):
    course = db.get_or_404(Course, course_id, description="Course not found")
    ensure_course_manager(course)
    db.session.delete(course)
    db.session.commit()
    return "", 204
