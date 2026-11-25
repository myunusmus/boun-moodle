"""Announcements (owner: Person 1).

    GET    /api/v1/courses/<cid>/announcements   200  enrolled students + course manager, newest first
    POST   /api/v1/courses/<cid>/announcements   201  course manager; body {title, body}
    GET    /api/v1/announcements/<id>            200  enrolled students + course manager
    DELETE /api/v1/announcements/<id>            204  course manager
"""
from __future__ import annotations

from flask import Blueprint, jsonify, url_for
from sqlalchemy import select

from ..auth import current_user, ensure_course_manager, login_required, role_required
from ..errors import APIError
from ..extensions import db
from ..models import Announcement, Course
from ..utils import json_body, paginate, require_fields
from ._access import ensure_can_view_course

bp = Blueprint("announcements", __name__)


@bp.get("/courses/<int:course_id>/announcements")
@login_required
def list_announcements(course_id: int):
    """Paginated announcements of a course, newest first."""
    course = db.get_or_404(Course, course_id, description="Course not found")
    ensure_can_view_course(course)
    query = (
        select(Announcement)
        .where(Announcement.course_id == course.id)
        .order_by(Announcement.created_at.desc(), Announcement.id.desc())
    )
    return jsonify(paginate(query)), 200


@bp.post("/courses/<int:course_id>/announcements")
@role_required("instructor", "admin")
def create_announcement(course_id: int):
    """Post an announcement to a course (course manager only)."""
    course = db.get_or_404(Course, course_id, description="Course not found")
    ensure_course_manager(course)
    data = json_body()
    require_fields(data, ("title", "body"))
    for field in ("title", "body"):
        if not isinstance(data[field], str) or not data[field].strip():
            raise APIError(400, f"'{field}' must be a non-empty string")

    announcement = Announcement(
        course_id=course.id,
        author_id=current_user().id,
        title=data["title"].strip(),
        body=data["body"].strip(),
    )
    db.session.add(announcement)
    db.session.commit()

    response = jsonify(announcement.to_dict())
    response.status_code = 201
    response.headers["Location"] = url_for("api.announcements.get_announcement", announcement_id=announcement.id)
    return response


@bp.get("/announcements/<int:announcement_id>")
@login_required
def get_announcement(announcement_id: int):
    """One announcement; visible to enrolled students and the course manager."""
    announcement = db.get_or_404(Announcement, announcement_id, description="Announcement not found")
    ensure_can_view_course(announcement.course)
    return jsonify(announcement.to_dict()), 200


@bp.delete("/announcements/<int:announcement_id>")
@role_required("instructor", "admin")
def delete_announcement(announcement_id: int):
    """Delete an announcement (course manager only)."""
    announcement = db.get_or_404(Announcement, announcement_id, description="Announcement not found")
    ensure_course_manager(announcement.course)
    db.session.delete(announcement)
    db.session.commit()
    return "", 204
