"""Citizen complaint model."""

from datetime import datetime, timezone

from app.extensions import db

COMPLAINT_CATEGORIES = (
    "Missed Pickup",
    "Overflowing Bin",
    "Improper Disposal",
    "Staff Conduct",
    "Delayed Assignment",
    "Other",
)

COMPLAINT_STATUSES = ("open", "in_review", "resolved")


class Complaint(db.Model):
    """Citizen complaints and admin resolution responses."""

    __tablename__ = "complaints"

    id = db.Column(db.Integer, primary_key=True)
    citizen_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False, index=True
    )
    category = db.Column(db.String(60), nullable=False, index=True)
    subject = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(24), nullable=False, default="open", index=True)
    admin_response = db.Column(db.Text, nullable=True)

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    citizen = db.relationship("User", back_populates="complaints")

    def __repr__(self) -> str:
        return f"<Complaint #{self.id} [{self.status}]>"
