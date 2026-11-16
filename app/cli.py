"""Flask CLI commands:

    flask --app wsgi init-db   create all tables (quick local start; use migrations for Cloud SQL)
    flask --app wsgi seed      insert demo users and courses
"""
from __future__ import annotations

import click
from flask import Flask

from .extensions import db


def seed_demo_data() -> dict:
    """Insert demo data and return the created objects' ids. Idempotent-ish: skips if users exist."""
    from .models import Course, Enrollment, User

    if db.session.query(User).first():
        return {}

    admin = User(email="admin@bogazici.edu.tr", full_name="Demo Admin", role="admin")
    hoca = User(email="ayse.yilmaz@bogazici.edu.tr", full_name="Dr. Ayşe Yılmaz", role="instructor")
    s1 = User(email="ali.kaya@std.bogazici.edu.tr", full_name="Ali Kaya", role="student", student_no="2022400001")
    s2 = User(email="zeynep.demir@std.bogazici.edu.tr", full_name="Zeynep Demir", role="student", student_no="2022400002")
    for u in (admin, hoca, s1, s2):
        u.set_password("demo1234")
    db.session.add_all([admin, hoca, s1, s2])
    db.session.flush()

    c1 = Course(code="CMPE 322", title="Operating Systems", term="2026-Fall", section=1, credits=4, instructor_id=hoca.id)
    c2 = Course(code="DSAI 523", title="Cloud Computing and Distributed Systems", term="2026-Fall", section=1, credits=3, instructor_id=hoca.id)
    db.session.add_all([c1, c2])
    db.session.flush()
    db.session.add_all([Enrollment(user_id=s1.id, course_id=c1.id), Enrollment(user_id=s2.id, course_id=c2.id)])
    db.session.commit()
    return {"admin": admin.id, "instructor": hoca.id, "students": [s1.id, s2.id], "courses": [c1.id, c2.id]}


def register_cli(app: Flask) -> None:
    @app.cli.command("init-db")
    def init_db():
        db.create_all()
        click.echo("Tables created.")

    @app.cli.command("seed")
    def seed():
        ids = seed_demo_data()
        click.echo(f"Seeded: {ids}" if ids else "Database already has users - skipped.")
