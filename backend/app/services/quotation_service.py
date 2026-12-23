"""Service layer for solar quotations, backend totals, versioning, and customer decisions (Module 4)."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.security import (
    AuthPrincipal,
    assert_company_ownership,
    assert_customer_ownership,
)
from app.models.customer import Customer
from app.models.operations import Enquiry, Quotation, QuotationVersion
from app.schemas.quotation import (
    QuotationCreateRequest,
    QuotationCustomerResponseRequest,
    QuotationLineItemIn,
    QuotationLineItemOut,
    QuotationOut,
    QuotationUpdateRequest,
    QuotationVersionOut,
)
from app.services.notification_service import record_notification


def _compute_totals(
    line_items: List[QuotationLineItemIn] | List[Dict[str, Any]],
    structure_cost: float,
    additional_charges: float,
    tax_rate: float,
    discount: float,
) -> Tuple[List[Dict[str, Any]], float, float, float]:
    """Normalize line items and compute subtotal, tax_amount, and final total_cost."""
    normalized_items: List[Dict[str, Any]] = []
    items_total = 0.0
    for item in line_items:
        raw = item.model_dump() if hasattr(item, "model_dump") else dict(item)
        qty = float(raw["quantity"])
        unit_price = float(raw["unit_price"])
        line_total = round(qty * unit_price, 2)
        items_total += line_total
        normalized_items.append(
            {
                "item_type": raw.get("item_type", "Product"),
                "name": str(raw["name"]).strip(),
                "description": str(raw.get("description", "")).strip(),
                "quantity": qty,
                "unit_price": unit_price,
                "line_total": line_total,
            }
        )

    subtotal = round(items_total + float(structure_cost) + float(additional_charges), 2)
    tax_amount = round(subtotal * (float(tax_rate) / 100.0), 2)
    gross = round(subtotal + tax_amount, 2)
    if float(discount) > gross:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Discount cannot exceed quotation subtotal plus tax.",
        )
    total_cost = round(gross - float(discount), 2)
    return normalized_items, subtotal, tax_amount, total_cost


def _build_snapshot(quotation: Quotation) -> Dict[str, Any]:
    return {
        "quotation_number": quotation.quotation_number,
        "version": quotation.version,
        "system_capacity": quotation.system_capacity,
        "panel_brand": quotation.panel_brand,
        "panel_count": quotation.panel_count,
        "panel_wattage": quotation.panel_wattage,
        "inverter_brand": quotation.inverter_brand,
        "inverter_capacity": quotation.inverter_capacity,
        "battery_details": quotation.battery_details,
        "line_items": list(quotation.line_items or []),
        "structure_cost": quotation.structure_cost,
        "additional_charges": quotation.additional_charges,
        "subtotal": quotation.subtotal,
        "tax_rate": quotation.tax_rate,
        "tax_amount": quotation.tax_amount,
        "discount": quotation.discount,
        "total_cost": quotation.total_cost,
        "valid_until": quotation.valid_until,
        "terms": quotation.terms,
        "status": quotation.status,
    }


def serialize_quotation(q: Quotation) -> QuotationOut:
    parsed_items = [
        QuotationLineItemOut(
            item_type=item.get("item_type", "Product"),
            name=item.get("name", ""),
            description=item.get("description", ""),
            quantity=float(item.get("quantity", 1)),
            unit_price=float(item.get("unit_price", 0)),
            line_total=float(
                item.get(
                    "line_total",
                    round(
                        float(item.get("quantity", 1)) * float(item.get("unit_price", 0)),
                        2,
                    ),
                )
            ),
        )
        for item in (q.line_items or [])
    ]
    return QuotationOut(
        id=q.id,
        quotation_number=q.quotation_number,
        company_id=q.company_id,
        customer_id=q.customer_id,
        customer_name=q.customer.name if q.customer else "Customer",
        customer_email=q.customer.email if q.customer else "",
        customer_contact=q.customer.contact if q.customer else "",
        enquiry_id=q.enquiry_id,
        version=q.version,
        system_capacity=q.system_capacity,
        panel_brand=q.panel_brand,
        panel_count=q.panel_count,
        panel_wattage=q.panel_wattage,
        inverter_brand=q.inverter_brand,
        inverter_capacity=q.inverter_capacity,
        battery_details=q.battery_details,
        line_items=parsed_items,
        structure_cost=q.structure_cost,
        additional_charges=q.additional_charges,
        subtotal=q.subtotal,
        tax_rate=q.tax_rate,
        tax_amount=q.tax_amount,
        discount=q.discount,
        total_cost=q.total_cost,
        final_amount=q.total_cost,
        quotation_date=q.quotation_date,
        valid_until=q.valid_until,
        terms=q.terms,
        status=q.status,
        sent_at=q.sent_at,
        responded_at=q.responded_at,
        customer_response_note=q.customer_response_note,
        created_at=q.created_at,
        updated_at=q.updated_at,
    )


def _get_quotation_for_company(
    db: Session,
    principal: AuthPrincipal,
    quotation_id: str,
) -> Quotation:
    q = db.scalar(
        select(Quotation)
        .options(joinedload(Quotation.customer), joinedload(Quotation.enquiry))
        .where(Quotation.id == quotation_id)
    )
    if q is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quotation not found.",
        )
    assert_company_ownership(principal, q.company_id)
    return q


def list_company_quotations(
    db: Session,
    principal: AuthPrincipal,
    search: Optional[str] = None,
    status_filter: Optional[str] = None,
    customer_id: Optional[str] = None,
) -> List[QuotationOut]:
    """List quotations belonging strictly to the authenticated company."""
    stmt = (
        select(Quotation)
        .options(joinedload(Quotation.customer))
        .where(Quotation.company_id == principal.company_id)
        .order_by(Quotation.created_at.desc(), Quotation.id.desc())
    )
    rows = list(db.scalars(stmt).all())

    clean_search = (search or "").strip().lower()
    clean_status = (status_filter or "").strip()

    results: List[QuotationOut] = []
    for row in rows:
        if clean_status and clean_status.lower() != "all" and row.status != clean_status:
            continue
        if customer_id and row.customer_id != customer_id:
            continue
        item = serialize_quotation(row)
        if clean_search:
            haystack = " ".join(
                [
                    item.id,
                    item.quotation_number,
                    item.customer_name,
                    item.panel_brand,
                    item.inverter_brand,
                ]
            ).lower()
            if clean_search not in haystack:
                continue
        results.append(item)
    return results


def create_company_quotation(
    db: Session,
    principal: AuthPrincipal,
    payload: QuotationCreateRequest,
) -> QuotationOut:
    """Create a quotation with backend-computed totals and initial v1 history snapshot."""
    customer = db.scalar(select(Customer).where(Customer.id == payload.customer_id))
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found.",
        )
    assert_company_ownership(principal, customer.company_id)

    enquiry: Optional[Enquiry] = None
    if payload.enquiry_id and payload.enquiry_id.strip():
        enquiry = db.scalar(select(Enquiry).where(Enquiry.id == payload.enquiry_id.strip()))
        if enquiry is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Linked enquiry not found.",
            )
        assert_company_ownership(principal, enquiry.company_id)
        if enquiry.customer_id and enquiry.customer_id != customer.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Linked enquiry belongs to another customer.",
            )

    normalized_items, subtotal, tax_amount, total_cost = _compute_totals(
        payload.line_items,
        payload.structure_cost,
        payload.additional_charges,
        payload.tax_rate,
        payload.discount,
    )

    today_str = (payload.quotation_date or date.today().isoformat()).strip()
    quotation = Quotation(
        id=f"QT-{uuid.uuid4().hex[:10].upper()}",
        quotation_number=f"QTN-{date.today().year}-{uuid.uuid4().hex[:8].upper()}",
        company_id=principal.company_id,
        customer_id=customer.id,
        enquiry_id=enquiry.id if enquiry else None,
        version=1,
        system_capacity=payload.system_capacity,
        panel_brand=payload.panel_brand,
        panel_count=payload.panel_count,
        panel_wattage=payload.panel_wattage,
        inverter_brand=payload.inverter_brand,
        inverter_capacity=payload.inverter_capacity,
        battery_details=payload.battery_details.strip(),
        line_items=normalized_items,
        structure_cost=payload.structure_cost,
        additional_charges=payload.additional_charges,
        subtotal=subtotal,
        tax_rate=payload.tax_rate,
        tax_amount=tax_amount,
        discount=payload.discount,
        total_cost=total_cost,
        quotation_date=today_str,
        valid_until=payload.valid_until.strip() if payload.valid_until else None,
        terms=payload.terms.strip(),
        status="Draft",
    )

    version_row = QuotationVersion(
        id=f"QTV-{uuid.uuid4().hex[:10].upper()}",
        company_id=principal.company_id,
        quotation_id=quotation.id,
        version_number=1,
        snapshot=_build_snapshot(quotation),
        change_note=(payload.change_note or "Initial quotation created").strip(),
    )

    try:
        db.add(quotation)
        db.flush()
        db.add(version_row)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create quotation.",
        ) from exc

    return serialize_quotation(_get_quotation_for_company(db, principal, quotation.id))


def get_company_quotation_detail(
    db: Session,
    principal: AuthPrincipal,
    quotation_id: str,
) -> QuotationOut:
    return serialize_quotation(_get_quotation_for_company(db, principal, quotation_id))


def update_company_quotation(
    db: Session,
    principal: AuthPrincipal,
    quotation_id: str,
    payload: QuotationUpdateRequest,
) -> QuotationOut:
    """Update a quotation, recompute totals, increment version, and save snapshot."""
    q = _get_quotation_for_company(db, principal, quotation_id)
    if q.status == "Accepted":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Accepted quotations cannot be modified.",
        )

    if payload.system_capacity is not None:
        q.system_capacity = payload.system_capacity
    if payload.panel_brand is not None:
        q.panel_brand = payload.panel_brand.strip()
    if payload.panel_count is not None:
        q.panel_count = payload.panel_count
    if payload.panel_wattage is not None:
        q.panel_wattage = payload.panel_wattage
    if payload.inverter_brand is not None:
        q.inverter_brand = payload.inverter_brand.strip()
    if payload.inverter_capacity is not None:
        q.inverter_capacity = payload.inverter_capacity
    if payload.battery_details is not None:
        q.battery_details = payload.battery_details.strip()
    if payload.valid_until is not None:
        q.valid_until = payload.valid_until.strip() or None
    if payload.terms is not None:
        q.terms = payload.terms.strip()

    next_items = payload.line_items if payload.line_items is not None else list(q.line_items or [])
    next_structure = (
        payload.structure_cost if payload.structure_cost is not None else q.structure_cost
    )
    next_additional = (
        payload.additional_charges
        if payload.additional_charges is not None
        else q.additional_charges
    )
    next_tax_rate = payload.tax_rate if payload.tax_rate is not None else q.tax_rate
    next_discount = payload.discount if payload.discount is not None else q.discount

    normalized_items, subtotal, tax_amount, total_cost = _compute_totals(
        next_items,
        next_structure,
        next_additional,
        next_tax_rate,
        next_discount,
    )

    q.line_items = normalized_items
    q.structure_cost = next_structure
    q.additional_charges = next_additional
    q.subtotal = subtotal
    q.tax_rate = next_tax_rate
    q.tax_amount = tax_amount
    q.discount = next_discount
    q.total_cost = total_cost
    q.version = int(q.version or 1) + 1

    # Revisions to a rejected quotation reset to Draft so admin can review & re-send
    if q.status == "Rejected":
        q.status = "Draft"

    version_row = QuotationVersion(
        id=f"QTV-{uuid.uuid4().hex[:10].upper()}",
        company_id=principal.company_id,
        quotation_id=q.id,
        version_number=q.version,
        snapshot=_build_snapshot(q),
        change_note=(payload.change_note or f"Revised to v{q.version}").strip(),
    )

    try:
        db.add(version_row)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update quotation.",
        ) from exc

    return serialize_quotation(_get_quotation_for_company(db, principal, q.id))


def list_quotation_versions(
    db: Session,
    principal: AuthPrincipal,
    quotation_id: str,
) -> List[QuotationVersionOut]:
    """Return full version history for a company-owned quotation."""
    q = _get_quotation_for_company(db, principal, quotation_id)
    stmt = (
        select(QuotationVersion)
        .where(
            QuotationVersion.company_id == principal.company_id,
            QuotationVersion.quotation_id == q.id,
        )
        .order_by(QuotationVersion.version_number.desc())
    )
    return [QuotationVersionOut.model_validate(v) for v in db.scalars(stmt).all()]


def send_quotation_to_customer(
    db: Session,
    principal: AuthPrincipal,
    quotation_id: str,
) -> QuotationOut:
    """Send a quotation to the linked customer and notify them."""
    q = _get_quotation_for_company(db, principal, quotation_id)
    if q.status == "Accepted":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Quotation has already been accepted by the customer.",
        )

    q.status = "Sent"
    q.sent_at = datetime.now(timezone.utc)

    record_notification(
        db,
        company_id=principal.company_id,
        customer_id=q.customer_id,
        audience="customer",
        category="Quotation",
        title=f"Quotation {q.quotation_number} Received",
        message=(
            f"A {q.system_capacity} kW solar quotation ({q.quotation_number}, v{q.version}) "
            f"has been shared for your review."
        ),
    )

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to send quotation.",
        ) from exc

    return serialize_quotation(_get_quotation_for_company(db, principal, q.id))


# --- Customer-facing quotation operations ---


def list_customer_quotations(
    db: Session,
    principal: AuthPrincipal,
) -> List[QuotationOut]:
    """List only Sent/Accepted/Rejected quotations belonging to the authenticated customer."""
    stmt = (
        select(Quotation)
        .options(joinedload(Quotation.customer))
        .where(
            Quotation.company_id == principal.company_id,
            Quotation.customer_id == principal.customer_id,
            Quotation.status != "Draft",
        )
        .order_by(Quotation.created_at.desc(), Quotation.id.desc())
    )
    return [serialize_quotation(q) for q in db.scalars(stmt).all()]


def get_customer_quotation_detail(
    db: Session,
    principal: AuthPrincipal,
    quotation_id: str,
) -> QuotationOut:
    q = db.scalar(
        select(Quotation)
        .options(joinedload(Quotation.customer))
        .where(Quotation.id == quotation_id)
    )
    if q is None or q.status == "Draft":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quotation not found.",
        )
    assert_customer_ownership(principal, q.company_id, q.customer_id)
    return serialize_quotation(q)


def respond_to_customer_quotation(
    db: Session,
    principal: AuthPrincipal,
    quotation_id: str,
    payload: QuotationCustomerResponseRequest,
) -> QuotationOut:
    """Allow an authenticated customer to accept or reject their own Sent quotation."""
    q = db.scalar(
        select(Quotation)
        .options(joinedload(Quotation.customer), joinedload(Quotation.enquiry))
        .where(Quotation.id == quotation_id)
    )
    if q is None or q.status == "Draft":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quotation not found.",
        )
    assert_customer_ownership(principal, q.company_id, q.customer_id)

    if q.status != "Sent":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot respond to quotation with status '{q.status}'.",
        )

    next_status = "Accepted" if payload.decision == "Accept" else "Rejected"
    q.status = next_status
    q.responded_at = datetime.now(timezone.utc)
    q.customer_response_note = payload.note.strip()

    if next_status == "Accepted" and q.enquiry is not None:
        q.enquiry.status = "Converted"

    customer_name = q.customer.name if q.customer else "Customer"
    record_notification(
        db,
        company_id=q.company_id,
        customer_id=q.customer_id,
        audience="company_admin",
        category="Quotation",
        title=f"Quotation {q.quotation_number} {next_status}",
        message=f"{customer_name} has {next_status.lower()} quotation {q.quotation_number}.",
    )
    record_notification(
        db,
        company_id=q.company_id,
        customer_id=q.customer_id,
        audience="customer",
        category="Quotation",
        title=f"Quotation {q.quotation_number} {next_status}",
        message=f"You marked quotation {q.quotation_number} as {next_status}.",
    )

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save quotation response.",
        ) from exc

    return get_customer_quotation_detail(db, principal, q.id)
