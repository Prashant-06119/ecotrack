"""Citizen panel routes: dashboard, waste requests, tracking, complaints, eco-points, profile."""

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import func, or_

from app.citizen import citizen_bp
from app.citizen.forms import ComplaintForm, PasswordChangeForm, ProfileUpdateForm, WasteRequestForm
from app.extensions import db
from app.models.waste_request import category_values, canonical_category
from app.models import (
    ActivityLog,
    Complaint,
    EcoPoint,
    Notification,
    REQUEST_STATUSES,
    User,
    WASTE_CATEGORIES,
    WasteRequest,
)
from app.services.auth_decorators import role_required
from app.services.workflow_service import (
    create_notification,
    create_waste_request,
    generate_qr_data_uri,
    log_activity,
    update_request_status,
)


@citizen_bp.route("/dashboard", methods=["GET"])
@role_required("citizen")
def dashboard():
    """Render citizen overview dashboard with live metrics and recent activity."""
    total_requests = WasteRequest.query.filter_by(citizen_id=current_user.id).count()
    pending_requests = WasteRequest.query.filter_by(
        citizen_id=current_user.id, status="pending"
    ).count()
    completed_collections = WasteRequest.query.filter_by(
        citizen_id=current_user.id, status="completed"
    ).count()
    active_complaints = Complaint.query.filter(
        Complaint.citizen_id == current_user.id,
        Complaint.status.in_(["open", "in_review", "under_review"]),
    ).count()

    recent_requests = (
        WasteRequest.query.filter_by(citizen_id=current_user.id)
        .order_by(WasteRequest.created_at.desc())
        .limit(5)
        .all()
    )
    unread_notifications = (
        Notification.query.filter_by(user_id=current_user.id, is_read=False)
        .order_by(Notification.created_at.desc())
        .limit(5)
        .all()
    )

    stats = {
        "total": total_requests,
        "pending": pending_requests,
        "completed": completed_collections,
        "complaints": active_complaints,
    }
    unread_count = len(unread_notifications)

    return render_template(
        "citizen/dashboard.html",
        stats=stats,
        total_requests=total_requests,
        pending_requests=pending_requests,
        completed_collections=completed_collections,
        active_complaints=active_complaints,
        eco_points=current_user.total_eco_points,
        recent_requests=recent_requests,
        unread_notifications=unread_notifications,
        unread_count=unread_count,
    )


@citizen_bp.route("/requests/new", methods=["GET", "POST"])
@role_required("citizen")
def new_request():
    """Submit a new waste collection request."""
    form = WasteRequestForm()
    if request.method == "GET" and not form.address.data:
        form.address.data = current_user.address

    if form.validate_on_submit():
        req = create_waste_request(
            citizen=current_user,
            category=form.category.data,
            description=form.description.data.strip(),
            quantity_kg=form.quantity_kg.data,
            address=form.address.data.strip(),
            area=form.area.data.strip(),
            preferred_date=form.preferred_date.data,
            preferred_slot=form.preferred_slot.data,
            instructions=form.instructions.data.strip() if form.instructions.data else None,
            pickup_lat=form.pickup_lat.data,
            pickup_lng=form.pickup_lng.data,
        )
        flash(f"Pickup request {req.request_code} submitted successfully!", "success")
        return redirect(url_for("citizen.request_detail", request_id=req.id))

    return render_template("citizen/new_request.html", form=form)


@citizen_bp.route("/requests", methods=["GET"])
@role_required("citizen")
def my_requests():
    """List citizen's waste requests with search, category, and status filters."""
    search_q = request.args.get("q", "").strip()
    category_filter = canonical_category(request.args.get("category", "").strip())
    status_filter = request.args.get("status", "").strip()

    query = WasteRequest.query.filter_by(citizen_id=current_user.id)

    if search_q:
        pattern = f"%{search_q}%"
        query = query.filter(
            or_(
                WasteRequest.request_code.ilike(pattern),
                WasteRequest.area.ilike(pattern),
                WasteRequest.description.ilike(pattern),
            )
        )
    if category_filter:
        query = query.filter(WasteRequest.category.in_(category_values(category_filter)))
    if status_filter:
        query = query.filter_by(status=status_filter)

    requests_list = query.order_by(WasteRequest.created_at.desc()).all()
    return render_template(
        "citizen/requests.html",
        requests=requests_list,
        requests_list=requests_list,
        categories=WASTE_CATEGORIES,
        statuses=REQUEST_STATUSES,
        q=search_q,
        search_q=search_q,
        category_filter=category_filter,
        status_filter=status_filter,
    )


@citizen_bp.route("/requests/<int:request_id>", methods=["GET"])
@role_required("citizen")
def request_detail(request_id: int):
    """Show request details, tracking timeline, status history, and QR code."""
    req = WasteRequest.query.get_or_404(request_id)
    if req.citizen_id != current_user.id:
        abort(403)

    staff_url = url_for("staff.scan_qr", qr_token=req.qr_token, _external=True)
    qr_data_uri = generate_qr_data_uri(staff_url)
    return render_template(
        "citizen/request_detail.html",
        req=req,
        qr_data_uri=qr_data_uri,
    )


@citizen_bp.route("/requests/<int:request_id>/cancel", methods=["POST"])
@role_required("citizen")
def cancel_request(request_id: int):
    """Allow citizen to cancel an eligible pending or assigned request."""
    req = WasteRequest.query.filter_by(id=request_id).with_for_update().first_or_404()
    if req.citizen_id != current_user.id:
        abort(403)

    if req.status not in ("pending", "assigned"):
        flash("Only pending or assigned requests can be cancelled.", "warning")
        return redirect(url_for("citizen.request_detail", request_id=req.id))

    update_request_status(
        req=req,
        new_status="cancelled",
        actor=current_user,
        note="Cancelled by citizen.",
    )
    flash(f"Request {req.request_code} has been cancelled.", "info")
    return redirect(url_for("citizen.request_detail", request_id=req.id))


