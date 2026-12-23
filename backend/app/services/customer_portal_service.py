"""Service layer for customer-facing profile, overview, enquiries, site visits, projects, and contact (Module 10)."""

from __future__ import annotations

from typing import List

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.security import AuthPrincipal, assert_customer_ownership
from app.models.company import Company
from app.models.customer import Customer
from app.models.operations import Enquiry, Project, Quotation, SiteVisit
from app.models.payment import Notification
from app.schemas.customer_portal import (
    CustomerContactMessageRequest,
    CustomerEnquiryOut,
    CustomerPortalOverviewOut,
    CustomerPortalProfileInfoOut,
    CustomerPortalProfileResponse,
)
from app.schemas.notification import NotificationOut
from app.schemas.project import ProjectOut
from app.schemas.public import PublicCompanyDetailOut
from app.schemas.settings import CompanyPaymentSettingsOut
from app.schemas.site_visit import SiteVisitOut
from app.services.notification_service import record_notification
from app.services.payment_service import get_customer_payment_summary
from app.services.project_service import serialize_project
from app.services.settings_service import get_or_create_payment_settings
from app.services.site_visit_service import serialize_site_visit


def _load_customer_and_company(
    db: Session,
    principal: AuthPrincipal,
) -> tuple[Customer, Company]:
    customer = db.scalar(select(Customer).where(Customer.id == principal.customer_id))
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer profile not found.",
        )
    assert_customer_ownership(principal, customer.company_id, customer.id)
    if not customer.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This customer account is inactive.",
        )

    company = db.scalar(select(Company).where(Company.id == customer.company_id))
    if company is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Associated solar company not found.",
        )
    if not company.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Associated solar company account is inactive.",
        )
    return customer, company


def get_customer_portal_profile(
    db: Session,
    principal: AuthPrincipal,
) -> CustomerPortalProfileResponse:
    customer, company = _load_customer_and_company(db, principal)
    return CustomerPortalProfileResponse(
        customer=CustomerPortalProfileInfoOut.model_validate(customer),
        company=PublicCompanyDetailOut.model_validate(company),
    )


def get_customer_portal_overview(
    db: Session,
    principal: AuthPrincipal,
) -> CustomerPortalOverviewOut:
    customer, company = _load_customer_and_company(db, principal)

    enquiries = list(
        db.scalars(
            select(Enquiry)
            .where(
                Enquiry.company_id == company.id,
                Enquiry.customer_id == customer.id,
            )
            .order_by(Enquiry.created_at.desc())
        ).all()
    )
    visits = list(
        db.scalars(
            select(SiteVisit)
            .where(
                SiteVisit.company_id == company.id,
                SiteVisit.customer_id == customer.id,
            )
            .order_by(SiteVisit.created_at.desc())
        ).all()
    )
    quotes = list(
        db.scalars(
            select(Quotation)
            .where(
                Quotation.company_id == company.id,
                Quotation.customer_id == customer.id,
                Quotation.status != "Draft",
            )
            .order_by(Quotation.created_at.desc())
        ).all()
    )
    projects = list(
        db.scalars(
            select(Project)
            .where(
                Project.company_id == company.id,
                Project.customer_id == customer.id,
            )
            .order_by(Project.created_at.desc())
        ).all()
    )
    notifs = list(
        db.scalars(
            select(Notification)
            .where(
                Notification.company_id == company.id,
                Notification.customer_id == customer.id,
                Notification.audience == "customer",
            )
            .order_by(Notification.created_at.desc(), Notification.id.desc())
        ).all()
    )

    payment_summary = get_customer_payment_summary(db, principal)
    unread_count = sum(1 for n in notifs if not n.is_read)

    return CustomerPortalOverviewOut(
        customer=CustomerPortalProfileInfoOut.model_validate(customer),
        company=PublicCompanyDetailOut.model_validate(company),
        enquiry_count=len(enquiries),
        latest_enquiry_status=enquiries[0].status if enquiries else None,
        site_visit_count=len(visits),
        latest_site_visit_status=visits[0].status if visits else None,
        quotation_count=len(quotes),
        latest_quotation_status=quotes[0].status if quotes else None,
        project_count=len(projects),
        latest_project_status=projects[0].status if projects else None,
        latest_project_progress=int(projects[0].progress_percentage or 0)
        if projects
        else 0,
        payment_summary=payment_summary,
        unread_notifications=unread_count,
        recent_updates=[NotificationOut.model_validate(n) for n in notifs[:5]],
    )


