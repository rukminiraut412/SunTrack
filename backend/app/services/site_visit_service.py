"""Service layer for Company Admin site visit scheduling and lifecycle (Module 3)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.security import AuthPrincipal, assert_company_ownership
from app.models.company import Company
from app.models.customer import Customer
from app.models.operations import Enquiry, SiteVisit
from app.schemas.site_visit import (
    SiteVisitAssignEmployeeRequest,
    SiteVisitCancelRequest,
    SiteVisitCompleteRequest,
    SiteVisitOut,
    SiteVisitRescheduleRequest,
    SiteVisitScheduleRequest,
)
from app.services.employee_service import get_owned_employee
from app.services.notification_service import record_notification


def _history_entry(action: str, detail: str) -> dict[str, str]:
    return {
        "action": action,
        "detail": detail,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def _sync_enquiry_summary(visit: SiteVisit, employee_name: str) -> None:
    if visit.enquiry is None:
        return
    visit.enquiry.site_visit = {
        "visit_id": visit.id,
        "visitDate": visit.visit_date,
        "visitTime": visit.visit_time,
        "location": visit.location,
        "address": visit.address,
        "assigned_employee_id": visit.assigned_employee_id,
        "engineer": employee_name,
        "status": visit.status,
        "notes": visit.notes,
    }


def serialize_site_visit(visit: SiteVisit) -> SiteVisitOut:
    return SiteVisitOut(
        id=visit.id,
        company_id=visit.company_id,
        company_name=visit.company.name if visit.company else "Solar Company",
        customer_id=visit.customer_id,
        customer_name=visit.customer.name if visit.customer else "Customer",
        customer_contact=visit.customer.contact if visit.customer else "",
        enquiry_id=visit.enquiry_id,
        assigned_employee_id=visit.assigned_employee_id,
        assigned_employee_name=visit.assigned_employee.name
        if visit.assigned_employee
        else None,
        visit_date=visit.visit_date,
        visit_time=visit.visit_time,
        location=visit.location,
        address=visit.address,
        status=visit.status,
        notes=visit.notes,
        outcome_notes=visit.outcome_notes,
        cancellation_reason=visit.cancellation_reason,
        history=list(visit.history or []),
        completed_at=visit.completed_at,
        created_at=visit.created_at,
        updated_at=visit.updated_at,
    )


def _get_owned_visit(
    db: Session,
    principal: AuthPrincipal,
    visit_id: str,
) -> SiteVisit:
    visit = db.scalar(
        select(SiteVisit)
        .options(
            joinedload(SiteVisit.company),
            joinedload(SiteVisit.customer),
            joinedload(SiteVisit.enquiry),
            joinedload(SiteVisit.assigned_employee),
        )
        .where(SiteVisit.id == visit_id)
    )
    if visit is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Site visit not found.",
        )
    assert_company_ownership(principal, visit.company_id)
    return visit


def list_company_site_visits(
    db: Session,
    principal: AuthPrincipal,
    search: Optional[str] = None,
    status_filter: Optional[str] = None,
    customer_id: Optional[str] = None,
    enquiry_id: Optional[str] = None,
    employee_id: Optional[str] = None,
) -> List[SiteVisitOut]:
    """List site visits strictly belonging to the authenticated company."""
    stmt = (
        select(SiteVisit)
        .options(
            joinedload(SiteVisit.company),
            joinedload(SiteVisit.customer),
            joinedload(SiteVisit.assigned_employee),
        )
        .where(SiteVisit.company_id == principal.company_id)
        .order_by(SiteVisit.visit_date.desc(), SiteVisit.created_at.desc())
    )
    visits = list(db.scalars(stmt).all())

    clean_search = (search or "").strip().lower()
    clean_status = (status_filter or "").strip()

    results: List[SiteVisitOut] = []
    for visit in visits:
        if clean_status and clean_status.lower() != "all" and visit.status != clean_status:
            continue
        if customer_id and visit.customer_id != customer_id:
            continue
        if enquiry_id and visit.enquiry_id != enquiry_id:
            continue
        if employee_id and visit.assigned_employee_id != employee_id:
            continue

        item = serialize_site_visit(visit)
        if clean_search:
            haystack = " ".join(
                [
                    item.id,
                    item.customer_name,
                    item.location,
                    item.address,
                    item.assigned_employee_name or "",
                    item.visit_date,
                ]
            ).lower()
            if clean_search not in haystack:
                continue
        results.append(item)
    return results


def schedule_site_visit(
    db: Session,
    principal: AuthPrincipal,
    payload: SiteVisitScheduleRequest,
) -> SiteVisitOut:
    """Schedule a site visit linked to a company-owned customer and/or enquiry."""
    enquiry: Optional[Enquiry] = None
    if payload.enquiry_id and payload.enquiry_id.strip():
        enquiry = db.scalar(select(Enquiry).where(Enquiry.id == payload.enquiry_id.strip()))
        if enquiry is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Linked enquiry not found.",
            )
        assert_company_ownership(principal, enquiry.company_id)

    target_customer_id = (payload.customer_id or "").strip() or (
        enquiry.customer_id if enquiry else ""
    )
    if not target_customer_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A customer_id or enquiry linked to a customer is required.",
        )

    customer = db.scalar(select(Customer).where(Customer.id == target_customer_id))
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found.",
        )
    assert_company_ownership(principal, customer.company_id)
    if not customer.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot schedule a site visit for an inactive customer.",
        )

    if enquiry and enquiry.customer_id and enquiry.customer_id != customer.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enquiry does not belong to the specified customer.",
        )

    employee_name = ""
    assigned_employee_id: Optional[str] = None
    if payload.assigned_employee_id and payload.assigned_employee_id.strip():
        emp = get_owned_employee(
            db,
            principal,
            payload.assigned_employee_id.strip(),
            require_active=True,
        )
        assigned_employee_id = emp.id
        employee_name = emp.name

    location = (payload.location or "").strip() or (
        enquiry.site_location if enquiry else customer.location
    )
    address = (payload.address or "").strip() or (
        enquiry.site_address if enquiry else customer.address
    )

    visit = SiteVisit(
        id=f"SV-{uuid.uuid4().hex[:10].upper()}",
        company_id=principal.company_id,
        customer_id=customer.id,
        enquiry_id=enquiry.id if enquiry else None,
        assigned_employee_id=assigned_employee_id,
        visit_date=payload.visit_date,
        visit_time=payload.visit_time,
        location=location,
        address=address,
        status="Scheduled",
        notes=payload.notes.strip(),
        history=[
            _history_entry(
                "Scheduled",
                f"Scheduled for {payload.visit_date} at {payload.visit_time}"
                + (f" (Engineer: {employee_name})" if employee_name else ""),
            )
        ],
    )
    if enquiry is not None:
        visit.enquiry = enquiry
        _sync_enquiry_summary(visit, employee_name)

    company = db.scalar(select(Company).where(Company.id == principal.company_id))
    company_name = company.name if company else "your solar company"
    engineer_note = f" Assigned Engineer: {employee_name}." if employee_name else ""

    record_notification(
        db,
        company_id=principal.company_id,
        customer_id=customer.id,
        audience="customer",
        category="Site Visit",
        title="Site Visit Scheduled",
        message=(
            f"Your site visit has been scheduled for {payload.visit_date} at "
            f"{payload.visit_time} by {company_name}. Location: {location}.{engineer_note}"
        ),
        entity_type="site_visit",
        entity_id=visit.id,
    )

    try:
        db.add(visit)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to schedule site visit.",
        ) from exc

    return serialize_site_visit(_get_owned_visit(db, principal, visit.id))


def get_company_site_visit_detail(
    db: Session,
    principal: AuthPrincipal,
    visit_id: str,
) -> SiteVisitOut:
    """Retrieve a single company-owned site visit including history."""
    return serialize_site_visit(_get_owned_visit(db, principal, visit_id))


def reschedule_site_visit(
    db: Session,
    principal: AuthPrincipal,
    visit_id: str,
    payload: SiteVisitRescheduleRequest,
) -> SiteVisitOut:
    """Reschedule an active site visit and append to visit history."""
    visit = _get_owned_visit(db, principal, visit_id)
    if visit.status in {"Completed", "Cancelled"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot reschedule a {visit.status.lower()} site visit.",
        )

    employee_name = visit.assigned_employee.name if visit.assigned_employee else ""
    if payload.assigned_employee_id is not None:
        clean_emp = payload.assigned_employee_id.strip()
        if clean_emp:
            emp = get_owned_employee(db, principal, clean_emp, require_active=True)
            visit.assigned_employee_id = emp.id
            employee_name = emp.name
        else:
            visit.assigned_employee_id = None
            employee_name = ""

    visit.visit_date = payload.visit_date
    visit.visit_time = payload.visit_time
    if payload.location and payload.location.strip():
        visit.location = payload.location.strip()
    if payload.address and payload.address.strip():
        visit.address = payload.address.strip()
    if payload.notes is not None:
        visit.notes = payload.notes.strip()
    visit.status = "Rescheduled"

    history = list(visit.history or [])
    history.append(
        _history_entry(
            "Rescheduled",
            f"Rescheduled to {payload.visit_date} at {payload.visit_time}",
        )
    )
    visit.history = history
    _sync_enquiry_summary(visit, employee_name)

    company_name = visit.company.name if visit.company else "your solar company"
    engineer_note = f" Assigned Engineer: {employee_name}." if employee_name else ""
    record_notification(
        db,
        company_id=principal.company_id,
        customer_id=visit.customer_id,
        audience="customer",
        category="Site Visit",
        title="Site Visit Rescheduled",
        message=(
            f"Your site visit ({visit.id}) has been rescheduled to "
            f"{payload.visit_date} at {payload.visit_time} by {company_name}. "
            f"Location: {visit.location}.{engineer_note}"
        ),
        entity_type="site_visit",
        entity_id=visit.id,
    )

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to reschedule site visit.",
        ) from exc

    return serialize_site_visit(_get_owned_visit(db, principal, visit.id))


def complete_site_visit(
    db: Session,
    principal: AuthPrincipal,
    visit_id: str,
    payload: SiteVisitCompleteRequest,
) -> SiteVisitOut:
    """Mark a site visit completed and record survey outcome notes."""
    visit = _get_owned_visit(db, principal, visit_id)
    if visit.status == "Cancelled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot complete a cancelled site visit.",
        )
    if visit.status == "Completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Site visit is already completed.",
        )

    visit.status = "Completed"
    visit.outcome_notes = payload.outcome_notes.strip()
    visit.completed_at = datetime.now(timezone.utc)
    history = list(visit.history or [])
    history.append(
        _history_entry(
            "Completed",
            visit.outcome_notes or "Site inspection completed.",
        )
    )
    visit.history = history

    if visit.enquiry is not None and payload.mark_enquiry_contacted and visit.enquiry.status == "New":
        visit.enquiry.status = "Contacted"
    employee_name = visit.assigned_employee.name if visit.assigned_employee else ""
    _sync_enquiry_summary(visit, employee_name)

    company_name = visit.company.name if visit.company else "your solar company"
    outcome_part = f" Notes: {visit.outcome_notes}" if visit.outcome_notes else ""
    record_notification(
        db,
        company_id=principal.company_id,
        customer_id=visit.customer_id,
        audience="customer",
        category="Site Visit",
        title="Site Visit Completed",
        message=(
            f"Your site inspection ({visit.id}) has been completed by {company_name}."
            f"{outcome_part}"
        ),
        entity_type="site_visit",
        entity_id=visit.id,
    )

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to complete site visit.",
        ) from exc

    return serialize_site_visit(_get_owned_visit(db, principal, visit.id))


def cancel_site_visit(
    db: Session,
    principal: AuthPrincipal,
    visit_id: str,
    payload: SiteVisitCancelRequest,
) -> SiteVisitOut:
    """Cancel a scheduled or rescheduled site visit."""
    visit = _get_owned_visit(db, principal, visit_id)
    if visit.status == "Completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot cancel a completed site visit.",
        )
    if visit.status == "Cancelled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Site visit is already cancelled.",
        )

    visit.status = "Cancelled"
    visit.cancellation_reason = payload.cancellation_reason
    history = list(visit.history or [])
    history.append(_history_entry("Cancelled", payload.cancellation_reason))
    visit.history = history

    employee_name = visit.assigned_employee.name if visit.assigned_employee else ""
    _sync_enquiry_summary(visit, employee_name)

    company_name = visit.company.name if visit.company else "your solar company"
    record_notification(
        db,
        company_id=principal.company_id,
        customer_id=visit.customer_id,
        audience="customer",
        category="Site Visit",
        title="Site Visit Cancelled",
        message=(
            f"Your scheduled site visit ({visit.id}) was cancelled by {company_name}. "
            f"Reason: {payload.cancellation_reason}"
        ),
        entity_type="site_visit",
        entity_id=visit.id,
    )

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to cancel site visit.",
        ) from exc

    return serialize_site_visit(_get_owned_visit(db, principal, visit.id))


def assign_site_visit_employee(
    db: Session,
    principal: AuthPrincipal,
    visit_id: str,
    payload: SiteVisitAssignEmployeeRequest,
) -> SiteVisitOut:
    """Assign an active company employee to a site visit."""
    visit = _get_owned_visit(db, principal, visit_id)
    employee_name = ""
    if payload.employee_id and payload.employee_id.strip():
        emp = get_owned_employee(
            db,
            principal,
            payload.employee_id.strip(),
            require_active=True,
        )
        visit.assigned_employee_id = emp.id
        employee_name = emp.name
    else:
        visit.assigned_employee_id = None

    history = list(visit.history or [])
    history.append(
        _history_entry(
            "Employee Assigned",
            employee_name or "Unassigned",
        )
    )
    visit.history = history
    _sync_enquiry_summary(visit, employee_name)

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to assign employee to site visit.",
        ) from exc

    return serialize_site_visit(_get_owned_visit(db, principal, visit.id))
