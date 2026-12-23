from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import UserRole


class TokenResponse(BaseModel):
    """Standard JWT bearer token response foundation."""

    access_token: str
    token_type: str = "bearer"
    role: UserRole
    company_id: str
    customer_id: Optional[str] = None


class TokenPayload(BaseModel):
    """Validated JWT claims schema."""

    sub: str
    role: UserRole
    company_id: str
    customer_id: Optional[str] = None
    email: Optional[str] = None


class CompanyRegisterRequest(BaseModel):
    """Payload for registering a new solar company and its primary admin."""

    company_name: str = Field(..., min_length=2, max_length=200)
    owner_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    phone_number: str = Field(..., min_length=7, max_length=40)
    password: str = Field(..., min_length=6, max_length=72)
    business_address: str = Field(..., min_length=5, max_length=1000)

    # Optional public profile metadata (defaults cleanly if omitted)
    location: Optional[str] = Field(default=None, max_length=120)
    short_description: str = Field(default="", max_length=1000)
    services: Optional[List[str]] = Field(default=None)

    @field_validator("company_name", "owner_name", "business_address", mode="before")
    @classmethod
    def strip_required_text(cls, value: object) -> object:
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

    @field_validator("phone_number")
    @classmethod
    def validate_phone_number(cls, value: str) -> str:
        cleaned = value.strip()
        digits = "".join(ch for ch in cleaned if ch.isdigit())
        if len(digits) < 10:
            raise ValueError("Phone number must contain at least 10 digits.")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password cannot exceed 72 UTF-8 bytes.")
        return value

    @field_validator("location", mode="before")
    @classmethod
    def clean_location(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value


class CompanyLoginRequest(BaseModel):
    """Payload for authenticating a registered solar company admin."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=72)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class CompanyPublicOut(BaseModel):
    """Safe company representation (no secrets or internal flags)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    location: str
    email: str
    contact: str
    address: str
    short_description: str
    services: List[str]
    created_at: datetime


class CompanyAdminProfileOut(BaseModel):
    """Safe company admin profile representation (never exposes password_hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    name: str
    email: str
    contact: str
    role: str
    is_active: bool
    created_at: datetime


class CompanyAuthResponse(BaseModel):
    """Authentication response returned upon company registration or login."""

    access_token: str
    token_type: str = "bearer"
    role: UserRole
    company_id: str
    user: CompanyAdminProfileOut
    company: CompanyPublicOut


class AuthenticatedMeResponse(BaseModel):
    """Profile response for GET /api/auth/me."""

    role: UserRole
    company_id: str
    user: CompanyAdminProfileOut
    company: CompanyPublicOut


# ---------------------------------------------------------------------------
# Phase 3: Customer Authentication Schemas
# ---------------------------------------------------------------------------


class CustomerAccessTokenRequest(BaseModel):
    """Authenticate a customer via their unique /customer-access/:accessToken link."""

    access_token: str = Field(..., min_length=6, max_length=128)

    @field_validator("access_token", mode="before")
    @classmethod
    def strip_token(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Access token cannot be blank.")
            return cleaned
        return value


class CustomerLoginRequest(BaseModel):
    """Authenticate a customer via registered email/mobile and unique portal access token."""

    identifier: str = Field(..., min_length=3, max_length=180)
    access_code: str = Field(..., min_length=3, max_length=128)
    company_id: Optional[str] = Field(default=None, max_length=64)

    @field_validator("identifier", "access_code", mode="before")
    @classmethod
    def strip_required(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Field cannot be blank.")
            return cleaned
        return value

    @field_validator("company_id", mode="before")
    @classmethod
    def strip_optional_company(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value


class CustomerProfileOut(BaseModel):
    """Safe customer profile representation (does not expose raw portal access_token)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    name: str
    contact: str
    email: str
    address: str
    location: str
    created_date: str
    created_at: datetime


class CustomerAuthResponse(BaseModel):
    """JWT authentication response for a Customer Portal session."""

    access_token: str
    token_type: str = "bearer"
    role: UserRole
    company_id: str
    customer_id: str
    customer: CustomerProfileOut
    company: CompanyPublicOut


class CustomerMeResponse(BaseModel):
    """Profile response for GET /api/auth/customer/me."""

    role: UserRole
    company_id: str
    customer_id: str
    customer: CustomerProfileOut
    company: CompanyPublicOut


class CustomerVerifyResponse(BaseModel):
    """Session verification response for GET /api/auth/customer/verify."""

    authenticated: bool
    role: UserRole
    company_id: str
    customer_id: str
    email: str
