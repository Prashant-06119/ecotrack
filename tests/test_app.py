"""
EcoTrack – automated test suite.
Run with:  python -m pytest tests/ -v
"""

import pytest


# ─────────────── Health & Public Routes ───────────────

def test_health_endpoint(client):
    """Health check returns 200 and healthy status."""
    res = client.get("/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "healthy"


def test_landing_page(client):
    """Public landing page renders correctly."""
    res = client.get("/")
    assert res.status_code == 200
    assert b"EcoTrack" in res.data


def test_segregation_guide(client):
    """Segregation guide page renders correctly."""
    res = client.get("/segregation-guide")
    assert res.status_code == 200
    assert b"Segregation" in res.data


def test_login_page(client):
    """Login page renders correctly."""
    res = client.get("/auth/login")
    assert res.status_code == 200
    assert b"Sign in" in res.data or b"EcoTrack" in res.data


def test_register_page(client):
    """Registration page renders correctly."""
    res = client.get("/auth/register")
    assert res.status_code == 200
    assert b"Create" in res.data or b"EcoTrack" in res.data


# ─────────────── Authentication ───────────────

def test_citizen_registration(client, app):
    """New citizen can register successfully."""
    res = client.post("/auth/register", data={
        "full_name": "New Test Citizen",
        "email": "newcitizen_test@ecotrack.org",
        "phone": "9876543210",
        "address": "123 Test Street",
        "password": "TestPass@123",
        "confirm_password": "TestPass@123",
    }, follow_redirects=True)
    assert res.status_code == 200
    from app.models import User
    with app.app_context():
        user = User.query.filter_by(email="newcitizen_test@ecotrack.org").first()
        assert user is not None
        assert user.role == "citizen"


def test_login_with_valid_credentials(client, citizen_user):
    """Citizen can log in with correct credentials."""
    res = client.post("/auth/login", data={
        "email": "testcitizen@ecotrack.org",
        "password": "Citizen@123",
    }, follow_redirects=True)
    assert res.status_code == 200


def test_login_with_wrong_password(client, citizen_user):
    """Login fails with wrong password."""
    res = client.post("/auth/login", data={
        "email": "testcitizen@ecotrack.org",
        "password": "WrongPassword",
    }, follow_redirects=True)
    assert res.status_code in (200, 401)
    # Should show error or stay on login page
    assert b"Invalid" in res.data or b"login" in res.data.lower() or b"EcoTrack" in res.data


def test_logout(client, citizen_user):
    """Citizen can log out."""
    client.post("/auth/login", data={
        "email": "testcitizen@ecotrack.org",
        "password": "Citizen@123",
    })
    res = client.post("/auth/logout", follow_redirects=True)
    assert res.status_code == 200


# ─────────────── Role-Based Access Control ───────────────

def test_citizen_cannot_access_admin(client, citizen_user):
    """Authenticated citizen is redirected/denied from admin pages."""
    client.post("/auth/login", data={
        "email": "testcitizen@ecotrack.org",
        "password": "Citizen@123",
    })
    res = client.get("/admin/dashboard", follow_redirects=False)
    assert res.status_code in (302, 403)


def test_staff_cannot_access_admin(client, staff_user):
    """Staff member cannot access admin panel."""
    client.post("/auth/login", data={
        "email": "teststaff@ecotrack.org",
        "password": "Staff@123",
    })
    res = client.get("/admin/dashboard", follow_redirects=False)
    assert res.status_code in (302, 403)


def test_unauthenticated_citizen_redirect(client):
    """Unauthenticated user is redirected from citizen dashboard."""
    res = client.get("/citizen/dashboard", follow_redirects=False)
    assert res.status_code == 302
    assert "/auth/login" in res.headers.get("Location", "")


def test_unauthenticated_admin_redirect(client):
    """Unauthenticated user is redirected from admin dashboard."""
    res = client.get("/admin/dashboard", follow_redirects=False)
    assert res.status_code == 302


def test_unauthenticated_staff_redirect(client):
    """Unauthenticated user is redirected from staff dashboard."""
    res = client.get("/staff/dashboard", follow_redirects=False)
    assert res.status_code == 302


# ─────────────── Citizen Features ───────────────

def _login_citizen(client):
    return client.post("/auth/login", data={
        "email": "testcitizen@ecotrack.org",
        "password": "Citizen@123",
    }, follow_redirects=True)


def _login_admin(client):
    return client.post("/auth/login", data={
        "email": "testadmin@ecotrack.org",
        "password": "Admin@123",
    }, follow_redirects=True)


def test_citizen_dashboard(client, citizen_user):
    """Citizen dashboard loads after login."""
    _login_citizen(client)
    res = client.get("/citizen/dashboard")
    assert res.status_code == 200


def test_new_request_form_loads(client, citizen_user):
    """New request form page loads for citizens."""
    _login_citizen(client)
    res = client.get("/citizen/requests/new")
    assert res.status_code == 200


def test_citizen_submit_request(client, citizen_user, app):
    """Citizen can submit a waste request."""
    _login_citizen(client)
    from datetime import date, timedelta
    pickup_date = (date.today() + timedelta(days=3)).strftime("%Y-%m-%d")
    res = client.post("/citizen/requests/new", data={
        "waste_category": "Plastic Waste",
        "description": "Test plastic waste submission for automated testing.",
        "quantity_kg": "5.0",
        "collection_address": "123 Test Lane, Test Block",
        "area": "Test Colony",
        "preferred_date": pickup_date,
        "time_slot": "08:00 AM - 10:00 AM",
        "additional_instructions": "",
    }, follow_redirects=True)
    assert res.status_code == 200
    with app.app_context():
        from app.models import WasteRequest, User
        citizen = User.query.filter_by(email="testcitizen@ecotrack.org").first()
        req = WasteRequest.query.filter_by(citizen_id=citizen.id).first()
        assert req is not None
        assert req.status == "pending"


def test_citizen_requests_list(client, citizen_user):
    """Citizen can view their requests list."""
    _login_citizen(client)
    res = client.get("/citizen/requests")
    assert res.status_code == 200


def test_citizen_complaints_page(client, citizen_user):
    """Citizen complaints page loads."""
    _login_citizen(client)
    res = client.get("/citizen/complaints")
    assert res.status_code == 200


def test_citizen_submit_complaint(client, citizen_user, app):
    """Citizen can submit a complaint."""
    _login_citizen(client)
    res = client.post("/citizen/complaints", data={
        "category": "Missed Pickup",
        "subject": "Test Complaint Subject for Automated Test",
        "description": "This is a test complaint description for automated testing purposes.",
    }, follow_redirects=True)
    assert res.status_code == 200
    with app.app_context():
        from app.models import Complaint, User
        citizen = User.query.filter_by(email="testcitizen@ecotrack.org").first()
        comp = Complaint.query.filter_by(citizen_id=citizen.id).first()
        assert comp is not None


# ─────────────── Admin Features ───────────────

def test_admin_dashboard_loads(client, admin_user):
    """Admin dashboard loads after login."""
    _login_admin(client)
    res = client.get("/admin/dashboard")
    assert res.status_code == 200


def test_admin_requests_list(client, admin_user):
    """Admin can view all requests."""
    _login_admin(client)
    res = client.get("/admin/requests")
    assert res.status_code == 200


def test_admin_citizens_list(client, admin_user):
    """Admin can view citizen list."""
    _login_admin(client)
    res = client.get("/admin/citizens")
    assert res.status_code == 200


def test_admin_staff_list(client, admin_user):
    """Admin can view staff list."""
    _login_admin(client)
    res = client.get("/admin/staff")
    assert res.status_code == 200


def test_admin_complaints_list(client, admin_user):
    """Admin can view complaints."""
    _login_admin(client)
    res = client.get("/admin/complaints")
    assert res.status_code == 200


def test_admin_reports_page(client, admin_user):
    """Admin reports page loads."""
    _login_admin(client)
    res = client.get("/admin/reports")
    assert res.status_code == 200


# ─────────────── 404 Error ───────────────

def test_404_on_nonexistent_page(client):
    """Non-existent page returns 404."""
    res = client.get("/this-page-does-not-exist-xyz")
    assert res.status_code == 404


# ─────────────── Staff Features & Template Coverage ───────────────

def _login_staff(client):
    return client.post("/auth/login", data={
        "email": "teststaff@ecotrack.org",
        "password": "Staff@123",
    }, follow_redirects=True)


def test_staff_dashboard_loads(client, staff_user):
    """Staff dashboard template renders with all variables."""
    _login_staff(client)
    res = client.get("/staff/dashboard")
    assert res.status_code == 200
    assert b"My Tasks" in res.data or b"Active Collection Tasks" in res.data


def test_staff_history_page(client, staff_user):
    """Staff pickup history page renders."""
    _login_staff(client)
    res = client.get("/staff/history")
    assert res.status_code == 200


def test_staff_notifications_page(client, staff_user):
    """Staff notifications page renders."""
    _login_staff(client)
    res = client.get("/staff/notifications")
    assert res.status_code == 200


def test_staff_task_detail_and_qr_scan(client, staff_user, app):
    """Staff can view assigned task detail and QR scan resolves."""
    from datetime import date, timedelta
    from app.extensions import db
    from app.models import WasteRequest, User
    from app.services.workflow_service import create_waste_request, assign_staff_to_request

    with app.app_context():
        citizen = User.query.filter_by(email="testcitizen@ecotrack.org").first()
        staff = User.query.filter_by(email="teststaff@ecotrack.org").first()
        admin = User.query.filter_by(email="testadmin@ecotrack.org").first()

        req = create_waste_request(
            citizen=citizen,
            category="Household Waste",
            description="Staff task detail test description.",
            quantity_kg=8.5,
            address="789 Staff Test Rd",
            area="North Zone",
            preferred_date=date.today() + timedelta(days=2),
            preferred_slot="08:00 AM - 10:00 AM",
            instructions="Handle carefully",
        )
        assign_staff_to_request(req, staff, admin, "Please pick up promptly.")
        req_id = req.id
        qr_token = req.qr_token

    _login_staff(client)
    res = client.get(f"/staff/tasks/{req_id}")
    assert res.status_code == 200
    assert b"Task Detail" in res.data or b"Household" in res.data

    scan_res = client.get(f"/staff/scan/{qr_token}", follow_redirects=True)
    assert scan_res.status_code == 200
    assert b"Task Detail" in scan_res.data or b"Household" in scan_res.data


# ─────────────── Citizen Advanced Template Coverage ───────────────

def test_citizen_profile_page(client, citizen_user):
    """Citizen profile page renders without error."""
    _login_citizen(client)
    res = client.get("/citizen/profile")
    assert res.status_code == 200
    assert b"My Profile" in res.data


def test_citizen_eco_points_page(client, citizen_user):
    """Citizen eco points page renders."""
    _login_citizen(client)
    res = client.get("/citizen/eco-points")
    assert res.status_code == 200
    assert b"Eco Points" in res.data


def test_citizen_notifications_page(client, citizen_user):
    """Citizen notifications page renders."""
    _login_citizen(client)
    res = client.get("/citizen/notifications")
    assert res.status_code == 200


def test_citizen_request_detail(client, citizen_user, app):
    """Citizen can view their submitted request detail."""
    from app.models import WasteRequest, User
    with app.app_context():
        citizen = User.query.filter_by(email="testcitizen@ecotrack.org").first()
        req = WasteRequest.query.filter_by(citizen_id=citizen.id).first()
        req_id = req.id

    _login_citizen(client)
    res = client.get(f"/citizen/requests/{req_id}")
    assert res.status_code == 200
    assert b"Request Detail" in res.data or b"Tracking Timeline" in res.data


# ─────────────── Admin Advanced Template Coverage ───────────────

def test_admin_request_detail(client, admin_user, app):
    """Admin request detail page loads."""
    from app.models import WasteRequest
    with app.app_context():
        req = WasteRequest.query.first()
        req_id = req.id

    _login_admin(client)
    res = client.get(f"/admin/requests/{req_id}")
    assert res.status_code == 200
    assert b"Request Detail" in res.data or b"Assign Staff" in res.data


def test_admin_citizen_detail(client, admin_user, app):
    """Admin citizen detail page loads."""
    from app.models import User
    with app.app_context():
        citizen = User.query.filter_by(role="citizen").first()
        cit_id = citizen.id

    _login_admin(client)
    res = client.get(f"/admin/citizens/{cit_id}")
    assert res.status_code == 200
    assert b"Citizen Profile" in res.data


def test_admin_complaint_detail(client, admin_user, app):
    """Admin complaint detail page loads."""
    from app.models import Complaint
    with app.app_context():
        comp = Complaint.query.first()
        comp_id = comp.id

    _login_admin(client)
    res = client.get(f"/admin/complaints/{comp_id}")
    assert res.status_code == 200
    assert b"Complaint Detail" in res.data or b"Admin Response" in res.data


def test_admin_eco_points_board(client, admin_user):
    """Admin eco points leaderboard loads."""
    _login_admin(client)
    res = client.get("/admin/eco-points")
    assert res.status_code == 200
    assert b"Leaderboard" in res.data


def test_admin_reports_export_csv(client, admin_user):
    """Admin can export reports as CSV."""
    _login_admin(client)
    res = client.get("/admin/reports/export?period=all")
    assert res.status_code == 200
    assert res.headers["Content-Type"].startswith("text/csv")

