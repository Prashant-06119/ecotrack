"""Real-time GPS truck location tracking model."""

from datetime import datetime, timezone

from app.extensions import db

TRACKING_STATUSES = (
    "active",
    "paused",
    "completed",
    "stopped",
)


class TruckLocation(db.Model):
    """Stores real-time GPS coordinates sent by collection staff during active pickups."""

    __tablename__ = "truck_locations"
    __table_args__ = (
        db.Index("ix_truck_loc_req_created", "request_id", "created_at"),
        db.Index("ix_truck_loc_staff_active", "staff_id", "is_active"),
    )

    id = db.Column(db.Integer, primary_key=True)
    staff_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False, index=True
    )
    request_id = db.Column(
        db.Integer, db.ForeignKey("waste_requests.id"), nullable=False, index=True
    )
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    accuracy_meters = db.Column(db.Float, nullable=True)
    tracking_status = db.Column(
        db.String(32), nullable=False, default="active", index=True
    )
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    # Relationships
    staff = db.relationship("User", foreign_keys=[staff_id])
    waste_request = db.relationship(
        "WasteRequest",
        foreign_keys=[request_id],
        back_populates="truck_locations",
    )

    def to_dict(self) -> dict:
        """Serialize location record for JSON API responses."""
        ts = self.created_at
        if ts and ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        return {
            "id": self.id,
            "staff_id": self.staff_id,
            "staff_name": self.staff.full_name if self.staff else None,
            "request_id": self.request_id,
            "request_code": self.waste_request.request_code if self.waste_request else None,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "accuracy_meters": self.accuracy_meters,
            "tracking_status": self.tracking_status,
            "is_active": self.is_active,
            "timestamp": ts.isoformat() if ts else None,
        }

    def __repr__(self) -> str:
        return f"<TruckLocation req={self.request_id} ({self.latitude:.5f}, {self.longitude:.5f}) [{self.tracking_status}]>"