@citizen_bp.route("/complaints", methods=["GET", "POST"])
@role_required("citizen")
def complaints():
    """Submit a complaint and view complaint history & admin responses."""
    form = ComplaintForm()
    if form.validate_on_submit():
        comp = Complaint(
            citizen_id=current_user.id,
            category=form.category.data,
            subject=form.subject.data.strip(),
            description=form.description.data.strip(),
            status="open",
        )
        db.session.add(comp)
        db.session.flush()

        admins = User.query.filter_by(role="admin", is_active_account=True).all()
        for admin in admins:
            create_notification(
                user_id=admin.id,
                title="New Citizen Complaint",
                message=f"{current_user.full_name} filed a complaint: {comp.subject}",
                link=f"/admin/complaints/{comp.id}",
            )
        log_activity(
            actor_id=current_user.id,
            action="complaint_submitted",
            entity_type="complaint",
            entity_id=comp.id,
            details=f"Complaint submitted: {comp.subject}",
        )
        db.session.commit()
        flash("Your complaint has been submitted.", "success")
        return redirect(url_for("citizen.complaints"))

    my_complaints = (
        Complaint.query.filter_by(citizen_id=current_user.id)
        .order_by(Complaint.created_at.desc())
        .all()
    )
    return render_template("citizen/complaints.html", form=form, complaints=my_complaints)


@citizen_bp.route("/eco-points", methods=["GET"])
@role_required("citizen")
def eco_points():
    """Show Eco Points history and top citizen leaderboard."""
    my_points = (
        EcoPoint.query.filter_by(user_id=current_user.id)
        .order_by(EcoPoint.created_at.desc())
        .all()
    )
    # Build leaderboard with user_id exposed for "is_me" check in template
    leaderboard = (
        db.session.query(
            User.id.label("user_id"),
            User.full_name,
            func.coalesce(func.sum(EcoPoint.points), 0).label("total_pts"),
        )
        .outerjoin(EcoPoint, EcoPoint.user_id == User.id)
        .filter(User.role == "citizen", User.is_active_account.is_(True))
        .group_by(User.id, User.full_name)
        .order_by(func.coalesce(func.sum(EcoPoint.points), 0).desc(), User.id.asc())
        .limit(10)
        .all()
    )
    # Compute current user's rank (position in full leaderboard)
    all_ranks = (
        db.session.query(
            User.id.label("user_id"),
        )
        .outerjoin(EcoPoint, EcoPoint.user_id == User.id)
        .filter(User.role == "citizen", User.is_active_account.is_(True))
        .group_by(User.id)
        .order_by(func.coalesce(func.sum(EcoPoint.points), 0).desc(), User.id.asc())
        .all()
    )
    my_rank = next(
        (i + 1 for i, row in enumerate(all_ranks) if row.user_id == current_user.id),
        len(all_ranks),
    )
    return render_template(
        "citizen/eco_points.html",
        total_points=sum(point.points for point in my_points),
        my_points=my_points,
        my_rank=my_rank,
        leaderboard=leaderboard,
    )


@citizen_bp.route("/notifications", methods=["GET"])
@role_required("citizen")
def notifications():
    """View and mark all citizen notifications as read."""
    all_notifs = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.created_at.desc())
        .all()
    )
    return render_template("citizen/notifications.html", notifications=all_notifs)


@citizen_bp.route("/notifications/mark-read", methods=["POST"])
@role_required("citizen")
def mark_notifications_read():
    """Mark all unread notifications for the citizen as read."""
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update(
        {"is_read": True}
    )
    db.session.commit()
    flash("All notifications marked as read.", "success")
    return redirect(url_for("citizen.notifications"))


@citizen_bp.route("/profile", methods=["GET", "POST"])
@role_required("citizen")
def profile():
    """View and update citizen profile and password."""
    profile_form = ProfileUpdateForm(obj=current_user)
    password_form = PasswordChangeForm()

    form_type = request.form.get("form_type")

    if (form_type == "profile" or "save_profile" in request.form) and profile_form.validate_on_submit():
        current_user.full_name = profile_form.full_name.data.strip()
        current_user.phone = profile_form.phone.data.strip() if profile_form.phone.data else None
        current_user.address = profile_form.address.data.strip() if profile_form.address.data else None
        log_activity(
            actor_id=current_user.id,
            action="profile_updated",
            entity_type="user",
            entity_id=current_user.id,
            details=f"Updated profile for {current_user.email}",
        )
        db.session.commit()
        flash("Profile updated successfully.", "success")
        return redirect(url_for("citizen.profile"))

    if (form_type == "password" or "change_password" in request.form) and password_form.validate_on_submit():
        if not current_user.check_password(password_form.current_password.data):
            flash("Current password is incorrect.", "danger")
        else:
            current_user.set_password(password_form.new_password.data)
            db.session.commit()
            flash("Password updated successfully.", "success")
            return redirect(url_for("citizen.profile"))

    recent_activity = (
        ActivityLog.query.filter_by(actor_id=current_user.id)
        .order_by(ActivityLog.created_at.desc())
        .limit(10)
        .all()
    )
    return render_template(
        "citizen/profile.html",
        profile_form=profile_form,
        password_form=password_form,
        pwd_form=password_form,
        recent_activity=recent_activity,
    )
