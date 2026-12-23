"""Service layer for Company Admin customer CRUD, search, and isolation (Module 1)."""

from __future__ import annotations

import secrets
import uuid
from datetime import date
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.core.security import AuthPrincipal, assert_company_ownership
from app.models.customer import Customer
from app.models.operations import Enquiry, Project, Quotation
from app.schemas.customer import (
    CustomerCreateRequest,
    CustomerDetailOut,
    CustomerEnquirySummaryOut,
    CustomerOut,
    CustomerUpdateRequest,
)


def _digits_tail(phone: str) -> str:
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    return digits[-10:] if len(digits) >= 10 else digits


def _check_customer_duplicate(
    db: Session,
    company_id: str,
    email: str,
    contact: str,
    exclude_customer_id: Optional[str] = None,
) -> None:
    """Prevent duplicate customer email or 10-digit mobile number within one company."""
    rows = db.execute(
        select(Customer.id, Customer.email, Customer.contact).where(
            Customer.company_id == company_id
        )
    ).all()
    norm_email = email.strip().lower()
    tail = _digits_tail(contact)

    for cust_id, cust_email, cust_contact in rows:
        if exclude_customer_id and cust_id == exclude_customer_id:
            continue
        if (cust_email or "").strip().lower() == norm_email:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A customer with this email already exists in your company.",
            )
        if tail and len(tail) >= 10 and _digits_tail(cust_contact) == tail:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A customer with this mobile number already exists in your company.",
            )


def _to_customer_out(customer: Customer, enquiry_count: Optional[int] = None) -> CustomerOut:
    count_val = (
        enquiry_count
        if enquiry_count is not None
        else len(customer.enquiries or [])
    )
    return CustomerOut(
        id=customer.id,
        company_id=customer.company_id,
        name=customer.name,
        contact=customer.contact,
        email=customer.email,
        address=customer.address,
        location=customer.location,
        created_date=customer.created_date,
        is_active=bool(customer.is_active),
        enquiry_count=count_val,
        created_at=customer.created_at,
        updated_at=customer.updated_at,
    )


def list_company_customers(
    db: Session,
    principal: AuthPrincipal,
    search: Optional[str] = None,
    location: Optional[str] = None,
    include_inactive: bool = False,
) -> List[CustomerOut]:
    """List customers belonging strictly to the authenticated company."""
    stmt = (
        select(Customer)
        .options(selectinload(Customer.enquiries))
        .where(Customer.company_id == principal.company_id)
        .order_by(Customer.created_at.desc(), Customer.name.asc())
    )
    if not include_inactive:
        stmt = stmt.where(Customer.is_active.is_(True))
    customers = list(db.scalars(stmt).all())

    clean_search = (search or "").strip().lower()
    clean_location = (location or "").strip().lower()

    results: List[CustomerOut] = []
    for cust in customers:
        if clean_location and clean_location != "all":
            if clean_location not in (cust.location or "").strip().lower():
                continue

        if clean_search:
            haystack = " ".join(
                [
                    cust.id,
                    cust.name,
                    cust.contact,
                    cust.email,
                    cust.location,
                    cust.address,
                ]
            ).lower()
            if clean_search not in haystack:
                continue

        results.append(_to_customer_out(cust))

    return results


def create_company_customer(
    db: Session,
    principal: AuthPrincipal,
    payload: CustomerCreateRequest,
) -> CustomerOut:
    """Create a new customer strictly under the authenticated company."""
    _check_customer_duplicate(
        db,
        company_id=principal.company_id,
        email=payload.email,
        contact=payload.contact,
    )

    customer = Customer(
        id=f"cust-{uuid.uuid4().hex[:12]}",
        company_id=principal.company_id,
        access_token=f"st-{secrets.token_urlsafe(24)}",
        name=payload.name,
        contact=payload.contact,
        email=payload.email,
        address=payload.address,
        location=payload.location,
        created_date=(payload.created_date or date.today().isoformat()).strip(),
    )
    try:
        db.add(customer)
        db.commit()
        db.refresh(customer)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create customer record.",
        ) from exc

    return _to_customer_out(customer, enquiry_count=0)


