"""Pytest fixtures: a fresh in-memory database per test and dev-mode auth headers."""
import pytest

from app import create_app
from app.cli import seed_demo_data
from app.config import TestConfig
from app.extensions import db


@pytest.fixture()
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def seed(app):
    """Demo users/courses. Returns ids: admin, instructor, students[2], courses[2]."""
    return seed_demo_data()


def as_user(user_id: int) -> dict:
    """Headers that authenticate as `user_id` (AUTH_DEV_MODE). Person 2 may add a JWT variant."""
    return {"X-Dev-User-Id": str(user_id)}
