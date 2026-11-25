"""Assignments, student submissions and grades."""
from __future__ import annotations

from ..extensions import db
from ._base import iso, utcnow


class Assignment(db.Model):
    __tablename__ = "assignments"

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    due_at = db.Column(db.DateTime(timezone=True), nullable=False)
    max_points = db.Column(db.Float, nullable=False, default=100)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    course = db.relationship("Course", back_populates="assignments")
    submissions = db.relationship("Submission", back_populates="assignment", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "course_id": self.course_id,
            "title": self.title,
            "description": self.description,
            "due_at": iso(self.due_at),
            "max_points": self.max_points,
            "created_at": iso(self.created_at),
        }


class Submission(db.Model):
    """One submission per student per assignment; re-submitting updates the row."""

    __tablename__ = "submissions"
    __table_args__ = (db.UniqueConstraint("assignment_id", "student_id", name="uq_submission_assignment_student"),)

    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(db.Integer, db.ForeignKey("assignments.id"), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    content = db.Column(db.Text, nullable=False)  # text answer or a link (e.g. GitHub / Drive URL)
    is_late = db.Column(db.Boolean, nullable=False, default=False)
    submitted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    assignment = db.relationship("Assignment", back_populates="submissions")
    student = db.relationship("User")
    grade = db.relationship("Grade", back_populates="submission", uselist=False, cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "assignment_id": self.assignment_id,
            "student_id": self.student_id,
            "content": self.content,
            "is_late": self.is_late,
            "submitted_at": iso(self.submitted_at),
            "grade": self.grade.to_dict() if self.grade else None,
        }


class Grade(db.Model):
    __tablename__ = "grades"

    id = db.Column(db.Integer, primary_key=True)
    submission_id = db.Column(db.Integer, db.ForeignKey("submissions.id"), nullable=False, unique=True)
    points = db.Column(db.Float, nullable=False)
    feedback = db.Column(db.Text, nullable=True)
    graded_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    graded_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    submission = db.relationship("Submission", back_populates="grade")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "submission_id": self.submission_id,
            "assignment_id": self.submission.assignment_id if self.submission else None,
            "student_id": self.submission.student_id if self.submission else None,
            "points": self.points,
            "feedback": self.feedback,
            "graded_by": self.graded_by,
            "graded_at": iso(self.graded_at),
        }
