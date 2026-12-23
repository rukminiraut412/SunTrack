"""Schemas for Company Admin and Customer Quotation Management (Module 4)."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

AllowedQuotationStatus = Literal["Draft", "Sent", "Accepted", "Rejected"]


class QuotationLineItemIn(BaseModel):
    """Single product or service line item on a solar quotation."""

    item_type: Literal["Product", "Service", "Other"] = "Product"
    name: str = Field(..., min_length=1, max_length=180)
    description: str = Field(default="", max_length=500)
    quantity: float = Field(..., gt=0, le=100000)
    unit_price: float = Field(..., ge=0, le=100000000)

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Item name cannot be blank.")
            return cleaned
        return value


class QuotationLineItemOut(QuotationLineItemIn):
    """Computed line item returned in responses."""

    line_total: float


class QuotationCreateRequest(BaseModel):
    """Payload to create a new quotation for a customer and optional enquiry."""

    customer_id: str = Field(..., min_length=2, max_length=64)
    enquiry_id: Optional[str] = Field(default=None, max_length=64)
    system_capacity: float = Field(..., gt=0, le=100000)
    panel_brand: str = Field(..., min_length=2, max_length=120)
    panel_count: int = Field(..., gt=0, le=100000)
    panel_wattage: int = Field(..., gt=0, le=10000)
    inverter_brand: str = Field(..., min_length=2, max_length=120)
    inverter_capacity: float = Field(..., gt=0, le=100000)
    battery_details: str = Field(default="", max_length=200)
    line_items: List[QuotationLineItemIn] = Field(default_factory=list)
    structure_cost: float = Field(default=0.0, ge=0, le=100000000)
    additional_charges: float = Field(default=0.0, ge=0, le=100000000)
    tax_rate: float = Field(default=0.0, ge=0, le=100)
    discount: float = Field(default=0.0, ge=0, le=100000000)
    quotation_date: Optional[str] = Field(default=None, max_length=32)
    valid_until: Optional[str] = Field(default=None, max_length=32)
    terms: str = Field(default="", max_length=3000)
    change_note: str = Field(default="Initial quotation created", max_length=300)

    @field_validator("panel_brand", "inverter_brand", mode="before")
    @classmethod
    def strip_required_specs(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Specification field cannot be blank.")
            return cleaned
        return value


class QuotationUpdateRequest(BaseModel):
    """Payload to update an existing editable quotation (creates a new version)."""

    system_capacity: Optional[float] = Field(default=None, gt=0, le=100000)
    panel_brand: Optional[str] = Field(default=None, min_length=2, max_length=120)
    panel_count: Optional[int] = Field(default=None, gt=0, le=100000)
    panel_wattage: Optional[int] = Field(default=None, gt=0, le=10000)
    inverter_brand: Optional[str] = Field(default=None, min_length=2, max_length=120)
    inverter_capacity: Optional[float] = Field(default=None, gt=0, le=100000)
    battery_details: Optional[str] = Field(default=None, max_length=200)
    line_items: Optional[List[QuotationLineItemIn]] = None
    structure_cost: Optional[float] = Field(default=None, ge=0, le=100000000)
    additional_charges: Optional[float] = Field(default=None, ge=0, le=100000000)
    tax_rate: Optional[float] = Field(default=None, ge=0, le=100)
    discount: Optional[float] = Field(default=None, ge=0, le=100000000)
    valid_until: Optional[str] = Field(default=None, max_length=32)
    terms: Optional[str] = Field(default=None, max_length=3000)
    change_note: str = Field(default="Quotation revised", max_length=300)


class QuotationCustomerResponseRequest(BaseModel):
    """Customer decision payload to accept or reject a sent quotation."""

    decision: Literal["Accept", "Reject"]
    note: str = Field(default="", max_length=1000)


class QuotationVersionOut(BaseModel):
    """Immutable historical snapshot of a quotation revision."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    quotation_id: str
    version_number: int
    snapshot: Dict[str, Any]
    change_note: str
    created_at: datetime


class QuotationOut(BaseModel):
    """Quotation payload with backend-computed totals."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    quotation_number: str
    company_id: str
    customer_id: str
    customer_name: str
    customer_email: str
    customer_contact: str
    enquiry_id: Optional[str] = None
    version: int
    system_capacity: float
    panel_brand: str
    panel_count: int
    panel_wattage: int
    inverter_brand: str
    inverter_capacity: float
    battery_details: str
    line_items: List[QuotationLineItemOut]
    structure_cost: float
    additional_charges: float
    subtotal: float
    tax_rate: float
    tax_amount: float
    discount: float
    total_cost: float
    final_amount: float
    quotation_date: str
    valid_until: Optional[str] = None
    terms: str
    status: str
    sent_at: Optional[datetime] = None
    responded_at: Optional[datetime] = None
    customer_response_note: str
    created_at: datetime
    updated_at: datetime
