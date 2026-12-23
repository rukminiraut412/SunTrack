from typing import TYPE_CHECKING, List

from sqlalchemy import Boolean, ForeignKey, Index, String, Text, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.company import Company
    from app.models.operations import Enquiry, Project, Quotation, SiteVisit
    from app.models.payment import Notification, Payment, PaymentTransaction


class Customer(Base, TimestampMixin):
    """Customer record scoped strictly to one solar company."""

    __tablename__ = "customers"
    __table_args__ = (
        Index("ix_customers_company_active", "company_id", "is_active"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False
    )
    access_token: Mapped[str] = mapped_column(
        String(128), unique=True, index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    contact: Mapped[str] = mapped_column(String(40), nullable=False)
    email: Mapped[str] = mapped_column(String(180), index=True, nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    location: Mapped[str] = mapped_column(String(150), nullable=False)
    created_date: Mapped[str] = mapped_column(String(32), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=true(), nullable=False
    )

    company: Mapped["Company"] = relationship(back_populates="customers")
    enquiries: Mapped[List["Enquiry"]] = relationship(back_populates="customer")
    site_visits: Mapped[List["SiteVisit"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
    quotations: Mapped[List["Quotation"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
    projects: Mapped[List["Project"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
    payments: Mapped[List["Payment"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
    payment_transactions: Mapped[List["PaymentTransaction"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
    notifications: Mapped[List["Notification"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
