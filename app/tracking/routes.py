"""REST API endpoints for real-time waste truck GPS tracking."""

from flask import abort, jsonify, request
from flask_login import current_user, login_required

from app.extensions import db
from app.models import TruckLocation, WasteRequest
from app.services.auth_decorators import role_required
from app.services.tracking_service import (
    get_active_fleet_payload,
    get_request_tracking_payload,
    record_gps_update,
    start_tracking_session,
    stop_tracking_session,
)
from app.tracking import tracking_bp


def _get_json_body() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def _authorize_request_viewer(req: WasteRequest) -> None:
    """Ensure current user is allowed to view tracking for the given request."""
    if not current_user.is_active:
        abort(403)
    if current_user.role == "admin":
        return
    if current_user.role == "citizen" and req.citizen_id == current_user.id:
        return
    if current_user.role == "staff" and req.assigned_staff_id == current_user.id:
        return
    abort(403)


@tracking_bp.route("/start", methods=["POST"])
@role_required("staff")
def api_start_tracking():
    """Start a GPS tracking session for an assigned active pickup task."""
    data = _get_json_body()
    request_id = data.get("request_id")
    if not request_id:
        return jsonify({"error": "request_id is required."}), 400

    req = WasteRequest.query.filter_by(id=request_id).with_for_update().first_or_404()
    try:
        loc = start_tracking_session(
            req=req,
            staff=current_user,
            lat=data.get("latitude"),
            lng=data.get("longitude"),
            accuracy=data.get("accuracy"),
        )
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    payload = get_request_tracking_payload(req)
    payload["message"] = "Live GPS tracking started."
    if loc:
        payload["truck_location"] = loc.to_dict()
    return jsonify(payload), 200


@tracking_bp.route("/update", methods=["POST"])
@role_required("staff")
def api_update_location():
    """Receive and store real GPS coordinates from the collection staff's browser."""
    data = _get_json_body()
    request_id = data.get("request_id")
    if not request_id:
        return jsonify({"error": "request_id is required."}), 400

    req = WasteRequest.query.filter_by(id=request_id).with_for_update().first_or_404()
    try:
        loc = record_gps_update(
            req=req,
            staff=current_user,
            lat=data.get("latitude"),
            lng=data.get("longitude"),
            accuracy=data.get("accuracy"),
        )
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify({"status": "ok", "location": loc.to_dict()}), 200


@tracking_bp.route("/stop", methods=["POST"])
@role_required("staff", "admin")
def api_stop_tracking():
    """Stop GPS tracking for a pickup task and optionally mark it completed."""
    data = _get_json_body()
    request_id = data.get("request_id")
    if not request_id:
        return jsonify({"error": "request_id is required."}), 400

    req = WasteRequest.query.filter_by(id=request_id).with_for_update().first_or_404()
    if not isinstance(data.get("complete_pickup", False), bool):
        return jsonify({"error": "complete_pickup must be a boolean."}), 400
    if data.get("completion_notes") is not None and (not isinstance(data["completion_notes"], str) or len(data["completion_notes"]) > 500):
        return jsonify({"error": "completion_notes must be text of at most 500 characters."}), 400
    try:
        result = stop_tracking_session(
            req=req,
            staff=current_user,
            complete_pickup=bool(data.get("complete_pickup", False)),
            completion_notes=data.get("completion_notes"),
        )
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify(result), 200


@tracking_bp.route("/request/<int:request_id>", methods=["GET"])
@login_required
def api_get_request_tracking(request_id: int):
    """Get latest truck location and status for a specific waste request."""
    req = WasteRequest.query.get_or_404(request_id)
    _authorize_request_viewer(req)
    return jsonify(get_request_tracking_payload(req)), 200


@tracking_bp.route("/request/<int:request_id>/history", methods=["GET"])
@login_required
def api_get_request_history(request_id: int):
    """Retrieve GPS tracking breadcrumb history for a request."""
    req = WasteRequest.query.get_or_404(request_id)
    _authorize_request_viewer(req)
    limit = max(1, min(request.args.get("limit", default=100, type=int), 500))
    points = (
        TruckLocation.query.filter_by(request_id=req.id)
        .order_by(TruckLocation.created_at.asc(), TruckLocation.id.asc())
        .limit(limit)
        .all()
    )
    return jsonify(
        {
            "request_id": req.id,
            "request_code": req.request_code,
            "points": [p.to_dict() for p in points],
        }
    ), 200


@tracking_bp.route("/fleet", methods=["GET"])
@role_required("admin")
def api_get_fleet():
    """Get all active waste collection trucks for the Admin Fleet Tracking map."""
    fleet = get_active_fleet_payload()
    return jsonify({"active_count": len(fleet), "trucks": fleet}), 200
