"""Schemas for Company Admin and Customer Portal Notifications (Module 8)."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class NotificationOut(BaseModel):
    """Notification record returned to company admins or customers."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    customer_id: Optional[str] = None
    audience: str
    category: str
    title: str
    message: str
    is_read: bool
    entity_type: str = ""
    entity_id: str = ""
    created_at: datetime
    updated_at: datetime


class NotificationUnreadCountOut(BaseModel):
    """Unread notification count summary."""

    unread_count: int


class CustomerAnnouncementRequest(BaseModel):
    """Company admin request to send a custom update/announcement to a customer."""

    customer_id: str = Field(..., min_length=2, max_length=64)
    category: str = Field(default="Announcement", min_length=2, max_length=64)
    title: str = Field(..., min_length=2, max_length=255)
    message: str = Field(..., min_length=2, max_length=2000)

    @field_validator("category", "title", "message", mode="before")
    @classmethod
    def strip_required(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Field cannot be blank.")
            return cleaned
        return value
