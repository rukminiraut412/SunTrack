"""Company Admin site visit management endpoints (Module 3)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.security import AuthPrincipal, require_company_admin
from app.database.connection import get_db
from app.schemas.site_visit import (
    SiteVisitAssignEmployeeRequest,
    SiteVisitCancelRequest,
    SiteVisitCompleteRequest,
    SiteVisitOut,
    SiteVisitRescheduleRequest,
    SiteVisitScheduleRequest,
)
from app.services.site_visit_service import (
    assign_site_visit_employee,
    cancel_site_visit,
    complete_site_visit,
    get_company_site_visit_detail,
    list_company_site_visits,
    reschedule_site_visit,
    schedule_site_visit,
)

router = APIRouter(prefix="/api/company/site-visits", tags=["Company Site Visits"])


@router.get("", response_model=List[SiteVisitOut])
def get_site_visits(
    search: Optional[str] = Query(default=None, max_length=120),
    status_filter: Optional[str] = Query(default=None, alias="status", max_length=40),
    customer_id: Optional[str] = Query(default=None, max_length=64),
    enquiry_id: Optional[str] = Query(default=None, max_length=64),
    employee_id: Optional[str] = Query(default=None, max_length=64),
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> List[SiteVisitOut]:
    """List site visits belonging to the authenticated company."""
    return list_company_site_visits(
        db,
        principal=principal,
        search=search,
        status_filter=status_filter,
        customer_id=customer_id,
        enquiry_id=enquiry_id,
        employee_id=employee_id,
    )


@router.post("", response_model=SiteVisitOut, status_code=status.HTTP_201_CREATED)
def post_site_visit(
    payload: SiteVisitScheduleRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> SiteVisitOut:
    """Schedule a new rooftop site visit."""
    return schedule_site_visit(db, principal=principal, payload=payload)


@router.get("/{visit_id}", response_model=SiteVisitOut)
def get_site_visit_detail(
    visit_id: str,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> SiteVisitOut:
    """View a site visit including its status & scheduling history."""
    return get_company_site_visit_detail(db, principal=principal, visit_id=visit_id)


@router.patch("/{visit_id}/reschedule", response_model=SiteVisitOut)
def patch_reschedule_site_visit(
    visit_id: str,
    payload: SiteVisitRescheduleRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> SiteVisitOut:
    """Reschedule an active site visit."""
    return reschedule_site_visit(db, principal=principal, visit_id=visit_id, payload=payload)


@router.patch("/{visit_id}/complete", response_model=SiteVisitOut)
def patch_complete_site_visit(
    visit_id: str,
    payload: SiteVisitCompleteRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> SiteVisitOut:
    """Mark a site visit completed."""
    return complete_site_visit(db, principal=principal, visit_id=visit_id, payload=payload)


@router.patch("/{visit_id}/cancel", response_model=SiteVisitOut)
def patch_cancel_site_visit(
    visit_id: str,
    payload: SiteVisitCancelRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> SiteVisitOut:
    """Cancel an upcoming or rescheduled site visit."""
    return cancel_site_visit(db, principal=principal, visit_id=visit_id, payload=payload)


@router.patch("/{visit_id}/assign-employee", response_model=SiteVisitOut)
def patch_assign_site_visit_employee(
    visit_id: str,
    payload: SiteVisitAssignEmployeeRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> SiteVisitOut:
    """Assign an active employee to a site visit."""
    return assign_site_visit_employee(
        db, principal=principal, visit_id=visit_id, payload=payload
    )
