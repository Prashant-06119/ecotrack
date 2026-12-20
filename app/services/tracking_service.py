"""Real-time GPS truck tracking service with coordinate validation and RBAC helpers."""

import math
from datetime import datetime, timezone

from app.extensions import db
from app.models import TruckLocation, User, WasteRequest
from app.services.workflow_service import create_notification, log_activity, update_request_status

ACTIVE_TASK_STATUSES = ("assigned", "in_progress")
TERMINAL_TASK_STATUSES = ("completed", "cancelled", "rejected")


def validate_coordinates(lat, lng, accuracy=None) -> tuple[float, float, float | None]:
    """Validate and normalize GPS latitude, longitude, and optional accuracy."""
    if isinstance(lat, bool) or isinstance(lng, bool) or lat is None or lng is None:
        raise ValueError("Latitude and longitude are required.")

    try:
        lat_f = float(lat)
        lng_f = float(lng)
    except (TypeError, ValueError) as exc:
        raise ValueError("Latitude and longitude must be valid numbers.") from exc

    if not (math.isfinite(lat_f) and math.isfinite(lng_f)):
        raise ValueError("Latitude and longitude must be finite numbers.")

    if not (-90.0 <= lat_f <= 90.0):
        raise ValueError("Latitude must be between -90 and 90 degrees.")
    if not (-180.0 <= lng_f <= 180.0):
        raise ValueError("Longitude must be between -180 and 180 degrees.")

    acc_f = None
    if accuracy is not None and not isinstance(accuracy, bool):
        try:
            acc_f = float(accuracy)
            if not math.isfinite(acc_f) or acc_f < 0:
                acc_f = None
        except (TypeError, ValueError):
            acc_f = None

    return lat_f, lng_f, acc_f


def get_pickup_display_status(req: WasteRequest, latest_loc: TruckLocation | None) -> str:
    """Map internal request + tracking state to citizen-facing pickup status."""
    if req.status == "pending":
        return "Waiting for Assignment"
    if req.status == "assigned":
        return "Truck Assigned"
    if req.status == "in_progress":
        if latest_loc and latest_loc.is_active and latest_loc.tracking_status == "active":
            return "Truck On The Way"
        return "Pickup In Progress"
    if req.status == "completed":
        return "Completed"
    return req.status.replace("_", " ").title()


def deactivate_request_tracking(request_id: int, final_status: str = "stopped") -> int:
    """Mark all active GPS tracking records for a request as inactive."""
    updated = TruckLocation.query.filter_by(
        request_id=request_id, is_active=True
    ).update(
        {"is_active": False, "tracking_status": final_status},
        synchronize_session=False,
    )
    return updated


def start_tracking_session(
    req: WasteRequest,
    staff: User,
    lat=None,
    lng=None,
    accuracy=None,
) -> TruckLocation | None:
    """Start GPS tracking for an assigned active task and transition to in_progress."""
    if req.assigned_staff_id != staff.id:
        raise PermissionError("You are not assigned to this pickup request.")
    if req.status in TERMINAL_TASK_STATUSES:
        raise ValueError(f"Cannot start tracking for a {req.status} request.")
    if req.status not in ACTIVE_TASK_STATUSES:
        raise ValueError("Request must be assigned before starting tracking.")

    coordinates = None
    if lat is not None or lng is not None:
        coordinates = validate_coordinates(lat, lng, accuracy)

    # Deactivate any stale active records for this request before starting fresh
    deactivate_request_tracking(req.id, final_status="stopped")

    if req.status == "assigned":
        update_request_status(
            req=req,
            new_status="in_progress",
            actor=staff,
            note=f"Truck departed for pickup. Live GPS tracking enabled by {staff.full_name}.",
        )
    else:
        log_activity(
            actor_id=staff.id,
            action="tracking_started",
            entity_type="waste_request",
            entity_id=req.id,
            details=f"Live GPS tracking started for {req.request_code}.",
        )

    loc = None
    if coordinates is not None:
        lat_f, lng_f, acc_f = coordinates
        loc = TruckLocation(
            staff_id=staff.id,
            request_id=req.id,
            latitude=lat_f,
            longitude=lng_f,
            accuracy_meters=acc_f,
            tracking_status="active",
            is_active=True,
        )
        db.session.add(loc)

    db.session.commit()
    return loc


