"""Course reading lists filled from the Open Library API (owner: Person 3).

    GET    /api/v1/courses/<cid>/reading-list            200  anyone logged in
    POST   /api/v1/courses/<cid>/reading-list            201  course manager; body {"isbn": "9780134685991"}
           -> app.services.openlibrary.fetch_book(isbn) fills title/authors/cover
           400 invalid ISBN (10 or 13 digits) | 404 ISBN unknown to Open Library
           409 already on the list | 502 Open Library down
    DELETE /api/v1/courses/<cid>/reading-list/<item_id>  204  course manager

The list itself is stored locally (`ReadingItem`); only the book metadata comes
from Open Library, and only when an item is added. Listing an existing reading
list never calls the external service, so an Open Library outage cannot take
down course reading.
"""
from __future__ import annotations

import re

from flask import Blueprint, jsonify, url_for
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..auth import ensure_course_manager, login_required, role_required
from ..errors import APIError
from ..extensions import db
from ..models import Course, ReadingItem
from ..services.openlibrary import fetch_book
from ..utils import json_body, paginate, require_fields

bp = Blueprint("reading_list", __name__)

# ISBN-10 or ISBN-13; spaces and hyphens are separators, not part of the number.
_SEPARATORS = re.compile(r"[\s-]+")
_ISBN_RE = re.compile(r"^\d{9}[\dXx]$|^\d{13}$")


def _normalize_isbn(raw) -> str:
    """Return a bare ISBN-10/13 (separators removed), or raise 400."""
    if not isinstance(raw, str):
        raise APIError(400, "'isbn' must be a string")
    isbn = _SEPARATORS.sub("", raw)
    if not _ISBN_RE.match(isbn):
        raise APIError(400, "'isbn' must be a 10- or 13-digit ISBN", {"isbn": raw})
    return isbn.upper()


@bp.get("/courses/<int:course_id>/reading-list")
@login_required
def list_reading(course_id: int):
    """List the books on a course reading list (paginated)."""
    db.get_or_404(Course, course_id, description="Course not found")
    query = (
        select(ReadingItem)
        .where(ReadingItem.course_id == course_id)
        .order_by(ReadingItem.added_at, ReadingItem.id)
    )
    return jsonify(paginate(query)), 200


@bp.post("/courses/<int:course_id>/reading-list")
@role_required("instructor", "admin")
def add_reading(course_id: int):
    """Add a book by ISBN; metadata is fetched from Open Library."""
    course = db.get_or_404(Course, course_id, description="Course not found")
    ensure_course_manager(course)

    data = json_body()
    require_fields(data, ("isbn",))
    isbn = _normalize_isbn(data["isbn"])

    book = fetch_book(isbn)
    if book is None:
        raise APIError(404, "ISBN not found in Open Library", {"isbn": isbn})

    item = ReadingItem(course_id=course.id, **book)
    db.session.add(item)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise APIError(409, "This ISBN is already on the course reading list", {"isbn": isbn})

    response = jsonify(item.to_dict())
    response.status_code = 201
    response.headers["Location"] = url_for(
        "api.reading_list.list_reading", course_id=course.id
    )
    return response


@bp.delete("/courses/<int:course_id>/reading-list/<int:item_id>")
@role_required("instructor", "admin")
def delete_reading(course_id: int, item_id: int):
    """Remove a book from the reading list."""
    course = db.get_or_404(Course, course_id, description="Course not found")
    ensure_course_manager(course)

    item = db.get_or_404(ReadingItem, item_id, description="Reading list item not found")
    if item.course_id != course.id:
        raise APIError(404, "Reading list item not found")

    db.session.delete(item)
    db.session.commit()
    return "", 204
