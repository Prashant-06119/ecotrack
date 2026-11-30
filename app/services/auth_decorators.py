"""Role-based access control decorators and helpers."""

from functools import wraps
from flask import abort, redirect, url_for
from flask_login import current_user, login_required


def role_required(*allowed_roles: str):
    """Restrict route access to authenticated users with an allowed role."""

    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapped_view(*args, **kwargs):
            if not current_user.is_active:
                abort(403)
            if current_user.role not in allowed_roles:
                abort(403)
            return view_func(*args, **kwargs)

        return wrapped_view

    return decorator


def dashboard_url_for_role(role: str) -> str:
    """Return the landing dashboard URL for a given user role."""
    mapping = {
        "admin": "admin.dashboard",
        "staff": "staff.dashboard",
        "citizen": "citizen.dashboard",
    }
    return url_for(mapping.get(role, "public.index"))
