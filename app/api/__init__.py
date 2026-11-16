"""Versioned REST API: every resource lives under /api/v1.

Ownership:
    courses.py, enrollments.py, assignments.py, submissions.py,
    grades.py, announcements.py         -> Person 1
    ../auth/routes.py                   -> Person 2
    calendar.py, reading_list.py        -> Person 3
"""
from flask import Blueprint

from ..auth.routes import bp as auth_bp
from . import announcements, assignments, calendar, courses, enrollments, grades, reading_list, submissions

api_bp = Blueprint("api", __name__, url_prefix="/api/v1")

for module in (courses, enrollments, assignments, submissions, grades, announcements, calendar, reading_list):
    api_bp.register_blueprint(module.bp)
api_bp.register_blueprint(auth_bp)
