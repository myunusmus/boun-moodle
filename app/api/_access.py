"""Course-level access checks shared by the Person 1 resources (owner: Person 1).

Role checks ("is this user an instructor?") live in `app.auth`. This module
answers the course-specific questions that enrollments, assignments,
submissions, grades and announcements all need:

    is_enrolled(user, course)       -> bool
    is_course_manager(user, course) -> bool   (course instructor or admin)
    ensure_can_view_course(course)  -> None   raises 403 unless enrolled OR manager

Course times: Boğaziçi is in Türkiye (UTC+3 all year, no DST since 2016), so
datetimes sent without an offset are interpreted as Istanbul time. Every
datetime is stored in UTC.

    to_utc(dt)       aware/naive datetime -> aware UTC datetime
    local_date(dt)   calendar date of `dt` in Istanbul (used for holiday checks)
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select

from ..auth import current_user
from ..errors import APIError
from ..extensions import db
from ..models import Course, Enrollment, User

ISTANBUL = timezone(timedelta(hours=3), "Europe/Istanbul")


def is_enrolled(user: User, course: Course) -> bool:
    """True if `user` has an enrollment row in `course`."""
    stmt = select(Enrollment.id).where(Enrollment.user_id == user.id, Enrollment.course_id == course.id)
    return db.session.scalar(stmt) is not None


def is_course_manager(user: User, course: Course) -> bool:
    """True if `user` is an admin or the instructor of `course` (same rule as ensure_course_manager)."""
    return user.role == "admin" or (user.role == "instructor" and course.instructor_id == user.id)


def ensure_can_view_course(course: Course) -> None:
    """Raise 403 unless the current user is enrolled in `course` or manages it."""
    user = current_user()
    if user is None:
        raise APIError(401, "Authentication required")
    if is_course_manager(user, course) or is_enrolled(user, course):
        return
    raise APIError(403, "Only enrolled students and the course instructor can access this course")


def to_utc(dt: datetime) -> datetime:
    """Convert client input to aware UTC; a naive value is read as Istanbul time.

    For values loaded from the database use `stored_utc()` instead.
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ISTANBUL)
    return dt.astimezone(timezone.utc)


def stored_utc(dt: datetime) -> datetime:
    """Normalise a datetime read from the database (naive on SQLite, aware on Postgres) to aware UTC."""
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def local_date(dt: datetime) -> date:
    """Calendar date of a UTC datetime as seen in Istanbul."""
    return stored_utc(dt).astimezone(ISTANBUL).date()
