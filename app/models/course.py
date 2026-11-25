"""Courses (one row per course *section* per term), enrollments, announcements, reading lists."""
from __future__ import annotations

from ..extensions import db
from ._base import iso, utcnow

# Boğaziçi letter grades.
LETTER_GRADES = ("AA", "BA", "BB", "CB", "CC", "DC", "DD", "FF", "F", "P", "W")


class Course(db.Model):
    """A course section in a term, e.g. CMPE 322 / 2026-Fall / section 1."""

    __tablename__ = "courses"
    __table_args__ = (db.UniqueConstraint("code", "term", "section", name="uq_course_code_term_section"),)

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(16), nullable=False, index=True)      # "CMPE 322"
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    credits = db.Column(db.Integer, nullable=False, default=3)
    term = db.Column(db.String(16), nullable=False, index=True)      # "2026-Fall"
    section = db.Column(db.Integer, nullable=False, default=1)
    instructor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    instructor = db.relationship("User", backref="taught_courses")
    enrollments = db.relationship("Enrollment", back_populates="course", cascade="all, delete-orphan")
    assignments = db.relationship("Assignment", back_populates="course", cascade="all, delete-orphan")
    announcements = db.relationship("Announcement", back_populates="course", cascade="all, delete-orphan")
    reading_items = db.relationship("ReadingItem", back_populates="course", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.code,
            "title": self.title,
            "description": self.description,
            "credits": self.credits,
            "term": self.term,
            "section": self.section,
            "instructor": {"id": self.instructor.id, "full_name": self.instructor.full_name}
            if self.instructor else None,
            "created_at": iso(self.created_at),
        }


class Enrollment(db.Model):
    __tablename__ = "enrollments"
    __table_args__ = (db.UniqueConstraint("user_id", "course_id", name="uq_enrollment_user_course"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False, index=True)
    letter_grade = db.Column(db.String(2), nullable=True)  # one of LETTER_GRADES, set at term end
    enrolled_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    user = db.relationship("User", backref="enrollments")
    course = db.relationship("Course", back_populates="enrollments")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "user": {
                "id": self.user.id,
                "full_name": self.user.full_name,
                "email": self.user.email,
                "student_no": self.user.student_no,
            } if self.user else None,
            "course_id": self.course_id,
            "letter_grade": self.letter_grade,
            "enrolled_at": iso(self.enrolled_at),
        }


class Announcement(db.Model):
    __tablename__ = "announcements"

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False, index=True)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    course = db.relationship("Course", back_populates="announcements")
    author = db.relationship("User")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "course_id": self.course_id,
            "author_id": self.author_id,
            "title": self.title,
            "body": self.body,
            "created_at": iso(self.created_at),
        }


class ReadingItem(db.Model):
    """A book on a course reading list; metadata comes from the Open Library API (Person 3)."""

    __tablename__ = "reading_items"
    __table_args__ = (db.UniqueConstraint("course_id", "isbn", name="uq_reading_course_isbn"),)

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False, index=True)
    isbn = db.Column(db.String(13), nullable=False)
    title = db.Column(db.String(300), nullable=True)
    authors = db.Column(db.String(300), nullable=True)
    publish_year = db.Column(db.Integer, nullable=True)
    cover_url = db.Column(db.String(500), nullable=True)
    added_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    course = db.relationship("Course", back_populates="reading_items")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "course_id": self.course_id,
            "isbn": self.isbn,
            "title": self.title,
            "authors": self.authors,
            "publish_year": self.publish_year,
            "cover_url": self.cover_url,
            "added_at": iso(self.added_at),
        }
