"""Authentication routes with role-based redirection and basic rate limiting."""

import time
from collections import defaultdict
from urllib.parse import urlparse

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.auth import auth_bp
from app.auth.forms import LoginForm, RegistrationForm
from app.extensions import db
from app.models import User
from app.services.auth_decorators import dashboard_url_for_role
from app.services.workflow_service import create_notification, log_activity

# Simple in-memory sliding-window rate limiter for auth endpoints (per IP)
_FAILED_ATTEMPTS: dict[str, list[float]] = defaultdict(list)
MAX_ATTEMPTS = 10
WINDOW_SECONDS = 300


def _is_rate_limited(ip: str) -> bool:
    """Check whether an IP has exceeded login attempts in the current window."""
    now = time.time()
    recent = [t for t in _FAILED_ATTEMPTS[ip] if now - t < WINDOW_SECONDS]
    _FAILED_ATTEMPTS[ip] = recent
    return len(recent) >= MAX_ATTEMPTS


def _record_failure(ip: str) -> None:
    _FAILED_ATTEMPTS[ip].append(time.time())


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Register a new citizen account."""
    if current_user.is_authenticated:
        return redirect(dashboard_url_for_role(current_user.role))

    form = RegistrationForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        if User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "danger")
            return render_template("auth/register.html", form=form)

        user = User(
            full_name=form.full_name.data.strip(),
            email=email,
            phone=form.phone.data.strip(),
            address=form.address.data.strip(),
            role="citizen",
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.flush()

        create_notification(
            user_id=user.id,
            title="Welcome to EcoTrack",
            message="Your citizen account is active. Schedule your first waste pickup anytime!",
            link="/citizen/requests/new",
        )
        log_activity(
            actor_id=user.id,
            action="citizen_registered",
            entity_type="user",
            entity_id=user.id,
            details=f"New citizen registered: {user.email}",
        )
        db.session.commit()

        flash("Account created successfully! Please sign in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate a user and redirect to their role-specific dashboard."""
    if current_user.is_authenticated:
        return redirect(dashboard_url_for_role(current_user.role))

    form = LoginForm()
    if form.validate_on_submit():
        client_ip = request.remote_addr or "unknown"
        if _is_rate_limited(client_ip):
            flash("Too many failed login attempts. Please wait a few minutes.", "danger")
            return render_template("auth/login.html", form=form), 429

        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()

        if user is None or not user.check_password(form.password.data):
            _record_failure(client_ip)
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html", form=form), 401

        if not user.is_active:
            flash("Your account has been deactivated. Contact an administrator.", "danger")
            return render_template("auth/login.html", form=form), 403

        login_user(user, remember=form.remember_me.data)
        _FAILED_ATTEMPTS.pop(client_ip, None)

        next_page = request.args.get("next")
        if next_page and next_page.startswith("/") and not next_page.startswith("//") and "\\" not in next_page and not urlparse(next_page).scheme and not urlparse(next_page).netloc:
            return redirect(next_page)

        flash(f"Welcome back, {user.full_name}!", "success")
        return redirect(dashboard_url_for_role(user.role))

    return render_template("auth/login.html", form=form)


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    """Sign out the current user."""
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("public.index"))
