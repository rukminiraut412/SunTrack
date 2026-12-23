"""Company Admin enquiry query and status update services."""

from __future__ import annotations

from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.security import AuthPrincipal, assert_company_ownership
from app.models.operations import Enquiry
from app.schemas.employee import EnquiryAssignEmployeeRequest
from app.schemas.enquiry import (
    CompanyEnquiryOut,
    EnquiryCustomerSummary,
    EnquiryStatusUpdateRequest,
)
from app.services.employee_service import get_owned_employee
from app.services.notification_service import record_notification


def _serialize_enquiry(enquiry: Enquiry) -> CompanyEnquiryOut:
    customer_summary = (
        EnquiryCustomerSummary.model_validate(enquiry.customer)
        if enquiry.customer is not None
        else None
    )
    return CompanyEnquiryOut(
        id=enquiry.id,
        company_id=enquiry.company_id,
        customer_id=enquiry.customer_id,
        customer_name=customer_summary.name if customer_summary else "Unknown Customer",
        customer_contact=customer_summary.contact if customer_summary else "-",
        customer_email=customer_summary.email if customer_summary else "",
        solar_requirement=enquiry.solar_requirement,
        system_capacity=enquiry.system_capacity,
        site_location=enquiry.site_location,
        site_address=enquiry.site_address,
        monthly_bill=enquiry.monthly_bill,
        enquiry_date=enquiry.enquiry_date,
        status=enquiry.status,
        notes=enquiry.notes,
        photos=list(enquiry.photos or []),
        site_visit=enquiry.site_visit,
        assigned_employee_id=enquiry.assigned_employee_id,
        source=enquiry.source,
        created_at=enquiry.created_at,
        updated_at=enquiry.updated_at,
        customer=customer_summary,
    )


def list_company_enquiries(
    db: Session,
    principal: AuthPrincipal,
    search: Optional[str] = None,
    status_filter: Optional[str] = None,
) -> List[CompanyEnquiryOut]:
    """Return enquiries belonging exclusively to the authenticated company."""
    stmt = (
        select(Enquiry)
        .options(joinedload(Enquiry.customer))
        .where(Enquiry.company_id == principal.company_id)
        .order_by(Enquiry.created_at.desc(), Enquiry.id.desc())
    )
    enquiries = list(db.scalars(stmt).all())

    clean_search = (search or "").strip().lower()
    clean_status = (status_filter or "").strip()

    results: List[CompanyEnquiryOut] = []
    for enq in enquiries:
        if clean_status and clean_status.lower() != "all":
            if enq.status != clean_status:
                continue

        serialized = _serialize_enquiry(enq)
        if clean_search:
            haystack = " ".join(
                [
                    serialized.id,
                    serialized.customer_name,
                    serialized.customer_contact,
                    serialized.customer_email,
                    serialized.solar_requirement,
                    serialized.site_location,
                    serialized.site_address,
                ]
            ).lower()
            if clean_search not in haystack:
                continue

        results.append(serialized)

    return results


def get_company_enquiry(
    db: Session,
    principal: AuthPrincipal,
    enquiry_id: str,
) -> CompanyEnquiryOut:
    """Return a single enquiry owned by the authenticated company."""
    enquiry = db.scalar(
        select(Enquiry)
        .options(joinedload(Enquiry.customer))
        .where(Enquiry.id == enquiry_id)
    )
    if enquiry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enquiry not found.",
        )

    assert_company_ownership(principal, enquiry.company_id)
    return _serialize_enquiry(enquiry)


def assign_employee_to_enquiry(
    db: Session,
    principal: AuthPrincipal,
    enquiry_id: str,
    payload: EnquiryAssignEmployeeRequest,
) -> CompanyEnquiryOut:
    """Assign or unassign an active company employee to an enquiry."""
    enquiry = db.scalar(
        select(Enquiry)
        .options(joinedload(Enquiry.customer))
        .where(Enquiry.id == enquiry_id)
    )
    if enquiry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enquiry not found.",
        )

    assert_company_ownership(principal, enquiry.company_id)

    next_employee_id: Optional[str] = None
    if payload.employee_id and payload.employee_id.strip():
        emp = get_owned_employee(
            db,
            principal,
            payload.employee_id.strip(),
            require_active=True,
        )
        next_employee_id = emp.id

    try:
        enquiry.assigned_employee_id = next_employee_id
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to assign employee to enquiry.",
        ) from exc

    return get_company_enquiry(db, principal, enquiry_id)


def update_company_enquiry_status(
    db: Session,
    principal: AuthPrincipal,
    enquiry_id: str,
    payload: EnquiryStatusUpdateRequest,
) -> CompanyEnquiryOut:
    """Update status for an enquiry owned by the authenticated company."""
    enquiry = db.scalar(
        select(Enquiry)
        .options(joinedload(Enquiry.customer))
        .where(Enquiry.id == enquiry_id)
    )
    if enquiry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enquiry not found.",
        )

    assert_company_ownership(principal, enquiry.company_id)

    try:
        prev_status = enquiry.status
        enquiry.status = payload.status
        if enquiry.customer_id and payload.status != prev_status:
            record_notification(
                db,
                company_id=enquiry.company_id,
                customer_id=enquiry.customer_id,
                audience="customer",
                category="Enquiry",
                title=f"Enquiry Status Updated: {payload.status}",
                message=f"Your enquiry {enquiry.id} is now '{payload.status}'.",
                entity_type="enquiry",
                entity_id=enquiry.id,
            )
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update enquiry status.",
        ) from exc

    return get_company_enquiry(db, principal, enquiry_id)
