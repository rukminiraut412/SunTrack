"""Schemas for complete Customer Portal overview, profile, enquiries, visits, projects, and contact (Module 10)."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.notification import NotificationOut
from app.schemas.payment import CustomerPaymentSummaryOut
from app.schemas.public import PublicCompanyDetailOut


class CustomerPortalProfileInfoOut(BaseModel):
    """Non-sensitive authenticated customer profile (never exposes access_token)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    name: str
    contact: str
    email: str
    address: str
    location: str
    created_date: str


class CustomerPortalProfileResponse(BaseModel):
    """Customer profile bundled with selected solar company contact details."""

    customer: CustomerPortalProfileInfoOut
    company: PublicCompanyDetailOut


class CustomerEnquiryOut(BaseModel):
    """Customer-facing solar enquiry details."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    customer_id: Optional[str] = None
    solar_requirement: str
    system_capacity: float
    site_location: str
    site_address: str
    monthly_bill: Optional[float] = None
    enquiry_date: str
    status: str
    notes: str
    photos: List[str]
    source: str
    created_at: datetime
    updated_at: datetime


class CustomerContactMessageRequest(BaseModel):
    """Message sent from customer portal to the selected solar company."""

    subject: str = Field(..., min_length=2, max_length=160)
    message: str = Field(..., min_length=2, max_length=2000)

    @field_validator("subject", "message", mode="before")
    @classmethod
    def strip_required(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Field cannot be blank.")
            return cleaned
        return value


class CustomerPortalOverviewOut(BaseModel):
    """High-level overview dashboard for the authenticated customer."""

    customer: CustomerPortalProfileInfoOut
    company: PublicCompanyDetailOut
    enquiry_count: int
    latest_enquiry_status: Optional[str] = None
    site_visit_count: int
    latest_site_visit_status: Optional[str] = None
    quotation_count: int
    latest_quotation_status: Optional[str] = None
    project_count: int
    latest_project_status: Optional[str] = None
    latest_project_progress: int = 0
    payment_summary: CustomerPaymentSummaryOut
    unread_notifications: int
    recent_updates: List[NotificationOut]
