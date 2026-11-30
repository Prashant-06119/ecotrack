"""Notification, EcoPoint, and ActivityLog models."""

from datetime import datetime, timezone

from app.extensions import db


class Notification(db.Model):
    """In-app notifications for citizens, staff, and admins."""

    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False, index=True
    )
    title = db.Column(db.String(140), nullable=False)
    message = db.Column(db.Text, nullable=False)
    link = db.Column(db.String(255), nullable=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    user = db.relationship("User", back_populates="notifications")

    def __repr__(self) -> str:
        return f"<Notification #{self.id} user={self.user_id} read={self.is_read}>"


class EcoPoint(db.Model):
    """Eco Points ledger awarded automatically for completed pickups."""

    __tablename__ = "eco_points"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False, index=True
    )
    request_id = db.Column(
        db.Integer, db.ForeignKey("waste_requests.id"), nullable=True, unique=True
    )
    points = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.String(200), nullable=False)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    user = db.relationship("User", back_populates="eco_points")
    waste_request = db.relationship("WasteRequest")

    def __repr__(self) -> str:
        return f"<EcoPoint user={self.user_id} +{self.points}>"


class ActivityLog(db.Model):
    """System-wide audit log for admin visibility."""

    __tablename__ = "activity_logs"

    id = db.Column(db.Integer, primary_key=True)
    actor_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=True, index=True
    )
    action = db.Column(db.String(80), nullable=False, index=True)
    entity_type = db.Column(db.String(50), nullable=False)
    entity_id = db.Column(db.Integer, nullable=True)
    details = db.Column(db.Text, nullable=False)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    actor = db.relationship("User")

    def __repr__(self) -> str:
        return f"<ActivityLog {self.action} {self.entity_type}#{self.entity_id}>"
