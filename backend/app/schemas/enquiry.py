"""Schemas for Company Admin enquiry management APIs."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict

AllowedEnquiryStatus = Literal["New", "Contacted", "Converted", "Rejected"]


class EnquiryCustomerSummary(BaseModel):
    """Non-sensitive customer contact summary linked to an enquiry."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    contact: str
    email: str
    location: str
    address: str
    created_date: str


class CompanyEnquiryOut(BaseModel):
    """Enquiry representation returned to the owning company admin."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    customer_id: Optional[str] = None
    customer_name: str
    customer_contact: str
    customer_email: str
    solar_requirement: str
    system_capacity: float
    site_location: str
    site_address: str
    monthly_bill: Optional[float] = None
    enquiry_date: str
    status: str
    notes: str
    photos: List[str]
    site_visit: Optional[Dict[str, Any]] = None
    assigned_employee_id: Optional[str] = None
    source: str
    created_at: datetime
    updated_at: datetime
    customer: Optional[EnquiryCustomerSummary] = None


class EnquiryStatusUpdateRequest(BaseModel):
    """Validated status transition payload for an enquiry."""

    status: AllowedEnquiryStatus
