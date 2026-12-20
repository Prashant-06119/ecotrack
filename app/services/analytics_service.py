"""Database-backed analytics and CSV reporting service."""

import csv
import io
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import func

from app.extensions import db
from app.models.waste_request import category_values, canonical_category
from app.models import Complaint, User, WasteRequest


def get_public_impact_stats() -> dict:
    """Aggregate live platform impact numbers for the public landing page."""
    total_requests = WasteRequest.query.count()
    completed_requests = WasteRequest.query.filter_by(status="completed").count()
    pending_requests = WasteRequest.query.filter_by(status="pending").count()
    total_kg = (
        db.session.query(func.coalesce(func.sum(WasteRequest.quantity_kg), 0.0))
        .filter(WasteRequest.status == "completed")
        .scalar()
    )
    active_citizens = User.query.filter_by(role="citizen", is_active_account=True).count()
    active_staff = User.query.filter_by(role="staff", is_active_account=True).count()
    rounded_kg = round(float(total_kg or 0.0), 1)
    return {
        "total_requests": total_requests,
        "completed_requests": completed_requests,
        "total_completed": completed_requests,
        "pending_requests": pending_requests,
        "total_kg_collected": rounded_kg,
        "total_waste_kg": rounded_kg,
        "active_citizens": active_citizens,
        "total_citizens": active_citizens,
        "active_staff": active_staff,
    }


def get_admin_kpis() -> dict:
    """Compute real-time KPIs for the Admin Dashboard."""
    total_citizens = User.query.filter_by(role="citizen").count()
    total_requests = WasteRequest.query.count()
    pending_requests = WasteRequest.query.filter_by(status="pending").count()
    assigned_requests = WasteRequest.query.filter(
        WasteRequest.status.in_(["assigned", "in_progress"])
    ).count()
    completed_collections = WasteRequest.query.filter_by(status="completed").count()
    active_complaints = Complaint.query.filter(
        Complaint.status.in_(["open", "in_review", "under_review"])
    ).count()
    total_waste_kg = (
        db.session.query(func.coalesce(func.sum(WasteRequest.quantity_kg), 0.0))
        .filter(WasteRequest.status == "completed")
        .scalar()
    )

    return {
        "total_citizens": total_citizens,
        "total_requests": total_requests,
        "pending_requests": pending_requests,
        "pending": pending_requests,
        "assigned_requests": assigned_requests,
        "assigned": assigned_requests,
        "completed_collections": completed_collections,
        "completed": completed_collections,
        "active_complaints": active_complaints,
        "total_waste_kg": round(float(total_waste_kg or 0.0), 1),
    }


def get_admin_chart_data() -> dict:
    """Build Chart.js datasets from actual database records (compatible with MySQL & SQLite)."""
    requests = WasteRequest.query.order_by(WasteRequest.created_at.asc()).all()

    # 1. Monthly Collection Activity (last 6 months or all available months)
    monthly_counts: dict[str, int] = defaultdict(int)
    monthly_completed: dict[str, int] = defaultdict(int)
    monthly_kg: dict[str, float] = defaultdict(float)
    for req in requests:
        if req.created_at:
            key = req.created_at.strftime("%b %Y")
            monthly_counts[key] += 1
            if req.status == "completed":
                monthly_completed[key] += 1
                monthly_kg[key] += float(req.quantity_kg or 0.0)

    month_labels = list(monthly_counts.keys())[-6:]
    monthly = {
        "labels": month_labels or ["No Data"],
        "requests": [monthly_counts[m] for m in month_labels] if month_labels else [0],
        "completed": [monthly_completed[m] for m in month_labels] if month_labels else [0],
        "kg": [round(monthly_kg[m], 1) for m in month_labels] if month_labels else [0],
    }

    # 2. Waste Category Distribution
    cat_counts: dict[str, int] = defaultdict(int)
    for req in requests:
        cat_counts[canonical_category(req.category)] += 1
    sorted_cats = sorted(cat_counts.items(), key=lambda x: x[1], reverse=True)
    categories = {
        "labels": [c[0] for c in sorted_cats] or ["No Requests"],
        "values": [c[1] for c in sorted_cats] or [0],
    }

    # 3. Pending vs Completed (and other statuses)
    status_order = ["pending", "assigned", "in_progress", "completed", "rejected", "cancelled"]
    status_counts = {s: 0 for s in status_order}
    for req in requests:
        if req.status in status_counts:
            status_counts[req.status] += 1
    status = {
        "labels": [s.replace("_", " ").title() for s in status_order],
        "values": [status_counts[s] for s in status_order],
    }

    # 4. Area-wise Waste Collection (kg & count, sorted descending)
    area_kg: dict[str, float] = defaultdict(float)
    for req in requests:
        if req.status == "completed":
            area_kg[req.area] += float(req.quantity_kg or 0.0)
    sorted_areas = sorted(area_kg.items(), key=lambda x: x[1], reverse=True)[:8]
    areas = {
        "labels": [a[0] for a in sorted_areas] or ["No Areas"],
        "values": [round(a[1], 1) for a in sorted_areas] or [0],
    }

    return {
        "monthly": monthly,
        "monthly_activity": monthly,
        "categories": categories,
        "category_distribution": categories,
        "status": status,
        "status_breakdown": status,
        "areas": areas,
        "area_collection": areas,
    }


