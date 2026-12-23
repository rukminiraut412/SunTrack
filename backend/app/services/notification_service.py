"""Notification creation, history queries, read/unread management, and announcements (Module 8)."""

from __future__ import annotations

import uuid
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.security import (
    AuthPrincipal,
    assert_company_ownership,
    assert_customer_ownership,
)
from app.models.customer import Customer
from app.models.payment import Notification
from app.schemas.notification import (
    CustomerAnnouncementRequest,
    NotificationOut,
    NotificationUnreadCountOut,
)


def record_notification(
    db: Session,
    *,
    company_id: str,
    audience: str,
    category: str,
    title: str,
    message: str,
    customer_id: Optional[str] = None,
    entity_type: str = "",
    entity_id: str = "",
) -> Notification:
    """Add a Notification row to the current DB session (caller commits transaction).

    Deduplicates identical unread notifications in both the active session and DB.
    """
    clean_title = title[:255]
    clean_entity_type = entity_type[:64]
    clean_entity_id = entity_id[:64]

    for pending in db.new:
        if (
            isinstance(pending, Notification)
            and pending.company_id == company_id
            and pending.customer_id == customer_id
            and pending.audience == audience
            and pending.category == category
            and pending.entity_type == clean_entity_type
            and pending.entity_id == clean_entity_id
            and pending.title == clean_title
            and pending.message == message
            and not pending.is_read
        ):
            return pending

    existing_stmt = select(Notification).where(
        Notification.company_id == company_id,
        Notification.audience == audience,
        Notification.category == category,
        Notification.entity_type == clean_entity_type,
        Notification.entity_id == clean_entity_id,
        Notification.title == clean_title,
        Notification.message == message,
        Notification.is_read.is_(False),
    )
    if customer_id is None:
        existing_stmt = existing_stmt.where(Notification.customer_id.is_(None))
    else:
        existing_stmt = existing_stmt.where(Notification.customer_id == customer_id)

    existing = db.scalar(existing_stmt)
    if existing is not None:
        return existing

    notif = Notification(
        id=f"ntf-{uuid.uuid4().hex[:12]}",
        company_id=company_id,
        customer_id=customer_id,
        audience=audience,
        category=category,
        title=clean_title,
        message=message,
        is_read=False,
        entity_type=clean_entity_type,
        entity_id=clean_entity_id,
    )
    db.add(notif)
    return notif


def list_company_notifications(
    db: Session,
    principal: AuthPrincipal,
    unread_only: bool = False,
    category: Optional[str] = None,
    customer_id: Optional[str] = None,
) -> List[NotificationOut]:
    """List company admin notifications strictly for the authenticated company."""
    stmt = (
        select(Notification)
        .where(
            Notification.company_id == principal.company_id,
            Notification.audience == "company_admin",
        )
        .order_by(Notification.created_at.desc(), Notification.id.desc())
    )
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    if category and category.strip() and category.strip().lower() != "all":
        stmt = stmt.where(Notification.category == category.strip())
    if customer_id and customer_id.strip():
        stmt = stmt.where(Notification.customer_id == customer_id.strip())

    return [NotificationOut.model_validate(n) for n in db.scalars(stmt).all()]


def get_company_unread_count(
    db: Session,
    principal: AuthPrincipal,
) -> NotificationUnreadCountOut:
    count = (
        db.scalar(
            select(func.count(Notification.id)).where(
                Notification.company_id == principal.company_id,
                Notification.audience == "company_admin",
                Notification.is_read.is_(False),
            )
        )
        or 0
    )
    return NotificationUnreadCountOut(unread_count=int(count))


def mark_company_notification_read(
    db: Session,
    principal: AuthPrincipal,
    notification_id: str,
) -> NotificationOut:
    notif = db.scalar(select(Notification).where(Notification.id == notification_id))
    if notif is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found.",
        )
    assert_company_ownership(principal, notif.company_id)
    if notif.audience != "company_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot modify customer-audience notification as admin read state.",
        )

    notif.is_read = True
    try:
        db.commit()
        db.refresh(notif)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to mark notification read.",
        ) from exc
    return NotificationOut.model_validate(notif)


def mark_all_company_notifications_read(
    db: Session,
    principal: AuthPrincipal,
) -> dict[str, int | str]:
    try:
        res = db.execute(
            update(Notification)
            .where(
                Notification.company_id == principal.company_id,
                Notification.audience == "company_admin",
                Notification.is_read.is_(False),
            )
            .values(is_read=True)
        )
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to mark notifications read.",
        ) from exc
    return {"message": "All company notifications marked as read.", "updated_count": int(res.rowcount or 0)}


def publish_customer_announcement(
    db: Session,
    principal: AuthPrincipal,
    payload: CustomerAnnouncementRequest,
) -> NotificationOut:
    """Allow company admin to post an announcement/update directly to one customer."""
    customer = db.scalar(select(Customer).where(Customer.id == payload.customer_id))
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found.",
        )
    assert_company_ownership(principal, customer.company_id)

    notif = record_notification(
        db,
        company_id=principal.company_id,
        customer_id=customer.id,
        audience="customer",
        category=payload.category,
        title=payload.title,
        message=payload.message,
        entity_type="customer",
        entity_id=customer.id,
    )
    try:
        db.commit()
        db.refresh(notif)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to publish customer announcement.",
        ) from exc
    return NotificationOut.model_validate(notif)


# --- Customer Portal notifications ---


def list_customer_notifications(
    db: Session,
    principal: AuthPrincipal,
    unread_only: bool = False,
    category: Optional[str] = None,
) -> List[NotificationOut]:
    stmt = (
        select(Notification)
        .where(
            Notification.company_id == principal.company_id,
            Notification.customer_id == principal.customer_id,
            Notification.audience == "customer",
        )
        .order_by(Notification.created_at.desc(), Notification.id.desc())
    )
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    if category and category.strip() and category.strip().lower() != "all":
        stmt = stmt.where(Notification.category == category.strip())
    return [NotificationOut.model_validate(n) for n in db.scalars(stmt).all()]


def get_customer_unread_count(
    db: Session,
    principal: AuthPrincipal,
) -> NotificationUnreadCountOut:
    count = (
        db.scalar(
            select(func.count(Notification.id)).where(
                Notification.company_id == principal.company_id,
                Notification.customer_id == principal.customer_id,
                Notification.audience == "customer",
                Notification.is_read.is_(False),
            )
        )
        or 0
    )
    return NotificationUnreadCountOut(unread_count=int(count))


def mark_customer_notification_read(
    db: Session,
    principal: AuthPrincipal,
    notification_id: str,
) -> NotificationOut:
    notif = db.scalar(select(Notification).where(Notification.id == notification_id))
    if notif is None or notif.customer_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found.",
        )
    assert_customer_ownership(principal, notif.company_id, notif.customer_id)
    if notif.audience != "customer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied.",
        )

    notif.is_read = True
    try:
        db.commit()
        db.refresh(notif)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to mark notification read.",
        ) from exc
    return NotificationOut.model_validate(notif)


def mark_all_customer_notifications_read(
    db: Session,
    principal: AuthPrincipal,
) -> dict[str, int | str]:
    try:
        res = db.execute(
            update(Notification)
            .where(
                Notification.company_id == principal.company_id,
                Notification.customer_id == principal.customer_id,
                Notification.audience == "customer",
                Notification.is_read.is_(False),
            )
            .values(is_read=True)
        )
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to mark notifications read.",
        ) from exc
    return {"message": "All customer notifications marked as read.", "updated_count": int(res.rowcount or 0)}
