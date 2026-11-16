"""SQLAlchemy models. Import everything here so Flask-Migrate sees all tables.

Entity overview (see docs/API.md for the REST view):

    User 1--* Course (as instructor)
    User *--* Course through Enrollment (students; Enrollment.letter_grade = AA..FF)
    Course 1--* Assignment 1--* Submission 1--1 Grade
    Course 1--* Announcement
    Course 1--* ReadingItem (books fetched from the Open Library API)
"""
from .user import ROLES, User
from .course import Announcement, Course, Enrollment, ReadingItem, LETTER_GRADES
from .assignment import Assignment, Grade, Submission

__all__ = [
    "ROLES", "User", "Course", "Enrollment", "Announcement", "ReadingItem",
    "LETTER_GRADES", "Assignment", "Submission", "Grade",
]
