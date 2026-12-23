"""Schemas for Company Admin customer management APIs (Module 1)."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class CustomerCreateRequest(BaseModel):
    """Payload to create a customer within the authenticated company."""

    name: str = Field(..., min_length=2, max_length=180)
    contact: str = Field(..., min_length=7, max_length=40)
    email: EmailStr
    address: str = Field(..., min_length=5, max_length=1000)
    location: str = Field(..., min_length=2, max_length=150)
    created_date: Optional[str] = Field(default=None, max_length=32)

    @field_validator("name", "address", "location", mode="before")
    @classmethod
    def strip_required(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Field cannot be blank.")
            return cleaned
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("contact")
    @classmethod
    def validate_contact(cls, value: str) -> str:
        cleaned = value.strip()
        digits = "".join(ch for ch in cleaned if ch.isdigit())
        if len(digits) < 10:
            raise ValueError("Contact number must contain at least 10 digits.")
        return cleaned


class CustomerUpdateRequest(BaseModel):
    """Payload to update an existing company customer's profile."""

    name: Optional[str] = Field(default=None, min_length=2, max_length=180)
    contact: Optional[str] = Field(default=None, min_length=7, max_length=40)
    email: Optional[EmailStr] = None
    address: Optional[str] = Field(default=None, min_length=5, max_length=1000)
    location: Optional[str] = Field(default=None, min_length=2, max_length=150)

    @field_validator("name", "address", "location", mode="before")
    @classmethod
    def strip_optional(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Field cannot be blank.")
            return cleaned
        return value

    @field_validator("email")
    @classmethod
    def normalize_optional_email(cls, value: Optional[EmailStr]) -> Optional[str]:
        if value is None:
            return None
        return str(value).strip().lower()

    @field_validator("contact")
    @classmethod
    def validate_optional_contact(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        digits = "".join(ch for ch in cleaned if ch.isdigit())
        if len(digits) < 10:
            raise ValueError("Contact number must contain at least 10 digits.")
        return cleaned


class CustomerEnquirySummaryOut(BaseModel):
    """Summary of an enquiry linked to a customer (never exposes sensitive tokens)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    solar_requirement: str
    system_capacity: float
    site_location: str
    site_address: str
    monthly_bill: Optional[float] = None
    enquiry_date: str
    status: str
    source: str


class CustomerOut(BaseModel):
    """Company customer record (excludes customer access_token)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    name: str
    contact: str
    email: str
    address: str
    location: str
    created_date: str
    is_active: bool = True
    enquiry_count: int = 0
    created_at: datetime
    updated_at: datetime


class CustomerDetailOut(CustomerOut):
    """Detailed customer profile with enquiry history and related counts."""

    enquiries: List[CustomerEnquirySummaryOut] = []
    quotation_count: int = 0
    project_count: int = 0
