"""Schemas for Company Admin employee management and assignment APIs (Module 2)."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

AllowedEmployeeStatus = Literal["Active", "Inactive"]


class EmployeeCreateRequest(BaseModel):
    """Payload to create an employee within the authenticated company."""

    name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    contact: str = Field(..., min_length=7, max_length=40)
    role: str = Field(..., min_length=2, max_length=100)
    assigned_projects: List[str] = Field(default_factory=list)
    status: AllowedEmployeeStatus = "Active"

    @field_validator("name", "role", mode="before")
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

    @field_validator("contact")
    @classmethod
    def validate_contact(cls, value: str) -> str:
        cleaned = value.strip()
        digits = "".join(ch for ch in cleaned if ch.isdigit())
        if len(digits) < 10:
            raise ValueError("Contact number must contain at least 10 digits.")
        return cleaned


class EmployeeUpdateRequest(BaseModel):
    """Payload to edit an existing company employee."""

    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    email: Optional[EmailStr] = None
    contact: Optional[str] = Field(default=None, min_length=7, max_length=40)
    role: Optional[str] = Field(default=None, min_length=2, max_length=100)
    assigned_projects: Optional[List[str]] = None
    status: Optional[AllowedEmployeeStatus] = None

    @field_validator("name", "role", mode="before")
    @classmethod
    def strip_optional_text(cls, value: object) -> object:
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


class EmployeeAssignedEnquirySummary(BaseModel):
    """Summary of an enquiry assigned to an employee."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    solar_requirement: str
    system_capacity: float
    site_location: str
    enquiry_date: str
    status: str


class EmployeeOut(BaseModel):
    """Company employee response."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    name: str
    email: str
    contact: str
    role: str
    assigned_projects: List[str]
    status: str
    assigned_enquiry_count: int = 0
    created_at: datetime
    updated_at: datetime


class EmployeeDetailOut(EmployeeOut):
    """Detailed employee view including assigned enquiry summaries."""

    assigned_enquiries: List[EmployeeAssignedEnquirySummary] = []


class EnquiryAssignEmployeeRequest(BaseModel):
    """Assign or unassign an employee to an enquiry."""

    employee_id: Optional[str] = Field(default=None, max_length=64)
