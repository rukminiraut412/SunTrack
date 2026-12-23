from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Boolean, ForeignKey, JSON, String, Text, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.customer import Customer
    from app.models.operations import Employee, Enquiry, Project, Quotation, SiteVisit
    from app.models.payment import MediaAsset, Notification, Payment, RazorpayOrder


class Company(Base, TimestampMixin):
    """Independent solar company tenant."""

    __tablename__ = "companies"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    location: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(180), nullable=False, unique=True)
    contact: Mapped[str] = mapped_column(String(40), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    short_description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    about: Mapped[str] = mapped_column(Text, default="", nullable=False)
    services: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    installation_types: Mapped[List[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    logo_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=true(), nullable=False
    )

    admin_users: Mapped[List["CompanyUser"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    payment_settings: Mapped[Optional["CompanyPaymentSettings"]] = relationship(
        back_populates="company", uselist=False, cascade="all, delete-orphan"
    )
    customers: Mapped[List["Customer"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    enquiries: Mapped[List["Enquiry"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    quotations: Mapped[List["Quotation"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    projects: Mapped[List["Project"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    employees: Mapped[List["Employee"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    site_visits: Mapped[List["SiteVisit"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    payments: Mapped[List["Payment"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    notifications: Mapped[List["Notification"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    razorpay_orders: Mapped[List["RazorpayOrder"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    media_assets: Mapped[List["MediaAsset"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )


class CompanyUser(Base, TimestampMixin):
    """Authorized administrator belonging to a single solar company."""

    __tablename__ = "company_users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(180), nullable=False, unique=True, index=True)
    contact: Mapped[str] = mapped_column(String(40), nullable=False)
    role: Mapped[str] = mapped_column(String(100), default="Company Owner", nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    company: Mapped["Company"] = relationship(back_populates="admin_users")


class CompanyPaymentSettings(Base, TimestampMixin):
    """Manual payment & bank transfer details configured by a solar company."""

    __tablename__ = "company_payment_settings"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("companies.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    upi_id: Mapped[str] = mapped_column(String(150), default="", nullable=False)
    account_holder_name: Mapped[str] = mapped_column(String(180), default="", nullable=False)
    bank_name: Mapped[str] = mapped_column(String(180), default="", nullable=False)
    account_number: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    ifsc_code: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    instructions: Mapped[str] = mapped_column(Text, default="", nullable=False)

    # Company-specific Razorpay credentials (secrets encrypted at rest)
    razorpay_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    razorpay_mode: Mapped[str] = mapped_column(String(16), default="test", nullable=False)
    razorpay_test_key_id: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    razorpay_test_key_secret_enc: Mapped[str] = mapped_column(Text, default="", nullable=False)
    razorpay_test_webhook_secret_enc: Mapped[str] = mapped_column(Text, default="", nullable=False)
    razorpay_live_key_id: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    razorpay_live_key_secret_enc: Mapped[str] = mapped_column(Text, default="", nullable=False)
    razorpay_live_webhook_secret_enc: Mapped[str] = mapped_column(Text, default="", nullable=False)

    company: Mapped["Company"] = relationship(back_populates="payment_settings")
