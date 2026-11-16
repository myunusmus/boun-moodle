"""Authentication & authorization (owner: Person 2).

Public interface used by the rest of the code base - keep these names stable:

    from app.auth import login_required, role_required, current_user, ensure_course_manager
"""
from .decorators import current_user, ensure_course_manager, login_required, role_required

__all__ = ["current_user", "ensure_course_manager", "login_required", "role_required"]
