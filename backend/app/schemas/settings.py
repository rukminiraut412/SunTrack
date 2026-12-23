"""Schemas for Company Settings, profile, payment configuration, and password change (Module 9)."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class CompanyProfileSettingsOut(BaseModel):
    """Company business profile configuration."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    location: str
    email: str
    contact: str
    address: str
    short_description: str
    about: str
    services: List[str]
    installation_types: List[str]
    logo_url: Optional[str] = None
    is_active: bool
    updated_at: datetime


class CompanyProfileSettingsUpdateRequest(BaseModel):
    """Update company profile, location, services, and public availability."""

    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    location: Optional[str] = Field(default=None, min_length=2, max_length=120)
    email: Optional[EmailStr] = None
    contact: Optional[str] = Field(default=None, min_length=7, max_length=40)
    address: Optional[str] = Field(default=None, min_length=5, max_length=1000)
    short_description: Optional[str] = Field(default=None, max_length=1000)
    about: Optional[str] = Field(default=None, max_length=3000)
    services: Optional[List[str]] = None
    installation_types: Optional[List[str]] = None
    is_active: Optional[bool] = None

    @field_validator("name", "location", "address", mode="before")
    @classmethod
    def strip_non_blank(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Field cannot be blank.")
            return cleaned
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: Optional[EmailStr]) -> Optional[str]:
        if value is None:
            return None
        return str(value).strip().lower()

    @field_validator("contact")
    @classmethod
    def validate_contact(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        digits = "".join(ch for ch in cleaned if ch.isdigit())
        if len(digits) < 10:
            raise ValueError("Contact number must contain at least 10 digits.")
        return cleaned


class CompanyPaymentSettingsOut(BaseModel):
    """Manual UPI and bank transfer details for a solar company."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    upi_id: str
    account_holder_name: str
    bank_name: str
    account_number: str
    ifsc_code: str
    instructions: str
    updated_at: datetime


class CompanyPaymentSettingsUpdateRequest(BaseModel):
    """Update company manual payment instructions and bank/UPI details."""

    upi_id: str = Field(..., min_length=3, max_length=150)
    account_holder_name: str = Field(..., min_length=2, max_length=180)
    bank_name: str = Field(..., min_length=2, max_length=180)
    account_number: str = Field(..., min_length=4, max_length=64)
    ifsc_code: str = Field(..., min_length=4, max_length=32)
    instructions: str = Field(default="", max_length=2000)

    @field_validator(
        "upi_id",
        "account_holder_name",
        "bank_name",
        "account_number",
        "ifsc_code",
        mode="before",
    )
    @classmethod
    def strip_required(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Field cannot be blank.")
            return cleaned
        return value

    @field_validator("ifsc_code")
    @classmethod
    def normalize_ifsc(cls, value: str) -> str:
        return value.strip().upper()


class AdminUserProfileOut(BaseModel):
    """Authenticated company admin user profile (excludes password_hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    name: str
    email: str
    contact: str
    role: str
    is_active: bool


class AdminUserProfileUpdateRequest(BaseModel):
    """Update authenticated company admin profile."""

    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    email: Optional[EmailStr] = None
    contact: Optional[str] = Field(default=None, min_length=7, max_length=40)
    role: Optional[str] = Field(default=None, min_length=2, max_length=100)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: Optional[EmailStr]) -> Optional[str]:
        if value is None:
            return None
        return str(value).strip().lower()

    @field_validator("contact")
    @classmethod
    def validate_contact(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        digits = "".join(ch for ch in cleaned if ch.isdigit())
        if len(digits) < 10:
            raise ValueError("Contact number must contain at least 10 digits.")
        return cleaned


class ChangePasswordRequest(BaseModel):
    """Change password payload for authenticated company admin."""

    current_password: str = Field(..., min_length=1, max_length=72)
    new_password: str = Field(..., min_length=6, max_length=72)
    confirm_password: str = Field(..., min_length=6, max_length=72)

    @field_validator("new_password")
    @classmethod
    def validate_password_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password cannot exceed 72 UTF-8 bytes.")
        return value


class CompanySettingsOverviewOut(BaseModel):
    """Complete company settings bundle for authenticated admin."""

    profile: CompanyProfileSettingsOut
    user: AdminUserProfileOut
    payment_settings: CompanyPaymentSettingsOut


class CompanyRazorpaySettingsOut(BaseModel):
    """Masked Razorpay merchant settings (never exposes API or webhook secrets)."""

    company_id: str
    razorpay_enabled: bool
    razorpay_mode: Literal["test", "live"]
    test_key_id: str
    has_test_key_secret: bool
    has_test_webhook_secret: bool
    live_key_id: str
    has_live_key_secret: bool
    has_live_webhook_secret: bool
    active_mode_configured: bool


class CompanyRazorpaySettingsUpdateRequest(BaseModel):
    """Update company-specific Razorpay test and/or live merchant credentials."""

    razorpay_enabled: Optional[bool] = None
    razorpay_mode: Optional[Literal["test", "live"]] = None
    test_key_id: Optional[str] = Field(default=None, max_length=120)
    test_key_secret: Optional[str] = Field(default=None, max_length=200)
    test_webhook_secret: Optional[str] = Field(default=None, max_length=200)
    live_key_id: Optional[str] = Field(default=None, max_length=120)
    live_key_secret: Optional[str] = Field(default=None, max_length=200)
    live_webhook_secret: Optional[str] = Field(default=None, max_length=200)
