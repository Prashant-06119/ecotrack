"""Admin panel routes: dashboard, analytics, request/citizen/staff/complaint management, reports."""

import io
from datetime import datetime, timezone

from flask import (
    Response,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user
from sqlalchemy import func, or_

from app.admin import admin_bp
from app.admin.forms import (
    AssignStaffForm,
    ComplaintResponseForm,
    CreateStaffForm,
    UpdateRequestStatusForm,
)
from app.extensions import db
from app.models.waste_request import category_values, canonical_category
from app.models import (
    ActivityLog,
    COMPLAINT_STATUSES,
    Complaint,
    EcoPoint,
    Notification,
    REQUEST_STATUSES,
    User,
    WASTE_CATEGORIES,
    WasteRequest,
)
from app.services.analytics_service import (
    build_report_data,
    export_requests_csv,
    get_admin_chart_data,
    get_admin_kpis,
)
from app.services.auth_decorators import role_required
from app.services.workflow_service import (
    assign_staff_to_request,
    create_notification,
    log_activity,
    update_request_status,
)


# ─────────────────────────── Dashboard / Analytics ───────────────────────────

@admin_bp.route("/dashboard", methods=["GET"])
@role_required("admin")
def dashboard():
    kpis = get_admin_kpis()
    chart_data = get_admin_chart_data()
    recent_activity = (
        ActivityLog.query.order_by(ActivityLog.created_at.desc()).limit(15).all()
    )
    return render_template(
        "admin/dashboard.html",
        kpis=kpis,
        chart_data=chart_data,
        recent_activity=recent_activity,
    )


# ─────────────────────────── Request Management ──────────────────────────────

@admin_bp.route("/requests", methods=["GET"])
@role_required("admin")
def requests_list():
    q = request.args.get("q", "").strip()
    status_filter = request.args.get("status", "").strip()
    category_filter = canonical_category(request.args.get("category", "").strip())

    query = WasteRequest.query
    if q:
        p = f"%{q}%"
        query = query.filter(
            or_(
                WasteRequest.request_code.ilike(p),
                WasteRequest.area.ilike(p),
                WasteRequest.citizen.has(User.full_name.ilike(p)),
            )
        )
    if status_filter:
        query = query.filter_by(status=status_filter)
    if category_filter:
        query = query.filter(WasteRequest.category.in_(category_values(category_filter)))

    all_requests = query.order_by(WasteRequest.created_at.desc()).all()
    return render_template(
        "admin/requests.html",
        requests=all_requests,
        all_requests=all_requests,
        statuses=REQUEST_STATUSES,
        categories=WASTE_CATEGORIES,
        q=q,
        status_filter=status_filter,
        category_filter=category_filter,
    )


@admin_bp.route("/requests/<int:request_id>", methods=["GET", "POST"])
@role_required("admin")
def request_detail(request_id: int):
    req = WasteRequest.query.get_or_404(request_id)
    staff_members = User.query.filter_by(role="staff", is_active_account=True).all()

    assign_form = AssignStaffForm()
    assign_form.staff_id.choices = [(s.id, s.full_name) for s in staff_members]
    status_form = UpdateRequestStatusForm(obj=req)

    if "assign_staff" in request.form and assign_form.validate_on_submit():
        req = db.session.query(WasteRequest).filter_by(id=req.id).with_for_update().populate_existing().one()
        if req.status not in ("pending", "assigned"):
            flash("Only pending or assigned requests can be assigned.", "warning")
            return redirect(url_for("admin.request_detail", request_id=req.id))
        staff_user = User.query.filter_by(id=assign_form.staff_id.data, role="staff", is_active_account=True).first_or_404()
        req.admin_notes = assign_form.admin_notes.data or req.admin_notes
        assign_staff_to_request(req, staff_user, current_user, assign_form.admin_notes.data)
        flash(f"Request {req.request_code} assigned to {staff_user.full_name}.", "success")
        return redirect(url_for("admin.request_detail", request_id=req.id))

    if "update_status" in request.form and status_form.validate_on_submit():
        req = db.session.query(WasteRequest).filter_by(id=req.id).with_for_update().populate_existing().one()
        new_status = status_form.status.data
        if req.status in ("completed", "cancelled", "rejected") or (new_status in ("assigned", "in_progress", "completed") and not req.assigned_staff_id):
            flash("Finalized requests cannot be changed, and a staff assignment is required.", "warning")
            return redirect(url_for("admin.request_detail", request_id=req.id))
        notes = status_form.admin_notes.data or None
        req.admin_notes = notes or req.admin_notes
        update_request_status(req, new_status, current_user, notes)
        flash(f"Status updated to {new_status.replace('_', ' ')}.", "success")
        return redirect(url_for("admin.request_detail", request_id=req.id))

    return render_template(
        "admin/request_detail.html",
        req=req,
        assign_form=assign_form,
        status_form=status_form,
        staff_members=staff_members,
    )


# ─────────────────────────── Citizen Management ──────────────────────────────

@admin_bp.route("/citizens", methods=["GET"])
@role_required("admin")
def citizens_list():
    q = request.args.get("q", "").strip()
    query = User.query.filter_by(role="citizen")
    if q:
        p = f"%{q}%"
        query = query.filter(
            or_(User.full_name.ilike(p), User.email.ilike(p))
        )
    citizens = query.order_by(User.created_at.desc()).all()
    return render_template("admin/citizens.html", citizens=citizens, q=q)


@admin_bp.route("/citizens/<int:user_id>", methods=["GET", "POST"])
@role_required("admin")
def citizen_detail(user_id: int):
    citizen = User.query.get_or_404(user_id)
    if citizen.role != "citizen":
        abort(404)

    if request.method == "POST":
        action = request.form.get("action")
        if action == "toggle_active":
            citizen.is_active_account = not citizen.is_active_account
            status = "activated" if citizen.is_active_account else "deactivated"
            log_activity(
                actor_id=current_user.id,
                action=f"citizen_{status}",
                entity_type="user",
                entity_id=citizen.id,
                details=f"Admin {status} citizen {citizen.email}",
            )
            db.session.commit()
            flash(f"Account {status} for {citizen.full_name}.", "success")
        return redirect(url_for("admin.citizen_detail", user_id=citizen.id))

    their_requests = (
        WasteRequest.query.filter_by(citizen_id=citizen.id)
        .order_by(WasteRequest.created_at.desc())
        .all()
    )
    their_complaints = (
        Complaint.query.filter_by(citizen_id=citizen.id)
        .order_by(Complaint.created_at.desc())
        .all()
    )
    return render_template(
        "admin/citizen_detail.html",
        citizen=citizen,
        their_requests=their_requests,
        their_complaints=their_complaints,
    )


# ─────────────────────────── Staff Management ────────────────────────────────

@admin_bp.route("/staff", methods=["GET", "POST"])
@role_required("admin")
def staff_list():
    form = CreateStaffForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        if User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "danger")
        else:
            staff = User(
                full_name=form.full_name.data.strip(),
                email=email,
                phone=form.phone.data.strip(),
                address=form.address.data.strip(),
                role="staff",
            )
            staff.set_password(form.password.data)
            db.session.add(staff)
            db.session.flush()
            create_notification(
                user_id=staff.id,
                title="Welcome to EcoTrack",
                message="Your staff account is active. Check your dashboard for assigned tasks.",
                link="/staff/dashboard",
            )
            log_activity(
                actor_id=current_user.id,
                action="staff_created",
                entity_type="user",
                entity_id=staff.id,
                details=f"Admin created staff account: {staff.email}",
            )
            db.session.commit()
            flash(f"Staff account created for {staff.full_name}.", "success")
            return redirect(url_for("admin.staff_list"))

    all_staff = User.query.filter_by(role="staff").order_by(User.full_name).all()
    # Annotate workload
    staff_workloads = {}
    for s in all_staff:
        active = WasteRequest.query.filter(
            WasteRequest.assigned_staff_id == s.id,
            WasteRequest.status.in_(["assigned", "in_progress"]),
        ).count()
        completed = WasteRequest.query.filter_by(
            assigned_staff_id=s.id, status="completed"
        ).count()
        staff_workloads[s.id] = {"active": active, "completed": completed}

    return render_template(
        "admin/staff.html",
        staff_members=all_staff,
        all_staff=all_staff,
        form=form,
        staff_workloads=staff_workloads,
    )


