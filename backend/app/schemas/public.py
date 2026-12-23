"""Schemas for SunTrack public website company discovery and enquiry submission."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class PublicCompanyCardOut(BaseModel):
    """Publicly safe solar company summary for listing cards."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    location: str
    short_description: str
    services: List[str]
    installation_types: List[str]
    logo_url: Optional[str] = None
    created_at: datetime


class PublicCompanyDetailOut(PublicCompanyCardOut):
    """Publicly safe solar company profile details."""

    about: str
    email: str
    contact: str
    address: str


class PublicEnquiryCreatePayload(BaseModel):
    """Validated public enquiry submission fields."""

    company_id: str = Field(..., min_length=2, max_length=64)
    customer_name: str = Field(..., min_length=2, max_length=160)
    customer_contact: str = Field(..., min_length=7, max_length=40)
    customer_email: EmailStr
    site_location: str = Field(..., min_length=2, max_length=150)
    site_address: str = Field(..., min_length=5, max_length=1000)
    solar_requirement: str = Field(default="Residential", min_length=2, max_length=120)
    system_capacity: float = Field(..., gt=0, le=100000)
    monthly_bill: Optional[float] = Field(default=None, ge=0, le=100000000)
    notes: str = Field(default="", max_length=2000)

    @field_validator(
        "company_id",
        "customer_name",
        "site_location",
        "site_address",
        "solar_requirement",
        mode="before",
    )
    @classmethod
    def strip_required_text(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Field cannot be blank.")
            return cleaned
        return value

    @field_validator("customer_email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("customer_contact")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        cleaned = value.strip()
        digits = "".join(ch for ch in cleaned if ch.isdigit())
        if len(digits) < 10:
            raise ValueError("Mobile number must contain at least 10 digits.")
        return cleaned

    @field_validator("notes", mode="before")
    @classmethod
    def clean_notes(cls, value: object) -> str:
        if value is None:
            return ""
        return str(value).strip()


class PublicEnquiryCreateResponse(BaseModel):
    """Response returned after successful public enquiry submission."""

    reference_id: str
    enquiry_id: str
    company_id: str
    company_name: str
    customer_id: str
    access_token: str
    customer_access_path: str
    status: str
    enquiry_date: str
    photos: List[str]
    message: str
