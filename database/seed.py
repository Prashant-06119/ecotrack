"""
Seed script – creates all tables and populates demo data.
Run:  python database/seed.py

Demo accounts:
  Admin:    admin@ecotrack.org    / Admin@123
  Citizen1: citizen1@ecotrack.org / Citizen@123
  Citizen2: citizen2@ecotrack.org / Citizen@123
  Staff1:   staff1@ecotrack.org   / Staff@123
  Staff2:   staff2@ecotrack.org   / Staff@123
"""

import sys, os, secrets
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from datetime import date, timedelta, datetime, timezone
from app import create_app
from app.extensions import db
from app.models import (
    User, WasteRequest, CollectionUpdate, Complaint,
    Notification, EcoPoint, ActivityLog
)
from app.services.workflow_service import generate_request_code, generate_qr_data_uri
from app.models.waste_request import canonical_category


def seed():
    app = create_app()
    with app.app_context():
        if os.environ.get("ALLOW_DEMO_SEED") != "1":
            raise RuntimeError("Demo seeding requires ALLOW_DEMO_SEED=1 and an empty database.")
        db.create_all()
        if User.query.first() is not None or WasteRequest.query.first() is not None:
            raise RuntimeError("Refusing to seed a non-empty database; existing records are unchanged.")
        print("✓ Tables created")

        # ─── Users ───
        admin = User(
            full_name="EcoTrack Admin",
            email="admin@ecotrack.org",
            phone="+91 90000 00001",
            address="Admin Office, EcoTrack HQ",
            role="admin",
        )
        admin.set_password("Admin@123")

        c1 = User(
            full_name="Priya Sharma",
            email="citizen1@ecotrack.org",
            phone="+91 98765 43210",
            address="B-12, Green Avenue, Sector 14",
            role="citizen",
        )
        c1.set_password("Citizen@123")

        c2 = User(
            full_name="Rahul Verma",
            email="citizen2@ecotrack.org",
            phone="+91 87654 32109",
            address="Flat 3A, Sunrise Apartments, Tech Hub",
            role="citizen",
        )
        c2.set_password("Citizen@123")

        s1 = User(
            full_name="Amit Patel",
            email="staff1@ecotrack.org",
            phone="+91 76543 21098",
            address="Staff Quarters, Block C",
            role="staff",
        )
        s1.set_password("Staff@123")

        s2 = User(
            full_name="Sunita Rao",
            email="staff2@ecotrack.org",
            phone="+91 65432 10987",
            address="Staff Quarters, Block D",
            role="staff",
        )
        s2.set_password("Staff@123")

        db.session.add_all([admin, c1, c2, s1, s2])
        db.session.flush()
        print("✓ Users created")

        # ─── Waste Requests ───
        requests_data = [
            # (citizen, category, status, quantity, area, address, days_ago, staff, desc)
            (c1, "plastic", "completed", 8.5, "Green Avenue", "B-12 Main Gate", 15, s1, "Plastic bottles and containers"),
            (c1, "organic", "completed", 12.0, "Green Avenue", "B-12 Main Gate", 10, s1, "Kitchen waste and garden cuttings"),
            (c1, "e_waste", "in_progress", 3.0, "Green Avenue", "B-12 Main Gate", 2, s2, "Old laptop and mobile phones"),
            (c1, "paper", "assigned", 5.5, "Green Avenue", "B-12 Main Gate", 1, s1, "Old newspapers and cardboard boxes"),
            (c1, "household", "pending", 7.0, "Green Avenue", "B-12 Main Gate", 0, None, "General household waste"),
            (c2, "plastic", "completed", 4.5, "Tech Hub", "Flat 3A Entrance", 12, s2, "PET bottles from office"),
            (c2, "organic", "completed", 9.0, "Tech Hub", "Flat 3A Entrance", 7, s1, "Food waste from parties"),
            (c2, "glass", "assigned", 6.0, "Tech Hub", "Flat 3A Entrance", 1, s2, "Glass bottles and jars"),
            (c2, "construction", "pending", 25.0, "Tech Hub", "Building basement", 0, None, "Renovation debris from bathroom"),
            (c2, "household", "rejected", 3.5, "Tech Hub", "Flat 3A Entrance", 20, None, "Hazardous materials mixed in"),
        ]

        created_requests = []
        for cit, cat, status, qty, area, addr, days_ago, staff, desc in requests_data:
            req_date = date.today() - timedelta(days=days_ago) + timedelta(days=2)
            req = WasteRequest(
                citizen_id=cit.id,
                waste_category=canonical_category(cat),
                description=desc,
                quantity_kg=qty,
                collection_address=addr,
                area=area,
                preferred_date=req_date,
                time_slot="morning_9_12",
                status=status,
                request_code=generate_request_code(),
                qr_token=secrets.token_urlsafe(24),
                assigned_staff_id=staff.id if staff else None,
            )
            db.session.add(req)
            db.session.flush()

            # CollectionUpdates
            upd_pending = CollectionUpdate(
                request_id=req.id,
                updated_by_id=cit.id,
                old_status="",
                new_status="pending",
                note="Request submitted",
            )
            db.session.add(upd_pending)

            if staff and status not in ("pending",):
                upd_assign = CollectionUpdate(
                    request_id=req.id,
                    updated_by_id=admin.id,
                    old_status="pending",
                    new_status="assigned",
                    note=f"Assigned to {staff.full_name}",
                )
                db.session.add(upd_assign)

            if status in ("in_progress", "completed"):
                upd_prog = CollectionUpdate(
                    request_id=req.id,
                    updated_by_id=staff.id if staff else admin.id,
                    old_status="assigned",
                    new_status="in_progress",
                    note="Collection started",
                )
                db.session.add(upd_prog)

            if status == "completed":
                upd_done = CollectionUpdate(
                    request_id=req.id,
                    updated_by_id=staff.id if staff else admin.id,
                    old_status="in_progress",
                    new_status="completed",
                    note="Pickup completed successfully",
                )
                db.session.add(upd_done)

                # Eco Points
                ep = EcoPoint(
                    user_id=cit.id,
                    request_id=req.id,
                    points=10,
                    reason="Completed waste pickup",
                )
                db.session.add(ep)

                # Notification to citizen
                notif = Notification(
                    user_id=cit.id,
                    title="Pickup Completed",
                    message=f"Your pickup {req.request_code} has been completed! You earned 10 Eco Points.",
                )
                db.session.add(notif)

            if status == "rejected":
                upd_rej = CollectionUpdate(
                    request_id=req.id,
                    updated_by_id=admin.id,
                    old_status="pending",
                    new_status="rejected",
                    note="Hazardous materials detected in waste",
                )
                db.session.add(upd_rej)
                req.admin_notes = "Hazardous materials detected. Please separate before resubmitting."

            created_requests.append(req)

        db.session.flush()
        print("✓ Waste requests created")

        # ─── Complaints ───
        complaints_data = [
            (c1, "service_quality", "Missed pickup last Tuesday", "The staff came but left without collecting the waste saying it was too heavy.", "resolved", "We apologize for the inconvenience. Your complaint has been forwarded to the team."),
            (c2, "staff_behavior", "Staff arrived late", "The staff arrived 3 hours after the scheduled time slot without any notification.", "open", None),
            (c1, "app_issue", "Cannot track request status", "The tracking timeline is not updating even though staff confirmed pickup.", "in_review", "We are investigating this issue."),
        ]

        for cit, cat, subj, desc, status, response in complaints_data:
            comp = Complaint(
                citizen_id=cit.id,
                category=cat,
                subject=subj,
                description=desc,
                status=status,
                admin_response=response,
            )
            db.session.add(comp)

        db.session.flush()
        print("✓ Complaints created")

        # ─── Activity Logs ───
        logs = [
            (admin.id, "request_assigned", "waste_request", created_requests[0].id, f"Admin assigned request {created_requests[0].request_code} to {s1.full_name}"),
            (s1.id, "request_completed", "waste_request", created_requests[0].id, f"Staff {s1.full_name} completed pickup {created_requests[0].request_code}"),
            (c1.id, "request_created", "waste_request", created_requests[4].id, f"Citizen {c1.full_name} submitted new request"),
        ]
        for actor, action, entity, entity_id, details in logs:
            log = ActivityLog(
                actor_id=actor,
                action=action,
                entity_type=entity,
                entity_id=entity_id,
                details=details,
            )
            db.session.add(log)

        # ─── Welcome Notifications ───
        for user in [c1, c2, s1, s2]:
            welcome = Notification(
                user_id=user.id,
                title="Welcome to EcoTrack",
                message=f"Welcome to EcoTrack, {user.full_name}! Your account is ready.",
            )
            db.session.add(welcome)

        db.session.commit()
        print("✓ Database seeded successfully!")
        print()
        print("=" * 50)
        print("Demo Accounts")
        print("=" * 50)
        print(f"  Admin:    admin@ecotrack.org    / Admin@123")
        print(f"  Citizen1: citizen1@ecotrack.org / Citizen@123")
        print(f"  Citizen2: citizen2@ecotrack.org / Citizen@123")
        print(f"  Staff1:   staff1@ecotrack.org   / Staff@123")
        print(f"  Staff2:   staff2@ecotrack.org   / Staff@123")
        print("=" * 50)


if __name__ == "__main__":
    seed()
