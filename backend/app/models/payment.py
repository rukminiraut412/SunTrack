from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, JSON, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.company import Company
    from app.models.customer import Customer
    from app.models.operations import Project, Quotation


class Payment(Base, TimestampMixin):
    """Scheduled or requested payment record tied to company, customer, project, and quotation."""

    __tablename__ = "payments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False
    )
    customer_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("customers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    project_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("projects.id", ondelete="SET NULL"), index=True, nullable=True
    )
    quotation_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("quotations.id", ondelete="SET NULL"), index=True, nullable=True
    )
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    installment_type: Mapped[str] = mapped_column(String(40), default="Custom", nullable=False)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    paid_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    submitted_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    payment_mode: Mapped[str] = mapped_column(String(32), default="Manual", nullable=False)
    payment_method: Mapped[str] = mapped_column(
        String(64), default="Pending Selection", nullable=False
    )
    due_date: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="Pending", nullable=False)
    instructions: Mapped[str] = mapped_column(Text, default="", nullable=False)
    transaction_ref: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    payment_date: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    proof_image_url: Mapped[str] = mapped_column(Text, default="", nullable=False)
    rejection_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    internal_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    receipt_number: Mapped[Optional[str]] = mapped_column(
        String(64), index=True, nullable=True
    )
    refund_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    refunded_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    company: Mapped["Company"] = relationship(back_populates="payments")
    customer: Mapped["Customer"] = relationship(back_populates="payments")
    project: Mapped[Optional["Project"]] = relationship(back_populates="payments")
    quotation: Mapped[Optional["Quotation"]] = relationship(back_populates="payments")
    transactions: Mapped[List["PaymentTransaction"]] = relationship(
        back_populates="payment", cascade="all, delete-orphan"
    )


class PaymentTransaction(Base, TimestampMixin):
    """Individual transaction submission / demo online payment attempt."""

    __tablename__ = "payment_transactions"
    __table_args__ = (
        Index(
            "uq_payment_tx_verified_gateway_payment_id",
            "gateway_payment_id",
            unique=True,
            postgresql_where=text(
                "gateway_payment_id <> '' AND verification_status = 'Verified'"
            ),
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False
    )
    customer_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("customers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    payment_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("payments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    payment_date: Mapped[str] = mapped_column(String(32), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(64), nullable=False)
    transaction_ref: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(40), default="Verification Pending", nullable=False
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    proof_image_url: Mapped[str] = mapped_column(Text, default="", nullable=False)
    rejection_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    gateway_order_id: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    gateway_payment_id: Mapped[str] = mapped_column(String(120), default="", nullable=False)

    customer: Mapped["Customer"] = relationship(back_populates="payment_transactions")
    payment: Mapped["Payment"] = relationship(back_populates="transactions")


class Notification(Base, TimestampMixin):
    """Company-admin or customer-portal notification record."""

    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False
    )
    customer_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("customers.id", ondelete="CASCADE"), index=True, nullable=True
    )
    audience: Mapped[str] = mapped_column(
        String(32), default="company_admin", nullable=False
    )
    category: Mapped[str] = mapped_column(String(64), default="General", nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)

    company: Mapped["Company"] = relationship(back_populates="notifications")
    customer: Mapped[Optional["Customer"]] = relationship(back_populates="notifications")


class RazorpayOrder(Base, TimestampMixin):
    """Server-side Razorpay order bound to one company, customer, and internal payment."""

    __tablename__ = "razorpay_orders"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False
    )
    customer_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("customers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    payment_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("payments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    razorpay_order_id: Mapped[str] = mapped_column(
        String(120), unique=True, index=True, nullable=False
    )
    razorpay_payment_id: Mapped[Optional[str]] = mapped_column(
        String(120), index=True, nullable=True
    )
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(16), default="INR", nullable=False)
    mode: Mapped[str] = mapped_column(String(16), default="test", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="created", nullable=False)
    receipt: Mapped[str] = mapped_column(String(64), nullable=False)

    company: Mapped["Company"] = relationship(back_populates="razorpay_orders")
    payment: Mapped["Payment"] = relationship()


class RazorpayWebhookEvent(Base, TimestampMixin):
    """Idempotency ledger for processed Razorpay webhook deliveries."""

    __tablename__ = "razorpay_webhook_events"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    company_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=True
    )
    event_key: Mapped[str] = mapped_column(
        String(180), unique=True, index=True, nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    razorpay_order_id: Mapped[str] = mapped_column(String(120), default="", index=True, nullable=False)
    razorpay_payment_id: Mapped[str] = mapped_column(String(120), default="", index=True, nullable=False)
    processed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    payload_summary: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class MediaAsset(Base, TimestampMixin):
    """Persisted metadata for uploaded files (Cloudinary or local storage)."""

    __tablename__ = "media_assets"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False
    )
    category: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    storage_provider: Mapped[str] = mapped_column(String(32), default="cloudinary", nullable=False)
    public_id: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    resource_type: Mapped[str] = mapped_column(String(32), default="image", nullable=False)
    delivery_type: Mapped[str] = mapped_column(String(32), default="authenticated", nullable=False)
    file_format: Mapped[str] = mapped_column(String(16), default="", nullable=False)
    bytes_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    secure_url: Mapped[str] = mapped_column(Text, default="", nullable=False)
    access_url: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), default="", nullable=False)

    company: Mapped["Company"] = relationship(back_populates="media_assets")
