"""Company Admin quotation management endpoints (Module 4)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.security import AuthPrincipal, require_company_admin
from app.database.connection import get_db
from app.schemas.quotation import (
    QuotationCreateRequest,
    QuotationOut,
    QuotationUpdateRequest,
    QuotationVersionOut,
)
from app.services.quotation_service import (
    create_company_quotation,
    get_company_quotation_detail,
    list_company_quotations,
    list_quotation_versions,
    send_quotation_to_customer,
    update_company_quotation,
)

router = APIRouter(prefix="/api/company/quotations", tags=["Company Quotations"])


@router.get("", response_model=List[QuotationOut])
def get_quotations(
    search: Optional[str] = Query(default=None, max_length=120),
    status_filter: Optional[str] = Query(default=None, alias="status", max_length=40),
    customer_id: Optional[str] = Query(default=None, max_length=64),
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> List[QuotationOut]:
    """List quotations belonging strictly to the authenticated company."""
    return list_company_quotations(
        db,
        principal=principal,
        search=search,
        status_filter=status_filter,
        customer_id=customer_id,
    )


@router.post("", response_model=QuotationOut, status_code=status.HTTP_201_CREATED)
def post_quotation(
    payload: QuotationCreateRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> QuotationOut:
    """Create a solar quotation with backend subtotal/tax/discount calculations."""
    return create_company_quotation(db, principal=principal, payload=payload)


@router.get("/{quotation_id}", response_model=QuotationOut)
def get_quotation_detail(
    quotation_id: str,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> QuotationOut:
    """View a single company-owned quotation."""
    return get_company_quotation_detail(db, principal=principal, quotation_id=quotation_id)


@router.put("/{quotation_id}", response_model=QuotationOut)
@router.patch("/{quotation_id}", response_model=QuotationOut)
def put_or_patch_quotation(
    quotation_id: str,
    payload: QuotationUpdateRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> QuotationOut:
    """Revise an editable quotation and record a new version snapshot."""
    return update_company_quotation(
        db,
        principal=principal,
        quotation_id=quotation_id,
        payload=payload,
    )


@router.get("/{quotation_id}/versions", response_model=List[QuotationVersionOut])
def get_quotation_history(
    quotation_id: str,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> List[QuotationVersionOut]:
    """Retrieve revision history snapshots for a company quotation."""
    return list_quotation_versions(db, principal=principal, quotation_id=quotation_id)


@router.post("/{quotation_id}/send", response_model=QuotationOut)
def post_send_quotation(
    quotation_id: str,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> QuotationOut:
    """Send a quotation to the customer and trigger customer notification."""
    return send_quotation_to_customer(db, principal=principal, quotation_id=quotation_id)
