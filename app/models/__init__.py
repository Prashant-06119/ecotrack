"""SQLAlchemy models export."""

from app.models.user import USER_ROLES, User
from app.models.waste_request import (
    REQUEST_STATUSES,
    TIME_SLOTS,
    WASTE_CATEGORIES,
    CollectionUpdate,
    WasteRequest,
)
from app.models.complaint import COMPLAINT_CATEGORIES, COMPLAINT_STATUSES, Complaint
from app.models.notification import ActivityLog, EcoPoint, Notification
from app.models.tracking import TRACKING_STATUSES, TruckLocation

__all__ = [
    "USER_ROLES",
    "User",
    "WASTE_CATEGORIES",
    "TIME_SLOTS",
    "REQUEST_STATUSES",
    "WasteRequest",
    "CollectionUpdate",
    "COMPLAINT_CATEGORIES",
    "COMPLAINT_STATUSES",
    "Complaint",
    "Notification",
    "EcoPoint",
    "ActivityLog",
    "TRACKING_STATUSES",
    "TruckLocation",
]
