from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.company import Company
    from app.models.customer import Customer
    from app.models.payment import Payment


class Enquiry(Base, TimestampMixin):
    """Solar enquiry belonging to a company and linked customer."""

    __tablename__ = "enquiries"
    __table_args__ = (
        Index("ix_enquiries_company_status", "company_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False
    )
    customer_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("customers.id", ondelete="SET NULL"), index=True, nullable=True
    )
    solar_requirement: Mapped[str] = mapped_column(String(120), nullable=False)
    system_capacity: Mapped[float] = mapped_column(Float, nullable=False)
    site_location: Mapped[str] = mapped_column(String(150), nullable=False)
    site_address: Mapped[str] = mapped_column(Text, nullable=False)
    monthly_bill: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    enquiry_date: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="New", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    photos: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    site_visit: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    assigned_employee_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("employees.id", ondelete="SET NULL"), index=True, nullable=True
    )
    source: Mapped[str] = mapped_column(String(64), default="Company Portal", nullable=False)

    company: Mapped["Company"] = relationship(back_populates="enquiries")
    customer: Mapped[Optional["Customer"]] = relationship(back_populates="enquiries")
    assigned_employee: Mapped[Optional["Employee"]] = relationship(
        back_populates="assigned_enquiries"
    )
    quotations: Mapped[List["Quotation"]] = relationship(back_populates="enquiry")
    site_visits: Mapped[List["SiteVisit"]] = relationship(back_populates="enquiry")


class Quotation(Base, TimestampMixin):
    """Solar quotation belonging to a company and customer."""

    __tablename__ = "quotations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False
    )
    customer_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("customers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    enquiry_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("enquiries.id", ondelete="SET NULL"), nullable=True
    )
    system_capacity: Mapped[float] = mapped_column(Float, nullable=False)
    panel_brand: Mapped[str] = mapped_column(String(120), nullable=False)
    panel_count: Mapped[int] = mapped_column(Integer, nullable=False)
    panel_wattage: Mapped[int] = mapped_column(Integer, nullable=False)
    inverter_brand: Mapped[str] = mapped_column(String(120), nullable=False)
    inverter_capacity: Mapped[float] = mapped_column(Float, nullable=False)
    battery_details: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    structure_cost: Mapped[float] = mapped_column(Float, nullable=False)
    additional_charges: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    discount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_cost: Mapped[float] = mapped_column(Float, nullable=False)
    quotation_date: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="Draft", nullable=False)
    quotation_number: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    line_items: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    subtotal: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    tax_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    tax_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    terms: Mapped[str] = mapped_column(Text, default="", nullable=False)
    valid_until: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    responded_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    customer_response_note: Mapped[str] = mapped_column(Text, default="", nullable=False)

    company: Mapped["Company"] = relationship(back_populates="quotations")
    customer: Mapped["Customer"] = relationship(back_populates="quotations")
    enquiry: Mapped[Optional["Enquiry"]] = relationship(back_populates="quotations")
    projects: Mapped[List["Project"]] = relationship(back_populates="quotation")
    payments: Mapped[List["Payment"]] = relationship(back_populates="quotation")
    versions: Mapped[List["QuotationVersion"]] = relationship(
        back_populates="quotation",
        cascade="all, delete-orphan",
        order_by="QuotationVersion.version_number.desc()",
    )


class QuotationVersion(Base, TimestampMixin):
    """Immutable revision snapshot of a quotation for audit & version history."""

    __tablename__ = "quotation_versions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False
    )
    quotation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("quotations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    change_note: Mapped[str] = mapped_column(Text, default="", nullable=False)

    quotation: Mapped["Quotation"] = relationship(back_populates="versions")


class Project(Base, TimestampMixin):
    """Solar installation project belonging to a company and customer."""

    __tablename__ = "projects"
    __table_args__ = (
        Index(
            "uq_projects_quotation_id",
            "quotation_id",
            unique=True,
            postgresql_where=text("quotation_id IS NOT NULL"),
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False
    )
    customer_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("customers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    quotation_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("quotations.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    system_capacity: Mapped[float] = mapped_column(Float, nullable=False)
    start_date: Mapped[str] = mapped_column(String(32), nullable=False)
    expected_completion: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="Pending", nullable=False)
    milestones: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    progress_updates: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    assigned_employee_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("employees.id", ondelete="SET NULL"), index=True, nullable=True
    )
    assigned_employee_ids: Mapped[List[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    site_location: Mapped[str] = mapped_column(String(150), default="", nullable=False)
    installation_address: Mapped[str] = mapped_column(Text, default="", nullable=False)
    progress_percentage: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    net_metering_status: Mapped[str] = mapped_column(
        String(64), default="Pending", nullable=False
    )
    actual_completion_date: Mapped[Optional[str]] = mapped_column(
        String(32), nullable=True
    )

    company: Mapped["Company"] = relationship(back_populates="projects")
    customer: Mapped["Customer"] = relationship(back_populates="projects")
    quotation: Mapped[Optional["Quotation"]] = relationship(back_populates="projects")
    assigned_employee: Mapped[Optional["Employee"]] = relationship(
        foreign_keys=[assigned_employee_id]
    )
    payments: Mapped[List["Payment"]] = relationship(back_populates="project")
    updates: Mapped[List["ProjectUpdate"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="ProjectUpdate.created_at.desc()",
    )


class ProjectUpdate(Base, TimestampMixin):
    """Timestamped progress update posted for a solar project with optional attachments."""

    __tablename__ = "project_updates"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False
    )
    project_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    customer_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("customers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    update_date: Mapped[str] = mapped_column(String(32), nullable=False)
    attachments: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("company_users.id", ondelete="SET NULL"), nullable=True
    )

    project: Mapped["Project"] = relationship(back_populates="updates")


class Employee(Base, TimestampMixin):
    """Solar company employee record."""

    __tablename__ = "employees"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(180), nullable=False)
    contact: Mapped[str] = mapped_column(String(40), nullable=False)
    role: Mapped[str] = mapped_column(String(100), nullable=False)
    assigned_projects: Mapped[List[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    status: Mapped[str] = mapped_column(String(40), default="Active", nullable=False)

    company: Mapped["Company"] = relationship(back_populates="employees")
    assigned_enquiries: Mapped[List["Enquiry"]] = relationship(
        back_populates="assigned_employee"
    )
    site_visits: Mapped[List["SiteVisit"]] = relationship(
        back_populates="assigned_employee"
    )


class SiteVisit(Base, TimestampMixin):
    """Scheduled rooftop site inspection/survey visit."""

    __tablename__ = "site_visits"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False
    )
    customer_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("customers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    enquiry_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("enquiries.id", ondelete="SET NULL"), index=True, nullable=True
    )
    assigned_employee_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("employees.id", ondelete="SET NULL"), index=True, nullable=True
    )
    visit_date: Mapped[str] = mapped_column(String(32), nullable=False)
    visit_time: Mapped[str] = mapped_column(String(64), nullable=False)
    location: Mapped[str] = mapped_column(String(150), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="Scheduled", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    outcome_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    cancellation_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    history: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    company: Mapped["Company"] = relationship(back_populates="site_visits")
    customer: Mapped["Customer"] = relationship(back_populates="site_visits")
    enquiry: Mapped[Optional["Enquiry"]] = relationship(back_populates="site_visits")
    assigned_employee: Mapped[Optional["Employee"]] = relationship(
        back_populates="site_visits"
    )
