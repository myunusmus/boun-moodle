"""Course reading lists filled from the Open Library API (owner: Person 3).

    GET    /api/v1/courses/<cid>/reading-list            200  anyone logged in
    POST   /api/v1/courses/<cid>/reading-list            201  course manager; body {"isbn": "9780134685991"}
           -> app.services.openlibrary.fetch_book(isbn) fills title/authors/cover
           400 invalid ISBN (10 or 13 digits) | 404 ISBN unknown to Open Library
           409 already on the list | 502 Open Library down
    DELETE /api/v1/courses/<cid>/reading-list/<item_id>  204  course manager
"""
from flask import Blueprint

from ..auth import login_required, role_required
from ..errors import not_implemented

bp = Blueprint("reading_list", __name__)


@bp.get("/courses/<int:course_id>/reading-list")
@login_required
def list_reading(course_id: int):
    not_implemented("Person 3")


@bp.post("/courses/<int:course_id>/reading-list")
@role_required("instructor", "admin")
def add_reading(course_id: int):
    not_implemented("Person 3")


@bp.delete("/courses/<int:course_id>/reading-list/<int:item_id>")
@role_required("instructor", "admin")
def delete_reading(course_id: int, item_id: int):
    not_implemented("Person 3")
