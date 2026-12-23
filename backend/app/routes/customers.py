"""Company Admin customer management endpoints (Module 1)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.security import AuthPrincipal, require_company_admin
from app.database.connection import get_db
from app.schemas.customer import (
    CustomerCreateRequest,
    CustomerDetailOut,
    CustomerEnquirySummaryOut,
    CustomerOut,
    CustomerUpdateRequest,
)
from app.services.customer_service import (
    create_company_customer,
    delete_company_customer,
    get_company_customer_detail,
    get_customer_enquiry_history,
    list_company_customers,
    set_company_customer_active_status,
    update_company_customer,
)

router = APIRouter(prefix="/api/company/customers", tags=["Company Customers"])


@router.get("", response_model=List[CustomerOut])
def get_customers(
    search: Optional[str] = Query(default=None, max_length=120),
    location: Optional[str] = Query(default=None, max_length=120),
    include_inactive: bool = Query(default=False),
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> List[CustomerOut]:
    """List customers belonging only to the authenticated company."""
    return list_company_customers(
        db,
        principal=principal,
        search=search,
        location=location,
        include_inactive=include_inactive,
    )


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def post_customer(
    payload: CustomerCreateRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> CustomerOut:
    """Create a new customer inside the authenticated company workspace."""
    return create_company_customer(db, principal=principal, payload=payload)


@router.get("/{customer_id}", response_model=CustomerDetailOut)
def get_customer_detail(
    customer_id: str,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> CustomerDetailOut:
    """Retrieve a company customer profile along with enquiry history."""
    return get_company_customer_detail(db, principal=principal, customer_id=customer_id)


@router.get("/{customer_id}/enquiries", response_model=List[CustomerEnquirySummaryOut])
def get_customer_enquiries(
    customer_id: str,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> List[CustomerEnquirySummaryOut]:
    """Retrieve enquiry history for a specific customer owned by the company."""
    return get_customer_enquiry_history(db, principal=principal, customer_id=customer_id)


@router.put("/{customer_id}", response_model=CustomerOut)
@router.patch("/{customer_id}", response_model=CustomerOut)
def put_or_patch_customer(
    customer_id: str,
    payload: CustomerUpdateRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> CustomerOut:
    """Update a customer profile belonging to the authenticated company."""
    return update_company_customer(
        db,
        principal=principal,
        customer_id=customer_id,
        payload=payload,
    )


@router.patch("/{customer_id}/deactivate", response_model=CustomerOut)
def deactivate_customer(
    customer_id: str,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> CustomerOut:
    """Safely deactivate a customer while preserving quotations, projects, payments, and files."""
    return set_company_customer_active_status(
        db, principal=principal, customer_id=customer_id, is_active=False
    )


@router.patch("/{customer_id}/activate", response_model=CustomerOut)
def activate_customer(
    customer_id: str,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> CustomerOut:
    """Reactivate a previously deactivated customer."""
    return set_company_customer_active_status(
        db, principal=principal, customer_id=customer_id, is_active=True
    )


@router.delete("/{customer_id}")
def remove_customer(
    customer_id: str,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Safely deactivate a customer record belonging to the authenticated company."""
    return delete_company_customer(db, principal=principal, customer_id=customer_id)
