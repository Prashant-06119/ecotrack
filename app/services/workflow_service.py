"""Domain workflow services for waste requests, notifications, eco points, and QR codes."""

import base64
import io
import secrets
from datetime import datetime, timezone

import qrcode

from app.extensions import db
from app.models.waste_request import canonical_category
from app.models import ActivityLog, CollectionUpdate, EcoPoint, Notification, User, WasteRequest

# Points awarded per category upon verified completion
CATEGORY_POINTS = {
    "E-Waste": 30,
    "Plastic Waste": 25,
    "Glass Waste": 20,
    "Paper Waste": 20,
    "Organic Waste": 20,
    "Household Waste": 15,
    "Construction Waste": 15,
    "Other": 10,
}


def generate_request_code() -> str:
    """Generate a human-readable unique request code like ECO-2026-A1B2C3."""
    year = datetime.now(timezone.utc).year
    suffix = secrets.token_hex(3).upper()
    return f"ECO-{year}-{suffix}"


def create_notification(user_id: int, title: str, message: str, link: str | None = None) -> None:
    """Queue an in-app notification for a user."""
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        link=link,
    )
    db.session.add(notif)


def log_activity(
    actor_id: int | None,
    action: str,
    entity_type: str,
    entity_id: int | None,
    details: str,
) -> None:
    """Record an entry in the system activity log."""
    entry = ActivityLog(
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
    )
    db.session.add(entry)


def create_waste_request(
    citizen: User,
    category: str,
    description: str,
    quantity_kg: float,
    address: str,
    area: str,
    preferred_date,
    preferred_slot: str,
    instructions: str | None = None,
    pickup_lat: float | None = None,
    pickup_lng: float | None = None,
) -> WasteRequest:
    """Create a new waste pickup request, initial status history, notification, and log."""
    req = WasteRequest(
        request_code=generate_request_code(),
        qr_token=secrets.token_urlsafe(24),
        citizen_id=citizen.id,
        category=category,
        description=description,
        quantity_kg=quantity_kg,
        address=address,
        area=area,
        pickup_lat=pickup_lat,
        pickup_lng=pickup_lng,
        preferred_date=preferred_date,
        preferred_slot=preferred_slot,
        instructions=instructions,
        status="pending",
    )
    db.session.add(req)
    db.session.flush()  # Populate req.id before child records

    update = CollectionUpdate(
        request_id=req.id,
        updated_by_id=citizen.id,
        old_status=None,
        new_status="pending",
        note="Pickup request submitted by citizen.",
    )
    db.session.add(update)

    create_notification(
        user_id=citizen.id,
        title="Pickup Request Submitted",
        message=f"Your request {req.request_code} ({req.category}) has been received.",
        link=f"/citizen/requests/{req.id}",
    )

    # Notify active admins
    admins = User.query.filter_by(role="admin", is_active_account=True).all()
    for admin in admins:
        create_notification(
            user_id=admin.id,
            title="New Waste Collection Request",
            message=f"{citizen.full_name} submitted {req.request_code} in {req.area}.",
            link=f"/admin/requests/{req.id}",
        )

    log_activity(
        actor_id=citizen.id,
        action="request_created",
        entity_type="waste_request",
        entity_id=req.id,
        details=f"Created request {req.request_code} ({req.category}, {req.quantity_kg} kg) in {req.area}.",
    )

    db.session.commit()
    return req


def assign_staff_to_request(
    req: WasteRequest,
    staff_user: User,
    admin_user: User,
    note: str | None = None,
) -> None:
    """Assign a staff member to a waste request and transition status to assigned."""
    if req.status not in ("pending", "assigned"):
        raise ValueError("Only pending or assigned requests may be assigned.")
    if staff_user.role != "staff" or not staff_user.is_active_account:
        raise ValueError("Assignment requires an active staff account.")
    old_status = req.status
    req.assigned_staff_id = staff_user.id
    if req.status == "pending":
        req.status = "assigned"

    history_note = note or f"Assigned to collection staff: {staff_user.full_name}."
    db.session.add(
        CollectionUpdate(
            request_id=req.id,
            updated_by_id=admin_user.id,
            old_status=old_status,
            new_status=req.status,
            note=history_note,
        )
    )

    create_notification(
        user_id=req.citizen_id,
        title="Staff Assigned to Your Pickup",
        message=f"Request {req.request_code} has been assigned to {staff_user.full_name}.",
        link=f"/citizen/requests/{req.id}",
    )
    create_notification(
        user_id=staff_user.id,
        title="New Collection Task Assigned",
        message=f"You have been assigned pickup {req.request_code} in {req.area}.",
        link=f"/staff/tasks/{req.id}",
    )
    log_activity(
        actor_id=admin_user.id,
        action="staff_assigned",
        entity_type="waste_request",
        entity_id=req.id,
        details=f"Assigned {req.request_code} to {staff_user.full_name}.",
    )
    db.session.commit()


def update_request_status(
    req: WasteRequest,
    new_status: str,
    actor: User,
    note: str | None = None,
    completion_notes: str | None = None,
) -> None:
    """Transition request status, record history, notify citizen, and award Eco Points on completion."""
    old_status = req.status
    if old_status in ("completed", "cancelled", "rejected"):
        if old_status == new_status:
            return
        raise ValueError("A finalized request cannot be reopened.")
    if old_status == new_status:
        return
    req.status = new_status
    if completion_notes is not None:
        req.completion_notes = completion_notes

    # Automatically stop live GPS tracking when a pickup is finalized
    if new_status in ("completed", "cancelled", "rejected"):
        from app.models import TruckLocation

        final_track_status = "completed" if new_status == "completed" else "stopped"
        TruckLocation.query.filter_by(request_id=req.id, is_active=True).update(
            {"is_active": False, "tracking_status": final_track_status},
            synchronize_session=False,
        )

    db.session.add(
        CollectionUpdate(
            request_id=req.id,
            updated_by_id=actor.id,
            old_status=old_status,
            new_status=new_status,
            note=note or f"Status updated from {old_status} to {new_status}.",
        )
    )

    # Award Eco Points once upon completion (never allow duplicate/manual self-award)
    if new_status == "completed":
        existing_award = EcoPoint.query.filter_by(request_id=req.id).first()
        if not existing_award:
            base_pts = CATEGORY_POINTS.get(canonical_category(req.category), 15)
            weight_bonus = min(int(req.quantity_kg // 5) * 5, 25)
            earned = base_pts + weight_bonus
            db.session.add(
                EcoPoint(
                    user_id=req.citizen_id,
                    request_id=req.id,
                    points=earned,
                    reason=f"Completed {req.category} pickup ({req.request_code})",
                )
            )
            create_notification(
                user_id=req.citizen_id,
                title="Pickup Completed & Eco Points Earned",
                message=f"Request {req.request_code} is completed! You earned +{earned} Eco Points.",
                link=f"/citizen/requests/{req.id}",
            )
    else:
        create_notification(
            user_id=req.citizen_id,
            title=f"Request {new_status.replace('_', ' ').title()}",
            message=f"Your request {req.request_code} status is now {new_status.replace('_', ' ')}.",
            link=f"/citizen/requests/{req.id}",
        )

    log_activity(
        actor_id=actor.id,
        action="status_updated",
        entity_type="waste_request",
        entity_id=req.id,
        details=f"Updated {req.request_code} from {old_status} to {new_status}.",
    )
    db.session.commit()


def generate_qr_data_uri(target_url: str) -> str:
    """Generate a base64-encoded PNG data URI for a QR code."""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(target_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#064E3B", back_color="#FFFFFF")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"
