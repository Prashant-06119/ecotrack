"""User model and role definitions."""

from datetime import datetime, timezone
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db

USER_ROLES = ("citizen", "admin", "staff")


class User(UserMixin, db.Model):
    """Application user supporting citizen, admin, and collection staff roles."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(25), nullable=False)
    address = db.Column(db.Text, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="citizen", index=True)
    is_active_account = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    submitted_requests = db.relationship(
        "WasteRequest",
        foreign_keys="WasteRequest.citizen_id",
        back_populates="citizen",
        lazy="dynamic",
    )
    assigned_requests = db.relationship(
        "WasteRequest",
        foreign_keys="WasteRequest.assigned_staff_id",
        back_populates="assigned_staff",
        lazy="dynamic",
    )
    complaints = db.relationship(
        "Complaint",
        back_populates="citizen",
        lazy="dynamic",
    )
    notifications = db.relationship(
        "Notification",
        back_populates="user",
        lazy="dynamic",
        order_by="Notification.created_at.desc()",
    )
    eco_points = db.relationship(
        "EcoPoint",
        back_populates="user",
        lazy="dynamic",
    )

    @property
    def waste_requests(self):
        """Alias for submitted_requests."""
        return self.submitted_requests

    @property
    def is_active(self) -> bool:
        """Flask-Login active status hook."""
        return self.is_active_account

    def set_password(self, raw_password: str) -> None:
        """Hash and store the user password using Werkzeug."""
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        """Verify a candidate password against the stored hash."""
        return check_password_hash(self.password_hash, raw_password)

    @property
    def total_eco_points(self) -> int:
        """Compute total Eco Points earned by this user."""
        total = (
            db.session.query(db.func.coalesce(db.func.sum(EcoPoint.points), 0))
            .filter(EcoPoint.user_id == self.id)
            .scalar()
        )
        return int(total or 0)

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role})>"


from app.models.notification import EcoPoint  # noqa: E402, F401
