"""Automated tests for Real-Time Waste Truck GPS Tracking."""

from datetime import date, timedelta

from app.extensions import db
from app.models import TruckLocation, User, WasteRequest
from app.services.workflow_service import assign_staff_to_request, create_waste_request


def _login(client, email: str, password: str):
    return client.post(
        "/auth/login",
        data={"email": email, "password": password},
        follow_redirects=True,
    )


def _logout(client):
    return client.post("/auth/logout", follow_redirects=True)


def _create_assigned_request(citizen, staff, admin) -> WasteRequest:
    req = create_waste_request(
        citizen=citizen,
        category="Plastic Waste",
        description="Sorted recyclable plastic bottles",
        quantity_kg=8.5,
        address="42 Green Park Road",
        area="Sector 5",
        preferred_date=date.today() + timedelta(days=1),
        preferred_slot="10:00 AM - 12:00 PM",
        pickup_lat=12.9716,
        pickup_lng=77.5946,
    )
    assign_staff_to_request(req, staff, admin, "Assigned for GPS test")
    return req


def test_staff_start_update_stop_gps_tracking(client, citizen_user, staff_user, admin_user):
    """Full workflow: staff starts GPS, sends updates, citizen sees location, staff completes & stops."""
    req = _create_assigned_request(citizen_user, staff_user, admin_user)

    # 1. Staff starts tracking with real GPS coords
    _login(client, "teststaff@ecotrack.org", "Staff@123")
    res = client.post(
        "/api/tracking/start",
        json={
            "request_id": req.id,
            "latitude": 12.9650,
            "longitude": 77.5900,
            "accuracy": 12.5,
        },
    )
    assert res.status_code == 200
    data = res.get_json()
    assert data["tracking_active"] is True
    assert data["pickup_status"] == "Truck On The Way"
    assert data["truck_location"]["latitude"] == 12.9650

    # 2. Staff sends subsequent GPS coordinate update
    res = client.post(
        "/api/tracking/update",
        json={
            "request_id": req.id,
            "latitude": 12.9690,
            "longitude": 77.5920,
            "accuracy": 8.0,
        },
    )
    assert res.status_code == 200
    assert res.get_json()["location"]["latitude"] == 12.9690
    _logout(client)

    # 3. Citizen views updated truck location & destination
    _login(client, "testcitizen@ecotrack.org", "Citizen@123")
    res = client.get(f"/api/tracking/request/{req.id}")
    assert res.status_code == 200
    c_data = res.get_json()
    assert c_data["tracking_active"] is True
    assert c_data["pickup_status"] == "Truck On The Way"
    assert c_data["truck_location"]["latitude"] == 12.9690
    assert c_data["destination"]["latitude"] == 12.9716

    # Citizen can also view history
    hist_res = client.get(f"/api/tracking/request/{req.id}/history")
    assert hist_res.status_code == 200
    assert len(hist_res.get_json()["points"]) == 2
    _logout(client)

    # 4. Admin sees active truck on fleet endpoint
    _login(client, "testadmin@ecotrack.org", "Admin@123")
    fleet_res = client.get("/api/tracking/fleet")
    assert fleet_res.status_code == 200
    fleet = fleet_res.get_json()
    assert any(t["request_id"] == req.id for t in fleet["trucks"])
    _logout(client)

    # 5. Staff completes pickup -> tracking stops automatically
    _login(client, "teststaff@ecotrack.org", "Staff@123")
    stop_res = client.post(
        "/api/tracking/stop",
        json={"request_id": req.id, "complete_pickup": True, "completion_notes": "Picked up cleanly"},
    )
    assert stop_res.status_code == 200
    stop_data = stop_res.get_json()
    assert stop_data["request_status"] == "completed"
    assert stop_data["pickup_status"] == "Completed"
    assert stop_data["tracking_active"] is False

    # 6. Further GPS updates are rejected after completion
    late_res = client.post(
        "/api/tracking/update",
        json={"request_id": req.id, "latitude": 12.9700, "longitude": 77.5930},
    )
    assert late_res.status_code == 400
    _logout(client)

    # 7. Admin fleet no longer shows completed truck
    _login(client, "testadmin@ecotrack.org", "Admin@123")
    fleet_after = client.get("/api/tracking/fleet").get_json()
    assert not any(t["request_id"] == req.id for t in fleet_after["trucks"])
    _logout(client)


def test_invalid_coordinates_rejected(client, citizen_user, staff_user, admin_user):
    """Invalid lat/lng values must return HTTP 400."""
    req = _create_assigned_request(citizen_user, staff_user, admin_user)
    _login(client, "teststaff@ecotrack.org", "Staff@123")

    invalid_payloads = [
        {"request_id": req.id, "latitude": 95.0, "longitude": 77.5},
        {"request_id": req.id, "latitude": -91.0, "longitude": 77.5},
        {"request_id": req.id, "latitude": 12.9, "longitude": 185.0},
        {"request_id": req.id, "latitude": "not-a-number", "longitude": 77.5},
        {"request_id": req.id, "latitude": None, "longitude": 77.5},
    ]
    for payload in invalid_payloads:
        res = client.post("/api/tracking/update", json=payload)
        assert res.status_code == 400, f"Expected 400 for {payload}, got {res.status_code}"

    _logout(client)


def test_citizen_and_staff_access_restrictions(client, citizen_user, staff_user, admin_user):
    """Citizens cannot view other citizens' tracking; unassigned staff cannot push GPS; non-admins cannot view fleet."""
    # Create a second citizen and second staff
    other_citizen = User.query.filter_by(email="othercitizen@ecotrack.org").first()
    if not other_citizen:
        other_citizen = User(
            full_name="Other Citizen",
            email="othercitizen@ecotrack.org",
            role="citizen",
            phone="0000000098",
            address="99 Other Lane",
        )
        other_citizen.set_password("Citizen@123")
        db.session.add(other_citizen)

    other_staff = User.query.filter_by(email="otherstaff@ecotrack.org").first()
    if not other_staff:
        other_staff = User(
            full_name="Other Staff",
            email="otherstaff@ecotrack.org",
            role="staff",
            phone="0000000099",
            address="99 Depot Road",
        )
        other_staff.set_password("Staff@123")
        db.session.add(other_staff)
    db.session.commit()

    req = _create_assigned_request(citizen_user, staff_user, admin_user)

    # Other citizen cannot view tracking or fleet
    _login(client, "othercitizen@ecotrack.org", "Citizen@123")
    assert client.get(f"/api/tracking/request/{req.id}").status_code == 403
    assert client.get(f"/api/tracking/request/{req.id}/history").status_code == 403
    assert client.get("/api/tracking/fleet").status_code == 403
    assert client.post("/api/tracking/start", json={"request_id": req.id}).status_code == 403
    _logout(client)

    # Unassigned staff cannot start/update/stop tracking or view fleet
    _login(client, "otherstaff@ecotrack.org", "Staff@123")
    assert client.post("/api/tracking/start", json={"request_id": req.id, "latitude": 12.9, "longitude": 77.5}).status_code == 403
    assert client.post("/api/tracking/update", json={"request_id": req.id, "latitude": 12.9, "longitude": 77.5}).status_code == 403
    assert client.get("/api/tracking/fleet").status_code == 403
    _logout(client)
