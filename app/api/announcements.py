"""Announcements (owner: Person 1).

    GET    /api/v1/courses/<cid>/announcements   200  enrolled students + course manager
    POST   /api/v1/courses/<cid>/announcements   201  course manager; body {title, body}
    DELETE /api/v1/announcements/<id>            204  course manager
"""
from flask import Blueprint

from ..auth import login_required, role_required
from ..errors import not_implemented

bp = Blueprint("announcements", __name__)


@bp.get("/courses/<int:course_id>/announcements")
@login_required
def list_announcements(course_id: int):
    not_implemented("Person 1")


@bp.post("/courses/<int:course_id>/announcements")
@role_required("instructor", "admin")
def create_announcement(course_id: int):
    not_implemented("Person 1")


@bp.delete("/announcements/<int:announcement_id>")
@role_required("instructor", "admin")
def delete_announcement(announcement_id: int):
    not_implemented("Person 1")