def record_gps_update(
    req: WasteRequest,
    staff: User,
    lat,
    lng,
    accuracy=None,
) -> TruckLocation:
    """Validate and persist a real-time GPS coordinate update from assigned staff."""
    if req.assigned_staff_id != staff.id:
        raise PermissionError("You are not assigned to this pickup request.")
    if req.status in TERMINAL_TASK_STATUSES:
        deactivate_request_tracking(req.id, final_status="completed" if req.status == "completed" else "stopped")
        db.session.commit()
        raise ValueError(f"Tracking is closed because request is {req.status}.")
    if req.status not in ACTIVE_TASK_STATUSES:
        raise ValueError("Request is not in an active trackable state.")

    lat_f, lng_f, acc_f = validate_coordinates(lat, lng, accuracy)

    # Mark previous active rows for this request inactive so only latest active row represents live truck state,
    # while keeping full coordinate history in truck_locations.
    TruckLocation.query.filter_by(request_id=req.id, is_active=True).update(
        {"is_active": False},
        synchronize_session=False,
    )

    loc = TruckLocation(
        staff_id=staff.id,
        request_id=req.id,
        latitude=lat_f,
        longitude=lng_f,
        accuracy_meters=acc_f,
        tracking_status="active",
        is_active=True,
    )
    db.session.add(loc)
    db.session.commit()
    return loc


def stop_tracking_session(
    req: WasteRequest,
    staff: User,
    complete_pickup: bool = False,
    completion_notes: str | None = None,
) -> dict:
    """Stop GPS tracking for a request, optionally marking the pickup as completed."""
    if req.assigned_staff_id != staff.id and staff.role != "admin":
        raise PermissionError("You are not authorized to stop tracking for this request.")

    final_tracking_status = "completed" if complete_pickup or req.status == "completed" else "stopped"
    deactivate_request_tracking(req.id, final_status=final_tracking_status)

    if complete_pickup and req.status not in TERMINAL_TASK_STATUSES:
        notes = completion_notes.strip() if completion_notes else None
        update_request_status(
            req=req,
            new_status="completed",
            actor=staff,
            note=notes or f"Pickup completed and GPS tracking stopped by {staff.full_name}.",
            completion_notes=notes or req.completion_notes,
        )
    else:
        log_activity(
            actor_id=staff.id,
            action="tracking_stopped",
            entity_type="waste_request",
            entity_id=req.id,
            details=f"GPS tracking stopped for {req.request_code}.",
        )
        db.session.commit()

    latest = get_latest_location(req.id)
    return {
        "request_id": req.id,
        "request_code": req.request_code,
        "request_status": req.status,
        "pickup_status": get_pickup_display_status(req, latest),
        "tracking_active": False,
        "latest_location": latest.to_dict() if latest else None,
    }


def get_latest_location(request_id: int) -> TruckLocation | None:
    """Return the most recent TruckLocation row for a request."""
    return (
        TruckLocation.query.filter_by(request_id=request_id)
        .order_by(TruckLocation.created_at.desc(), TruckLocation.id.desc())
        .first()
    )


def get_request_tracking_payload(req: WasteRequest) -> dict:
    """Build JSON payload for citizen/staff/admin single-request map view."""
    latest = get_latest_location(req.id)
    is_live = bool(
        latest
        and latest.is_active
        and latest.tracking_status == "active"
        and req.status in ACTIVE_TASK_STATUSES
    )
    return {
        "request_id": req.id,
        "request_code": req.request_code,
        "category": req.category,
        "area": req.area,
        "address": req.address,
        "quantity_kg": req.quantity_kg,
        "request_status": req.status,
        "pickup_status": get_pickup_display_status(req, latest),
        "tracking_active": is_live,
        "destination": (
            {"latitude": req.pickup_lat, "longitude": req.pickup_lng}
            if req.pickup_lat is not None and req.pickup_lng is not None
            else None
        ),
        "staff": (
            {
                "id": req.assigned_staff.id,
                "name": req.assigned_staff.full_name,
                "phone": req.assigned_staff.phone,
            }
            if req.assigned_staff
            else None
        ),
        "truck_location": latest.to_dict() if latest else None,
    }


def get_active_fleet_payload() -> list[dict]:
    """Return all currently active truck tracking sessions for the Admin Fleet map."""
    active_locs = (
        TruckLocation.query.join(WasteRequest, TruckLocation.request_id == WasteRequest.id)
        .filter(
            TruckLocation.is_active.is_(True),
            TruckLocation.tracking_status == "active",
            WasteRequest.status.in_(ACTIVE_TASK_STATUSES),
        )
        .order_by(TruckLocation.created_at.desc())
        .all()
    )

    fleet = []
    seen_requests: set[int] = set()
    for loc in active_locs:
        if loc.request_id in seen_requests:
            continue
        seen_requests.add(loc.request_id)
        req = loc.waste_request
        item = loc.to_dict()
        item.update(
            {
                "area": req.area,
                "address": req.address,
                "category": req.category,
                "quantity_kg": req.quantity_kg,
                "request_status": req.status,
                "pickup_status": get_pickup_display_status(req, loc),
                "citizen_name": req.citizen.full_name if req.citizen else None,
                "destination": (
                    {"latitude": req.pickup_lat, "longitude": req.pickup_lng}
                    if req.pickup_lat is not None and req.pickup_lng is not None
                    else None
                ),
            }
        )
        fleet.append(item)
    return fleet