# ─────────────────────────── Complaint Management ────────────────────────────

@admin_bp.route("/complaints", methods=["GET"])
@role_required("admin")
def complaints_list():
    status_filter = request.args.get("status", "").strip()
    query = Complaint.query
    if status_filter:
        query = query.filter(Complaint.status.in_(["in_review", "under_review"])) if status_filter in ("in_review", "under_review") else query.filter_by(status=status_filter)
    all_complaints = query.order_by(Complaint.created_at.desc()).all()
    return render_template(
        "admin/complaints.html",
        complaints=all_complaints,
        all_complaints=all_complaints,
        statuses=COMPLAINT_STATUSES,
        status_filter=status_filter,
    )


@admin_bp.route("/complaints/<int:complaint_id>", methods=["GET", "POST"])
@role_required("admin")
def complaint_detail(complaint_id: int):
    comp = Complaint.query.get_or_404(complaint_id)
    form = ComplaintResponseForm(obj=comp)
    if request.method == "GET" and comp.status == "under_review":
        form.status.data = "in_review"

    if form.validate_on_submit():
        old_status = comp.status
        comp.status = form.status.data
        comp.admin_response = form.admin_response.data.strip()
        create_notification(
            user_id=comp.citizen_id,
            title="Your Complaint Has Been Updated",
            message=f'Admin responded to your complaint: "{comp.subject[:60]}..."',
            link="/citizen/complaints",
        )
        log_activity(
            actor_id=current_user.id,
            action="complaint_responded",
            entity_type="complaint",
            entity_id=comp.id,
            details=f"Status: {old_status} → {comp.status}",
        )
        db.session.commit()
        flash("Complaint updated and citizen notified.", "success")
        return redirect(url_for("admin.complaint_detail", complaint_id=comp.id))

    return render_template(
        "admin/complaint_detail.html",
        complaint=comp,
        comp=comp,
        form=form,
    )