def _get_owned_customer(
    db: Session,
    principal: AuthPrincipal,
    customer_id: str,
    with_enquiries: bool = False,
) -> Customer:
    stmt = select(Customer).where(Customer.id == customer_id)
    if with_enquiries:
        stmt = stmt.options(selectinload(Customer.enquiries))
    customer = db.scalar(stmt)
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found.",
        )
    assert_company_ownership(principal, customer.company_id)
    return customer


def get_company_customer_detail(
    db: Session,
    principal: AuthPrincipal,
    customer_id: str,
) -> CustomerDetailOut:
    """Retrieve customer profile plus enquiry history and related counts."""
    customer = _get_owned_customer(db, principal, customer_id, with_enquiries=True)
    sorted_enquiries = sorted(
        list(customer.enquiries or []),
        key=lambda e: (e.enquiry_date or "", e.id),
        reverse=True,
    )
    quotation_count = db.scalar(
        select(func.count(Quotation.id)).where(
            Quotation.company_id == principal.company_id,
            Quotation.customer_id == customer.id,
        )
    ) or 0
    project_count = db.scalar(
        select(func.count(Project.id)).where(
            Project.company_id == principal.company_id,
            Project.customer_id == customer.id,
        )
    ) or 0

    return CustomerDetailOut(
        id=customer.id,
        company_id=customer.company_id,
        name=customer.name,
        contact=customer.contact,
        email=customer.email,
        address=customer.address,
        location=customer.location,
        created_date=customer.created_date,
        is_active=bool(customer.is_active),
        enquiry_count=len(sorted_enquiries),
        created_at=customer.created_at,
        updated_at=customer.updated_at,
        enquiries=[CustomerEnquirySummaryOut.model_validate(e) for e in sorted_enquiries],
        quotation_count=int(quotation_count),
        project_count=int(project_count),
    )


def get_customer_enquiry_history(
    db: Session,
    principal: AuthPrincipal,
    customer_id: str,
) -> List[CustomerEnquirySummaryOut]:
    """Return enquiries belonging to a specific company-owned customer."""
    customer = _get_owned_customer(db, principal, customer_id)
    stmt = (
        select(Enquiry)
        .where(
            Enquiry.company_id == principal.company_id,
            Enquiry.customer_id == customer.id,
        )
        .order_by(Enquiry.created_at.desc(), Enquiry.id.desc())
    )
    enquiries = list(db.scalars(stmt).all())
    return [CustomerEnquirySummaryOut.model_validate(e) for e in enquiries]


def update_company_customer(
    db: Session,
    principal: AuthPrincipal,
    customer_id: str,
    payload: CustomerUpdateRequest,
) -> CustomerOut:
    """Update a customer owned by the authenticated company."""
    customer = _get_owned_customer(db, principal, customer_id, with_enquiries=True)

    next_email = payload.email if payload.email is not None else customer.email
    next_contact = payload.contact if payload.contact is not None else customer.contact
    _check_customer_duplicate(
        db,
        company_id=principal.company_id,
        email=next_email,
        contact=next_contact,
        exclude_customer_id=customer.id,
    )

    if payload.name is not None:
        customer.name = payload.name
    if payload.contact is not None:
        customer.contact = payload.contact
    if payload.email is not None:
        customer.email = payload.email
    if payload.address is not None:
        customer.address = payload.address
    if payload.location is not None:
        customer.location = payload.location

    try:
        db.commit()
        db.refresh(customer)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update customer record.",
        ) from exc

    return _to_customer_out(customer)


def set_company_customer_active_status(
    db: Session,
    principal: AuthPrincipal,
    customer_id: str,
    *,
    is_active: bool,
) -> CustomerOut:
    """Safely activate or deactivate a customer without cascading historical/financial data."""
    customer = _get_owned_customer(db, principal, customer_id, with_enquiries=True)
    customer.is_active = is_active
    try:
        db.commit()
        db.refresh(customer)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update customer status.",
        ) from exc
    return _to_customer_out(customer)


def delete_company_customer(
    db: Session,
    principal: AuthPrincipal,
    customer_id: str,
) -> dict[str, str]:
    """Safely deactivate a customer instead of hard-deleting historical/financial records."""
    customer = _get_owned_customer(db, principal, customer_id)
    customer.is_active = False
    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to deactivate customer record.",
        ) from exc

    return {
        "message": "Customer deactivated safely; historical and financial records preserved.",
        "customer_id": customer_id,
        "status": "Inactive",
    }
