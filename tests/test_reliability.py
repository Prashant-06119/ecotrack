"""Regression tests for shared-database and role-to-role workflows."""
from datetime import date, timedelta
import pytest
from app import create_app
from app.models import Complaint, EcoPoint, Notification, User, WasteRequest
from app.services.analytics_service import build_report_data
from app.services.workflow_service import create_waste_request, assign_staff_to_request, update_request_status
from app.extensions import db


def login(client, role):
    client.post("/auth/logout")
    return client.post("/auth/login", data={"email": f"test{role}@ecotrack.org", "password": f"{role.title()}@123"})


def test_shared_database_required(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="persistent"):
        create_app("production", require_shared_database=True)
    monkeypatch.setenv("DATABASE_URL", "sqlite:////tmp/isolated.db")
    with pytest.raises(RuntimeError, match="persistent"):
        create_app("production", require_shared_database=True)


def test_shared_secret_required(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://test:test@localhost/test_db")
    monkeypatch.setenv("SECRET_KEY", "too-short")
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app("production", require_shared_database=True)


def test_role_workflow_and_points(client, citizen_user, staff_user, admin_user):
    login(client, "citizen")
    result = client.post("/citizen/requests/new", data={
        "waste_category": "Paper Waste", "quantity_kg": "2.5",
        "description": "Reliability regression test pickup",
        "collection_address": "123 Test Lane", "area": "QA Regression",
        "preferred_date": (date.today() + timedelta(days=2)).isoformat(),
        "time_slot": "08:00 AM - 10:00 AM",
    })
    assert result.status_code == 302
    req = WasteRequest.query.filter_by(area="QA Regression").one()
    request_id, code = req.id, req.request_code
    assert code.encode() in client.get("/citizen/requests?category=paper").data
    login(client, "admin")
    assert code.encode() in client.get("/admin/requests?category=Paper+Waste").data
    response = client.post(f"/admin/requests/{request_id}", data={
        "assign_staff": "1", "staff_id": staff_user.id, "admin_notes": "QA assignment"
    }, follow_redirects=True)
    assert response.status_code == 200
    assert db.session.get(WasteRequest, request_id).status == "assigned"
    login(client, "staff")
    assert code.encode() in client.get("/staff/dashboard").data
    assert client.get(f"/staff/scan/{req.qr_token}").status_code == 302
    invalid = client.post("/api/tracking/start", json={"request_id": request_id, "latitude": 999, "longitude": 0})
    assert invalid.status_code == 400
    assert db.session.get(WasteRequest, request_id).status == "assigned"
    assert client.post("/api/tracking/start", json={"request_id": request_id, "latitude": 12.9, "longitude": 77.5}).status_code == 200
    assert client.post("/api/tracking/stop", json={"request_id": request_id, "complete_pickup": True}).status_code == 200
    assert client.post("/api/tracking/stop", json={"request_id": request_id, "complete_pickup": True}).status_code == 200
    assert EcoPoint.query.filter_by(request_id=request_id).count() == 1
    assert EcoPoint.query.filter_by(request_id=request_id).one().points == 20
    login(client, "citizen")
    assert b"QA assignment" not in client.get(f"/citizen/requests/{request_id}").data
    assert code.encode() in client.get("/citizen/requests").data
    assert client.get(f"/api/tracking/request/{request_id}").json["request_status"] == "completed"
    assert citizen_user.total_eco_points == sum(p.points for p in EcoPoint.query.filter_by(user_id=citizen_user.id))
    assert client.get("/citizen/eco-points").headers["Cache-Control"] == "private, no-store"
    login(client, "admin")
    assert client.get("/admin/eco-points").status_code == 200


def test_reports_count_completed_only(citizen_user, staff_user, admin_user):
    def make(category, quantity):
        return create_waste_request(citizen_user, category, "Test material", quantity, "Test address", "Report QA", date.today(), "08:00 AM - 10:00 AM")
    a = make("glass", 3)
    b = make("Glass Waste", 10)
    assign_staff_to_request(a, staff_user, admin_user)
    update_request_status(a, "completed", staff_user)
    records, summary = build_report_data("all", "Glass Waste")
    assert {a.id, b.id} <= {r.id for r in records}
    assert summary["total_kg"] == round(sum(r.quantity_kg for r in records if r.status == "completed"), 1)
    assert summary["requested_kg"] > summary["total_kg"]


def test_complaint_response_and_staff_creation(client, citizen_user, admin_user):
    login(client, "citizen")
    client.post("/citizen/complaints", data={"category": "Other", "subject": "QA complaint response", "description": "Automated complaint regression test"})
    comp = Complaint.query.filter_by(subject="QA complaint response").one()
    login(client, "admin")
    assert b'href="/admin/notifications"' in client.get("/admin/dashboard").data
    assert client.get("/admin/notifications").status_code == 200
    response = client.post(f"/admin/complaints/{comp.id}", data={"status": "in_review", "admin_response": "QA response received"}, follow_redirects=True)
    assert response.status_code == 200
    assert b"QA complaint response" in client.get("/admin/complaints?status=in_review").data
    staff_page = client.get("/admin/staff")
    assert b'name="address"' in staff_page.data and b'name="confirm_password"' in staff_page.data
    client.post("/admin/staff", data={"full_name": "QA Test Staff", "email": "qa-staff@ecotrack.org", "phone": "1234567890", "address": "QA test address", "password": "DemoPass@123", "confirm_password": "DemoPass@123"})
    assert User.query.filter_by(email="qa-staff@ecotrack.org", role="staff").count() == 1
    login(client, "citizen")
    assert b"QA response received" in client.get("/citizen/complaints").data