# ─────────────────────────── Reports ─────────────────────────────────────────

@admin_bp.route("/reports", methods=["GET"])
@role_required("admin")
def reports():
    period = request.args.get("period", "all")
    category_filter = canonical_category(request.args.get("category", "").strip())
    records, summary = build_report_data(period, category_filter)

    # Build row dicts expected by the template
    rows = []
    for r in records:
        rows.append({
            "request_code": r.request_code,
            "citizen_name": r.citizen.full_name if r.citizen else "—",
            "category": r.category.replace("_", " ").title(),
            "quantity_kg": r.quantity_kg,
            "area": r.area,
            "date": r.preferred_date.strftime("%d %b %Y") if r.preferred_date else "—",
            "status": r.status,
            "staff": r.assigned_staff.full_name if r.assigned_staff else None,
        })

    report = {
        "total": summary["total_count"],
        "completed": summary["completed_count"],
        "pending": summary.get("pending_count", sum(1 for r in records if r.status == "pending")),
        "total_waste_kg": summary["total_kg"],
        "requested_kg": summary["requested_kg"],
        "rows": rows,
    }

    return render_template(
        "admin/reports.html",
        report=report,
        period=period,
        category_filter=category_filter,
    )


@admin_bp.route("/reports/export", methods=["GET"])
@role_required("admin")
def export_csv():
    period = request.args.get("period", "all")
    category_filter = canonical_category(request.args.get("category", "").strip())
    records, _ = build_report_data(period, category_filter)
    csv_content = export_requests_csv(records)
    filename = f"ecotrack_report_{period}_{datetime.now(timezone.utc).strftime('%Y%m%d')}.csv"
    return Response(
        csv_content,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ─────────────────────────── Eco Points Leaderboard ──────────────────────────

@admin_bp.route("/eco-points", methods=["GET"])
@role_required("admin")
def eco_points_board():
    leaderboard = (
        db.session.query(
            User.id,
            User.full_name,
            User.email,
            func.coalesce(func.sum(EcoPoint.points), 0).label("total_pts"),
            func.count(EcoPoint.id).label("pickup_count"),
        )
        .outerjoin(EcoPoint, EcoPoint.user_id == User.id)
        .filter(User.role == "citizen")
        .group_by(User.id, User.full_name, User.email)
        .order_by(func.coalesce(func.sum(EcoPoint.points), 0).desc(), User.id.asc())
        .all()
    )
    return render_template("admin/eco_points.html", leaderboard=leaderboard)


@admin_bp.route("/notifications", methods=["GET", "POST"])
@role_required("admin")
def notifications():
    if request.method == "POST":
        Notification.query.filter_by(user_id=current_user.id, is_read=False).update({"is_read": True})
        db.session.commit()
        return redirect(url_for("admin.notifications"))
    items = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).all()
    return render_template("admin/notifications.html", notifications=items)
