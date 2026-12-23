"""Company Admin notifications and announcement endpoints (Module 8)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.security import AuthPrincipal, require_company_admin
from app.database.connection import get_db
from app.schemas.notification import (
    CustomerAnnouncementRequest,
    NotificationOut,
    NotificationUnreadCountOut,
)
from app.services.notification_service import (
    get_company_unread_count,
    list_company_notifications,
    mark_all_company_notifications_read,
    mark_company_notification_read,
    publish_customer_announcement,
)

router = APIRouter(prefix="/api/company/notifications", tags=["Company Notifications"])


@router.get("", response_model=List[NotificationOut])
def get_notifications(
    unread_only: bool = Query(default=False),
    category: Optional[str] = Query(default=None, max_length=64),
    customer_id: Optional[str] = Query(default=None, max_length=64),
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> List[NotificationOut]:
    """List notifications belonging strictly to the authenticated company admin workspace."""
    return list_company_notifications(
        db,
        principal=principal,
        unread_only=unread_only,
        category=category,
        customer_id=customer_id,
    )


@router.get("/unread-count", response_model=NotificationUnreadCountOut)
def get_unread_count(
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> NotificationUnreadCountOut:
    """Return unread company admin notification count."""
    return get_company_unread_count(db, principal=principal)


@router.patch("/read-all")
def patch_read_all_notifications(
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> dict[str, int | str]:
    """Mark all company admin notifications as read."""
    return mark_all_company_notifications_read(db, principal=principal)


@router.patch("/{notification_id}/read", response_model=NotificationOut)
def patch_notification_read(
    notification_id: str,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> NotificationOut:
    """Mark a single company notification as read."""
    return mark_company_notification_read(
        db, principal=principal, notification_id=notification_id
    )


@router.post(
    "/announce",
    response_model=NotificationOut,
    status_code=status.HTTP_201_CREATED,
)
def post_customer_announcement(
    payload: CustomerAnnouncementRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> NotificationOut:
    """Publish a customer-visible announcement or important update."""
    return publish_customer_announcement(db, principal=principal, payload=payload)