def list_customer_enquiries(
    db: Session,
    principal: AuthPrincipal,
) -> List[CustomerEnquiryOut]:
    stmt = (
        select(Enquiry)
        .where(
            Enquiry.company_id == principal.company_id,
            Enquiry.customer_id == principal.customer_id,
        )
        .order_by(Enquiry.created_at.desc(), Enquiry.id.desc())
    )
    return [CustomerEnquiryOut.model_validate(e) for e in db.scalars(stmt).all()]


def get_customer_enquiry_detail(
    db: Session,
    principal: AuthPrincipal,
    enquiry_id: str,
) -> CustomerEnquiryOut:
    enquiry = db.scalar(select(Enquiry).where(Enquiry.id == enquiry_id))
    if enquiry is None or enquiry.customer_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enquiry not found.",
        )
    assert_customer_ownership(principal, enquiry.company_id, enquiry.customer_id)
    return CustomerEnquiryOut.model_validate(enquiry)


def list_customer_site_visits(
    db: Session,
    principal: AuthPrincipal,
) -> List[SiteVisitOut]:
    stmt = (
        select(SiteVisit)
        .options(
            joinedload(SiteVisit.company),
            joinedload(SiteVisit.customer),
            joinedload(SiteVisit.assigned_employee),
        )
        .where(
            SiteVisit.company_id == principal.company_id,
            SiteVisit.customer_id == principal.customer_id,
        )
        .order_by(SiteVisit.visit_date.desc(), SiteVisit.created_at.desc())
    )
    return [serialize_site_visit(v) for v in db.scalars(stmt).all()]


def get_customer_site_visit_detail(
    db: Session,
    principal: AuthPrincipal,
    visit_id: str,
) -> SiteVisitOut:
    visit = db.scalar(
        select(SiteVisit)
        .options(
            joinedload(SiteVisit.company),
            joinedload(SiteVisit.customer),
            joinedload(SiteVisit.assigned_employee),
        )
        .where(SiteVisit.id == visit_id)
    )
    if visit is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Site visit not found.",
        )
    assert_customer_ownership(principal, visit.company_id, visit.customer_id)
    return serialize_site_visit(visit)


def list_customer_projects(
    db: Session,
    principal: AuthPrincipal,
) -> List[ProjectOut]:
    stmt = (
        select(Project)
        .options(
            joinedload(Project.customer),
            joinedload(Project.quotation),
            joinedload(Project.assigned_employee),
        )
        .where(
            Project.company_id == principal.company_id,
            Project.customer_id == principal.customer_id,
        )
        .order_by(Project.created_at.desc(), Project.id.desc())
    )
    return [serialize_project(p) for p in db.scalars(stmt).all()]


def get_customer_project_detail(
    db: Session,
    principal: AuthPrincipal,
    project_id: str,
) -> ProjectOut:
    project = db.scalar(
        select(Project)
        .options(
            joinedload(Project.customer),
            joinedload(Project.quotation),
            joinedload(Project.assigned_employee),
        )
        .where(Project.id == project_id)
    )
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    assert_customer_ownership(principal, project.company_id, project.customer_id)
    return serialize_project(project)


def get_customer_payment_instructions(
    db: Session,
    principal: AuthPrincipal,
) -> CompanyPaymentSettingsOut:
    customer, company = _load_customer_and_company(db, principal)
    _ = customer
    settings = get_or_create_payment_settings(db, company.id)
    return CompanyPaymentSettingsOut.model_validate(settings)


def send_customer_contact_message(
    db: Session,
    principal: AuthPrincipal,
    payload: CustomerContactMessageRequest,
) -> dict[str, str]:
    customer, company = _load_customer_and_company(db, principal)
    record_notification(
        db,
        company_id=company.id,
        customer_id=customer.id,
        audience="company_admin",
        category="General",
        title=f"Message from {customer.name}: {payload.subject}",
        message=payload.message,
        entity_type="customer",
        entity_id=customer.id,
    )
    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to send message to solar company.",
        ) from exc
    return {"message": f"Your message has been sent to {company.name}."}
