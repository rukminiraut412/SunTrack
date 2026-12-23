"""Service layer for public company discovery and enquiry creation."""

from __future__ import annotations

import secrets
import uuid
from datetime import date
from typing import Iterable, List, Optional

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.company import Company
from app.models.customer import Customer
from app.models.operations import Enquiry
from app.schemas.public import (
    PublicCompanyCardOut,
    PublicCompanyDetailOut,
    PublicEnquiryCreatePayload,
    PublicEnquiryCreateResponse,
)
from app.services.notification_service import record_notification
from app.services.storage_service import storage_service


def _digits_only(value: str) -> str:
    return "".join(ch for ch in (value or "") if ch.isdigit())


def list_public_companies(
    db: Session,
    search: Optional[str] = None,
    location: Optional[str] = None,
    service: Optional[str] = None,
) -> List[PublicCompanyCardOut]:
    """Return publicly visible active solar companies with optional filtering."""
    stmt = (
        select(Company)
        .where(Company.is_active.is_(True))
        .order_by(Company.created_at.desc(), Company.name.asc())
    )
    companies = list(db.scalars(stmt).all())

    clean_search = (search or "").strip().lower()
    clean_location = (location or "").strip().lower()
    clean_service = (service or "").strip().lower()

    results: List[PublicCompanyCardOut] = []
    for company in companies:
        if clean_search:
            haystack = " ".join(
                [
                    company.name or "",
                    company.location or "",
                    company.short_description or "",
                ]
            ).lower()
            if clean_search not in haystack:
                continue

        if clean_location and clean_location != "all":
            if clean_location not in (company.location or "").strip().lower():
                continue

        if clean_service and clean_service != "all":
            services_lower = [(s or "").strip().lower() for s in (company.services or [])]
            if clean_service not in services_lower:
                continue

        results.append(PublicCompanyCardOut.model_validate(company))

    return results


def get_public_company_by_id(db: Session, company_id: str) -> PublicCompanyDetailOut:
    """Return public details for an active solar company or raise 404."""
    company = db.scalar(
        select(Company).where(
            Company.id == company_id,
            Company.is_active.is_(True),
        )
    )
    if company is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Solar company not found or currently unavailable.",
        )
    return PublicCompanyDetailOut.model_validate(company)


def _find_company_customer(
    db: Session,
    company_id: str,
    normalized_email: str,
    phone: str,
) -> Optional[Customer]:
    """Find an existing customer under the target company by email or 10-digit phone."""
    rows = db.execute(
        select(Customer.id, Customer.email, Customer.contact).where(
            Customer.company_id == company_id
        )
    ).all()
    target_digits = _digits_only(phone)
    target_tail = target_digits[-10:] if len(target_digits) >= 10 else target_digits

    matched_id: Optional[str] = None
    for cust_id, cust_email, cust_contact in rows:
        if (cust_email or "").strip().lower() == normalized_email:
            matched_id = cust_id
            break

        cust_digits = _digits_only(cust_contact)
        cust_tail = cust_digits[-10:] if len(cust_digits) >= 10 else cust_digits
        if target_tail and len(target_tail) >= 10 and cust_tail == target_tail:
            matched_id = cust_id
            break

    if matched_id is None:
        return None
    return db.scalar(select(Customer).where(Customer.id == matched_id))


def _generate_access_token() -> str:
    return f"st-{secrets.token_urlsafe(24)}"


def _generate_enquiry_id() -> str:
    return f"ENQ-{uuid.uuid4().hex[:10].upper()}"


async def create_public_enquiry(
    db: Session,
    payload: PublicEnquiryCreatePayload,
    photos: Iterable[UploadFile] = (),
) -> PublicEnquiryCreateResponse:
    """Submit a public enquiry and atomically find/create customer + enquiry records."""
    company = db.scalar(
        select(Company).where(
            Company.id == payload.company_id,
            Company.is_active.is_(True),
        )
    )
    if company is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected solar company was not found or is not accepting enquiries.",
        )

    saved_photo_urls = await storage_service.save_enquiry_photos(
        company.id, photos, db=db
    )
    today_iso = date.today().isoformat()

    try:
        customer = _find_company_customer(
            db,
            company_id=company.id,
            normalized_email=payload.customer_email,
            phone=payload.customer_contact,
        )

        if customer is None:
            customer = Customer(
                id=f"cust-{uuid.uuid4().hex[:12]}",
                company_id=company.id,
                access_token=_generate_access_token(),
                name=payload.customer_name,
                contact=payload.customer_contact,
                email=payload.customer_email,
                address=payload.site_address,
                location=payload.site_location,
                created_date=today_iso,
            )
            db.add(customer)
            db.flush()
        elif not (customer.access_token or "").strip():
            customer.access_token = _generate_access_token()
            db.flush()

        enquiry = Enquiry(
            id=_generate_enquiry_id(),
            company_id=company.id,
            customer_id=customer.id,
            solar_requirement=payload.solar_requirement,
            system_capacity=payload.system_capacity,
            site_location=payload.site_location,
            site_address=payload.site_address,
            monthly_bill=payload.monthly_bill,
            enquiry_date=today_iso,
            status="New",
            notes=payload.notes,
            photos=saved_photo_urls,
            source="Public Website",
        )
        db.add(enquiry)
        record_notification(
            db,
            company_id=company.id,
            customer_id=customer.id,
            audience="company_admin",
            category="Enquiry",
            title=f"New Solar Enquiry ({enquiry.id})",
            message=(
                f"{customer.name} submitted a {payload.system_capacity} kW "
                f"{payload.solar_requirement} enquiry in {payload.site_location}."
            ),
            entity_type="enquiry",
            entity_id=enquiry.id,
        )
        db.commit()
        db.refresh(enquiry)
        db.refresh(customer)
    except HTTPException:
        storage_service.cleanup_failed_commit(db, saved_photo_urls)
        db.rollback()
        raise
    except SQLAlchemyError:
        storage_service.cleanup_failed_commit(db, saved_photo_urls)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save solar enquiry. Please try again.",
        )
    except Exception:
        storage_service.cleanup_failed_commit(db, saved_photo_urls)
        db.rollback()
        raise

    return PublicEnquiryCreateResponse(
        reference_id=enquiry.id,
        enquiry_id=enquiry.id,
        company_id=company.id,
        company_name=company.name,
        customer_id=customer.id,
        access_token=customer.access_token,
        customer_access_path=f"/customer-access/{customer.access_token}",
        status=enquiry.status,
        enquiry_date=enquiry.enquiry_date,
        photos=list(enquiry.photos or []),
        message="Your enquiry has been submitted successfully. The selected solar company will contact you soon.",
    )