def build_report_data(period: str = "all", category_filter: str = "") -> tuple[list[WasteRequest], dict]:
    """Filter waste requests by reporting period and category, and compute summary aggregates."""
    now = datetime.now(timezone.utc)
    query = WasteRequest.query

    if period == "daily":
        cutoff = now - timedelta(days=1)
        query = query.filter(WasteRequest.created_at >= cutoff)
    elif period == "weekly":
        cutoff = now - timedelta(days=7)
        query = query.filter(WasteRequest.created_at >= cutoff)
    elif period == "monthly":
        cutoff = now - timedelta(days=30)
        query = query.filter(WasteRequest.created_at >= cutoff)

    if category_filter:
        query = query.filter(WasteRequest.category.in_(category_values(category_filter)))

    records = query.order_by(WasteRequest.created_at.desc()).all()

    by_category: dict[str, dict] = defaultdict(lambda: {"count": 0, "kg": 0.0})
    by_area: dict[str, dict] = defaultdict(lambda: {"count": 0, "kg": 0.0})
    for r in records:
        category = canonical_category(r.category)
        by_category[category]["count"] += 1
        by_area[r.area]["count"] += 1
        if r.status == "completed":
            by_category[category]["kg"] += float(r.quantity_kg or 0.0)
            by_area[r.area]["kg"] += float(r.quantity_kg or 0.0)

    summary = {
        "total_count": len(records),
        "completed_count": sum(1 for r in records if r.status == "completed"),
        "total_kg": round(sum(float(r.quantity_kg or 0.0) for r in records if r.status == "completed"), 1),
        "requested_kg": round(sum(float(r.quantity_kg or 0.0) for r in records), 1),
        "by_category": dict(sorted(by_category.items(), key=lambda x: x[1]["kg"], reverse=True)),
        "by_area": dict(sorted(by_area.items(), key=lambda x: x[1]["kg"], reverse=True)),
    }
    return records, summary


def export_requests_csv(records: list[WasteRequest]) -> str:
    """Serialize waste request records to a CSV string."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Request Code",
            "Citizen",
            "Category",
            "Quantity (kg)",
            "Area",
            "Address",
            "Preferred Date",
            "Time Slot",
            "Status",
            "Assigned Staff",
            "Created At",
        ]
    )
    for r in records:
        writer.writerow(
            [
                r.request_code,
                r.citizen.full_name if r.citizen else "",
                r.category,
                r.quantity_kg,
                r.area,
                r.address,
                r.preferred_date.isoformat() if r.preferred_date else "",
                r.preferred_slot,
                r.status,
                r.assigned_staff.full_name if r.assigned_staff else "Unassigned",
                r.created_at.strftime("%Y-%m-%d %H:%M") if r.created_at else "",
            ]
        )
    return output.getvalue()
