"""Company Admin enquiry management endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.security import AuthPrincipal, require_company_admin
from app.database.connection import get_db
from app.schemas.employee import EnquiryAssignEmployeeRequest
from app.schemas.enquiry import CompanyEnquiryOut, EnquiryStatusUpdateRequest
from app.services.enquiry_service import (
    assign_employee_to_enquiry,
    get_company_enquiry,
    list_company_enquiries,
    update_company_enquiry_status,
)

router = APIRouter(prefix="/api/company/enquiries", tags=["Company Enquiries"])


@router.get("", response_model=List[CompanyEnquiryOut])
def get_enquiries(
    search: Optional[str] = Query(default=None, max_length=120),
    status_filter: Optional[str] = Query(default=None, alias="status", max_length=40),
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> List[CompanyEnquiryOut]:
    """List enquiries belonging only to the authenticated company admin."""
    return list_company_enquiries(
        db,
        principal=principal,
        search=search,
        status_filter=status_filter,
    )


@router.get("/{enquiry_id}", response_model=CompanyEnquiryOut)
def get_enquiry_detail(
    enquiry_id: str,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> CompanyEnquiryOut:
    """Retrieve full details for a single enquiry owned by the authenticated company."""
    return get_company_enquiry(db, principal=principal, enquiry_id=enquiry_id)


@router.patch("/{enquiry_id}/status", response_model=CompanyEnquiryOut)
def patch_enquiry_status(
    enquiry_id: str,
    payload: EnquiryStatusUpdateRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> CompanyEnquiryOut:
    """Update enquiry status for an enquiry owned by the authenticated company."""
    return update_company_enquiry_status(
        db,
        principal=principal,
        enquiry_id=enquiry_id,
        payload=payload,
    )


@router.patch("/{enquiry_id}/assign-employee", response_model=CompanyEnquiryOut)
def patch_enquiry_employee(
    enquiry_id: str,
    payload: EnquiryAssignEmployeeRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> CompanyEnquiryOut:
    """Assign an active company employee to an enquiry."""
    return assign_employee_to_enquiry(
        db,
        principal=principal,
        enquiry_id=enquiry_id,
        payload=payload,
    )
