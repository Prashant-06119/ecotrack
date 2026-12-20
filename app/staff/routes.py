"""Collection staff panel routes."""

from datetime import datetime, timezone

from flask import abort, flash, redirect, render_template, url_for
from flask_login import current_user

from app.extensions import db
from app.models import Notification, WasteRequest
from app.services.auth_decorators import role_required
from app.services.workflow_service import generate_qr_data_uri, update_request_status
from app.staff import staff_bp
from app.staff.forms import StaffStatusForm
from flask import request


@staff_bp.route("/dashboard", methods=["GET"])
@role_required("staff")
def dashboard():
    """Render staff dashboard with active assigned tasks and completed history."""
    assigned_tasks = (
        WasteRequest.query.filter(
            WasteRequest.assigned_staff_id == current_user.id,
            WasteRequest.status.in_(["assigned", "in_progress"]),
        )
        .order_by(WasteRequest.preferred_date.asc())
        .all()
    )
    completed_tasks = (
        WasteRequest.query.filter_by(
            assigned_staff_id=current_user.id, status="completed"
        )
        .order_by(WasteRequest.updated_at.desc())
        .limit(10)
        .all()
    )
    completed_count = WasteRequest.query.filter_by(
        assigned_staff_id=current_user.id, status="completed"
    ).count()
    unread_count = Notification.query.filter_by(
        user_id=current_user.id, is_read=False
    ).count()

    return render_template(
        "staff/dashboard.html",
        active_tasks=assigned_tasks,
        assigned_tasks=assigned_tasks,
        completed_tasks=completed_tasks,
        completed_count=completed_count,
        unread_count=unread_count,
    )


@staff_bp.route("/tasks/<int:request_id>", methods=["GET", "POST"])
@role_required("staff")
def task_detail(request_id: int):
    """View assigned pickup details and update collection status."""
    req = WasteRequest.query.get_or_404(request_id)
    if req.assigned_staff_id != current_user.id:
        abort(403)

    form = StaffStatusForm(obj=req)
    if form.validate_on_submit():
        req = WasteRequest.query.filter_by(id=request_id).with_for_update().populate_existing().first_or_404()
        if req.assigned_staff_id != current_user.id:
            abort(403)
        if req.status in ("completed", "cancelled", "rejected"):
            flash("This request is already finalized.", "warning")
            return redirect(url_for("staff.task_detail", request_id=req.id))

        raw_notes = form.completion_notes.data or request.form.get("note")
        notes = raw_notes.strip() if raw_notes else None
        update_request_status(
            req=req,
            new_status=form.status.data,
            actor=current_user,
            note=notes or f"Updated by staff ({current_user.full_name}).",
            completion_notes=notes if form.status.data == "completed" else req.completion_notes,
        )
        flash(f"Task {req.request_code} updated to {form.status.data.replace('_', ' ')}.", "success")
        return redirect(url_for("staff.task_detail", request_id=req.id))

    qr_data_uri = None
    if req.qr_token:
        try:
            qr_data_uri = generate_qr_data_uri(url_for("staff.scan_qr", qr_token=req.qr_token, _external=True))
        except Exception:
            qr_data_uri = None

    return render_template("staff/task_detail.html", req=req, form=form, qr_data_uri=qr_data_uri)


@staff_bp.route("/scan/<string:qr_token>", methods=["GET"])
@role_required("staff")
def scan_qr(qr_token: str):
    """Resolve a request QR token to the authorized staff task detail view."""
    req = WasteRequest.query.filter_by(qr_token=qr_token).first_or_404()
    if req.assigned_staff_id != current_user.id:
        abort(403)
    return redirect(url_for("staff.task_detail", request_id=req.id))


@staff_bp.route("/history", methods=["GET"])
@role_required("staff")
def history():
    """View all previously completed pickups for the logged-in staff member."""
    completed_tasks = (
        WasteRequest.query.filter_by(
            assigned_staff_id=current_user.id, status="completed"
        )
        .order_by(WasteRequest.updated_at.desc())
        .all()
    )
    return render_template(
        "staff/history.html",
        completed=completed_tasks,
        now=datetime.now(timezone.utc),
    )


@staff_bp.route("/notifications", methods=["GET"])
@role_required("staff")
def notifications():
    """View staff notifications and mark them as read."""
    items = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.created_at.desc())
        .all()
    )
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update(
        {"is_read": True}
    )
    db.session.commit()
    return render_template("staff/notifications.html", notifications=items)
