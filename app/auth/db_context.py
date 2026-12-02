"""Tell PostgreSQL which user the app is acting for (owner: Person 2).

The Row-Level Security policies in db/policies.sql read the setting
``app.user_id`` to decide who may write to `submissions` and `grades`.
This module sets it:

    * `set_db_user(user_id)` is called by @login_required right after the user
      is authenticated. It stores the id on `flask.g` and applies it to the
      transaction that is already open (the one that loaded the user).
    * An SQLAlchemy ``after_begin`` listener re-applies it at the start of every
      later transaction in the same request (routes commit, then keep reading).

The value is set with ``set_config(..., is_local => true)``, so it only lives
until the end of the transaction and can never leak to another request through
the connection pool. Without an authenticated user nothing is set and the
policies refuse every write to those tables.

On SQLite (local development and tests) this is a no-op.
"""
from __future__ import annotations

from typing import Optional

from flask import g, has_app_context
from sqlalchemy import event, text
from sqlalchemy.orm import Session

from ..extensions import db

_SET_USER_SQL = text("SELECT set_config('app.user_id', :user_id, true)")


def _is_postgres(bind) -> bool:
    return bind.dialect.name == "postgresql"


def _current_db_user_id() -> Optional[int]:
    """User id stored by `set_db_user` for this request (None outside a request)."""
    return g.get("db_user_id") if has_app_context() else None


def set_db_user(user_id: int) -> None:
    """Mark `user_id` as the acting user for this request's database transactions."""
    g.db_user_id = user_id
    session = db.session()   # the real Session behind the scoped_session proxy
    if _is_postgres(session.get_bind()) and session.in_transaction():
        session.execute(_SET_USER_SQL, {"user_id": str(user_id)})


@event.listens_for(Session, "after_begin")
def _apply_db_user(session, transaction, connection) -> None:
    """At the start of each transaction, pass the acting user's id to PostgreSQL."""
    if not _is_postgres(connection):
        return
    user_id = _current_db_user_id()
    if user_id is not None:
        connection.execute(_SET_USER_SQL, {"user_id": str(user_id)})
