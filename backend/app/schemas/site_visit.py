"""Schemas for Company Admin site visit management APIs (Module 3)."""

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SiteVisitScheduleRequest(BaseModel):
    """Payload to schedule a rooftop site visit."""

    customer_id: Optional[str] = Field(default=None, max_length=64)
    enquiry_id: Optional[str] = Field(default=None, max_length=64)
    assigned_employee_id: Optional[str] = Field(default=None, max_length=64)
    visit_date: str = Field(..., min_length=8, max_length=32)
    visit_time: str = Field(..., min_length=2, max_length=64)
    location: Optional[str] = Field(default=None, max_length=150)
    address: Optional[str] = Field(default=None, max_length=1000)
    notes: str = Field(default="", max_length=2000)

    @field_validator("visit_date", "visit_time", mode="before")
    @classmethod
    def strip_required_text(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Field cannot be blank.")
            return cleaned
        return value

    @field_validator("visit_date")
    @classmethod
    def validate_visit_date_iso(cls, value: str) -> str:
        try:
            date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("visit_date must be a valid YYYY-MM-DD date.") from exc
        return value


class SiteVisitRescheduleRequest(BaseModel):
    """Payload to reschedule an existing active site visit."""

    visit_date: str = Field(..., min_length=8, max_length=32)
    visit_time: str = Field(..., min_length=2, max_length=64)
    location: Optional[str] = Field(default=None, max_length=150)
    address: Optional[str] = Field(default=None, max_length=1000)
    assigned_employee_id: Optional[str] = Field(default=None, max_length=64)
    notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("visit_date", "visit_time", mode="before")
    @classmethod
    def strip_resched_required_text(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Field cannot be blank.")
            return cleaned
        return value

    @field_validator("visit_date")
    @classmethod
    def validate_resched_date_iso(cls, value: str) -> str:
        try:
            date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("visit_date must be a valid YYYY-MM-DD date.") from exc
        return value


class SiteVisitCompleteRequest(BaseModel):
    """Payload to mark a site visit completed."""

    outcome_notes: str = Field(default="", max_length=2000)
    mark_enquiry_contacted: bool = True


class SiteVisitCancelRequest(BaseModel):
    """Payload to cancel a scheduled/rescheduled site visit."""

    cancellation_reason: str = Field(..., min_length=2, max_length=1000)

    @field_validator("cancellation_reason", mode="before")
    @classmethod
    def strip_reason(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Cancellation reason cannot be blank.")
            return cleaned
        return value


class SiteVisitAssignEmployeeRequest(BaseModel):
    """Payload to assign or unassign a company employee to a site visit."""

    employee_id: Optional[str] = Field(default=None, max_length=64)


class SiteVisitOut(BaseModel):
    """Site visit record returned to company admins and customers."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    company_name: str = "Solar Company"
    customer_id: str
    customer_name: str
    customer_contact: str
    enquiry_id: Optional[str] = None
    assigned_employee_id: Optional[str] = None
    assigned_employee_name: Optional[str] = None
    visit_date: str
    visit_time: str
    location: str
    address: str
    status: str
    notes: str
    outcome_notes: str
    cancellation_reason: str
    history: List[Dict[str, Any]]
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
