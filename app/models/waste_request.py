"""Waste collection request and status history models."""

from datetime import datetime, timezone

from app.extensions import db

WASTE_CATEGORIES = (
    "Household Waste",
    "Plastic Waste",
    "Organic Waste",
    "E-Waste",
    "Paper Waste",
    "Glass Waste",
    "Construction Waste",
    "Other",
)

CATEGORY_LEGACY = dict(zip(WASTE_CATEGORIES, (
    "household", "plastic", "organic", "e_waste", "paper", "glass", "construction", "other"
)))


def canonical_category(category: str) -> str:
    for name, slug in CATEGORY_LEGACY.items():
        if category.casefold() in (name.casefold(), slug):
            return name
    return category


def category_values(category: str) -> tuple[str, ...]:
    name = canonical_category(category)
    return (name, CATEGORY_LEGACY[name]) if name in CATEGORY_LEGACY else (category,)


TIME_SLOTS = (
    "08:00 AM - 10:00 AM",
    "10:00 AM - 12:00 PM",
    "02:00 PM - 04:00 PM",
    "04:00 PM - 06:00 PM",
)

REQUEST_STATUSES = (
    "pending",
    "assigned",
    "in_progress",
    "completed",
    "rejected",
    "cancelled",
)


class WasteRequest(db.Model):
    """Citizen waste pickup request with staff assignment and QR tracking."""

    __tablename__ = "waste_requests"

    id = db.Column(db.Integer, primary_key=True)
    request_code = db.Column(db.String(24), unique=True, nullable=False, index=True)
    qr_token = db.Column(db.String(64), unique=True, nullable=False, index=True)

    citizen_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False, index=True
    )
    assigned_staff_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=True, index=True
    )

    category = db.Column(db.String(60), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    quantity_kg = db.Column(db.Float, nullable=False)
    address = db.Column(db.Text, nullable=False)
    area = db.Column(db.String(100), nullable=False, index=True)
    pickup_lat = db.Column(db.Float, nullable=True)
    pickup_lng = db.Column(db.Float, nullable=True)
    preferred_date = db.Column(db.Date, nullable=False)
    preferred_slot = db.Column(db.String(40), nullable=False)
    instructions = db.Column(db.Text, nullable=True)

    status = db.Column(db.String(24), nullable=False, default="pending", index=True)
    admin_notes = db.Column(db.Text, nullable=True)
    completion_notes = db.Column(db.Text, nullable=True)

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

    # Relationships
    citizen = db.relationship(
        "User",
        foreign_keys=[citizen_id],
        back_populates="submitted_requests",
    )
    assigned_staff = db.relationship(
        "User",
        foreign_keys=[assigned_staff_id],
        back_populates="assigned_requests",
    )
    updates = db.relationship(
        "CollectionUpdate",
        back_populates="waste_request",
        order_by="CollectionUpdate.created_at.asc()",
        cascade="all, delete-orphan",
    )
    truck_locations = db.relationship(
        "TruckLocation",
        back_populates="waste_request",
        order_by="TruckLocation.created_at.desc()",
        cascade="all, delete-orphan",
    )

    @property
    def waste_category(self) -> str:
        """Alias for category for template compatibility."""
        return self.category

    @waste_category.setter
    def waste_category(self, val: str) -> None:
        self.category = val

    @property
    def time_slot(self) -> str:
        """Alias for preferred_slot for template compatibility."""
        return self.preferred_slot

    @time_slot.setter
    def time_slot(self, val: str) -> None:
        self.preferred_slot = val

    @property
    def collection_address(self) -> str:
        """Alias for address for template compatibility."""
        return self.address

    @collection_address.setter
    def collection_address(self, val: str) -> None:
        self.address = val

    @property
    def additional_instructions(self) -> str | None:
        """Alias for instructions for template compatibility."""
        return self.instructions

    @additional_instructions.setter
    def additional_instructions(self, val: str | None) -> None:
        self.instructions = val

    def __repr__(self) -> str:
        return f"<WasteRequest {self.request_code} [{self.status}]>"


class CollectionUpdate(db.Model):
    """Audit trail of every status change on a waste collection request."""

    __tablename__ = "collection_updates"

    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(
        db.Integer, db.ForeignKey("waste_requests.id"), nullable=False, index=True
    )
    updated_by_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False
    )
    old_status = db.Column(db.String(24), nullable=True)
    new_status = db.Column(db.String(24), nullable=False)
    note = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    waste_request = db.relationship("WasteRequest", back_populates="updates")
    updated_by = db.relationship("User")

    def __repr__(self) -> str:
        return f"<CollectionUpdate req={self.request_id} {self.old_status}->{self.new_status}>"
