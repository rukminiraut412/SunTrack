"""Schemas for Payment Management, manual proof verification, receipts, and gateway status (Module 7)."""

from datetime import date, datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

AllowedPaymentStatus = Literal[
    "Pending",
    "Verification Pending",
    "Partially Paid",
    "Paid",
    "Overdue",
    "Failed",
    "Refunded",
    "Rejected",
]

AllowedManualMethod = Literal["UPI", "Bank Transfer", "Cash"]


class PaymentCreateRequest(BaseModel):
    """Payload to create a payment request / installment for a customer."""

    customer_id: str = Field(..., min_length=2, max_length=64)
    project_id: Optional[str] = Field(default=None, max_length=64)
    quotation_id: Optional[str] = Field(default=None, max_length=64)
    description: str = Field(..., min_length=2, max_length=255)
    installment_type: Literal["Booking", "Installation", "Final", "Custom"] = "Custom"
    amount: float = Field(..., gt=0, le=100000000)
    payment_mode: Literal["Manual", "Online"] = "Manual"
    due_date: str = Field(..., min_length=8, max_length=32)
    instructions: str = Field(default="", max_length=2000)

    @field_validator("description", "due_date", mode="before")
    @classmethod
    def strip_required(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Field cannot be blank.")
            return cleaned
        return value

    @field_validator("due_date")
    @classmethod
    def validate_due_date_iso(cls, value: str) -> str:
        try:
            date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("due_date must be a valid YYYY-MM-DD date.") from exc
        return value


class CustomerManualPaymentPayload(BaseModel):
    """Validated manual payment submission fields from customer portal."""

    paid_amount: float = Field(..., gt=0, le=100000000)
    payment_method: AllowedManualMethod
    transaction_ref: str = Field(default="", max_length=128)
    payment_date: Optional[str] = Field(default=None, max_length=32)
    notes: str = Field(default="", max_length=1000)

    @field_validator("payment_date", mode="before")
    @classmethod
    def validate_payment_date_iso(cls, value: object) -> Optional[str]:
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                return None
            try:
                date.fromisoformat(cleaned)
            except ValueError as exc:
                raise ValueError("payment_date must be a valid YYYY-MM-DD date.") from exc
            return cleaned
        raise ValueError("payment_date must be a valid YYYY-MM-DD string.")


class PaymentApproveRequest(BaseModel):
    """Company admin approval for a pending manual payment or full/partial settlement."""

    approved_amount: Optional[float] = Field(default=None, gt=0, le=100000000)
    payment_method: Optional[str] = Field(default=None, max_length=64)
    transaction_ref: Optional[str] = Field(default=None, max_length=128)
    internal_notes: str = Field(default="", max_length=2000)


class PaymentRejectRequest(BaseModel):
    """Company admin rejection of submitted manual payment proof."""

    rejection_reason: str = Field(..., min_length=2, max_length=1000)
    internal_notes: str = Field(default="", max_length=2000)

    @field_validator("rejection_reason", mode="before")
    @classmethod
    def strip_reason(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Rejection reason is required.")
            return cleaned
        return value


class PaymentRefundRequest(BaseModel):
    """Record a payment refund."""

    refund_amount: float = Field(..., gt=0, le=100000000)
    refund_reason: str = Field(..., min_length=2, max_length=1000)

    @field_validator("refund_reason", mode="before")
    @classmethod
    def strip_refund_reason(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Refund reason is required.")
            return cleaned
        return value


class PaymentStatusUpdateRequest(BaseModel):
    """Administrative status/note update (e.g., Failed, Overdue, Pending)."""

    status: AllowedPaymentStatus
    internal_notes: Optional[str] = Field(default=None, max_length=2000)


class PaymentTransactionOut(BaseModel):
    """Individual transaction/attempt in payment history."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    customer_id: str
    payment_id: str
    amount: float
    payment_date: str
    payment_method: str
    transaction_ref: str
    verification_status: str
    is_demo: bool
    proof_image_url: str
    rejection_reason: str
    notes: str
    created_at: datetime


class PaymentOut(BaseModel):
    """Payment record returned to admins and owning customers."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    customer_id: str
    customer_name: str
    customer_contact: str
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    quotation_id: Optional[str] = None
    quotation_number: Optional[str] = None
    description: str
    installment_type: str
    amount: float
    paid_amount: float
    submitted_amount: float
    remaining_amount: float
    refunded_amount: float
    payment_mode: str
    payment_method: str
    due_date: str
    status: str
    effective_status: str
    instructions: str
    transaction_ref: str
    payment_date: str
    proof_image_url: str
    rejection_reason: str
    internal_notes: str
    receipt_number: Optional[str] = None
    refund_reason: str
    is_demo: bool
    transactions: List[PaymentTransactionOut] = []
    created_at: datetime
    updated_at: datetime


class PaymentOverviewSummaryOut(BaseModel):
    """Company-wide payment overview metrics (counts verified payments only)."""

    total_project_value: float
    total_amount_received: float
    pending_amount: float
    overdue_amount: float
    verification_pending_amount: float
    refunded_amount: float
    total_requests: int
    total_transactions: int


class CustomerPaymentSummaryOut(BaseModel):
    """Customer portal payment dashboard summary."""

    total_quotation_amount: float
    total_requested_amount: float
    total_paid: float
    remaining_balance: float
    next_payment_due_date: Optional[str] = None
    next_payment_amount: float = 0.0
    overall_status: str


class PaymentReceiptOut(BaseModel):
    """Structured printable payment receipt."""

    receipt_number: str
    payment_id: str
    company_name: str
    company_email: str
    company_contact: str
    company_address: str
    customer_id: str
    customer_name: str
    customer_email: str
    customer_contact: str
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    quotation_id: Optional[str] = None
    quotation_number: Optional[str] = None
    description: str
    payment_date: str
    paid_amount: float
    total_installment_amount: float
    remaining_balance: float
    refunded_amount: float
    payment_method: str
    transaction_ref: str
    status: str
    is_demo: bool
    generated_at: datetime


class PaymentGatewayStatusOut(BaseModel):
    """Payment gateway configuration status without exposing secrets."""

    provider: str
    configured: bool
    live_mode: bool
    mode: str = "test"
    key_id: str = ""
    webhook_configured: bool = False
    message: str


class RazorpayOrderOut(BaseModel):
    """Server-created Razorpay checkout order (contains public key_id only, never key_secret)."""

    order_id: str
    key_id: str
    amount_paise: int
    amount_inr: float
    currency: str
    mode: str
    payment_id: str
    company_id: str
    company_name: str
    description: str
    customer_name: str
    customer_email: str
    customer_contact: str


class RazorpayCheckoutVerifyRequest(BaseModel):
    """Checkout callback identifiers verified server-side against Razorpay API and HMAC."""

    razorpay_order_id: str = Field(..., min_length=4, max_length=120)
    razorpay_payment_id: str = Field(..., min_length=4, max_length=120)
    razorpay_signature: str = Field(..., min_length=16, max_length=256)

    @field_validator(
        "razorpay_order_id",
        "razorpay_payment_id",
        "razorpay_signature",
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


class RazorpayWebhookAckOut(BaseModel):
    """Idempotent acknowledgment returned to Razorpay webhook dispatcher."""

    status: str
    event: str
    payment_id: Optional[str] = None
    razorpay_order_id: Optional[str] = None
