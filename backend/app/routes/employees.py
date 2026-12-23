"""Company Admin employee management endpoints (Module 2)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.security import AuthPrincipal, require_company_admin
from app.database.connection import get_db
from app.schemas.employee import (
    EmployeeCreateRequest,
    EmployeeDetailOut,
    EmployeeOut,
    EmployeeUpdateRequest,
)
from app.services.employee_service import (
    create_company_employee,
    get_company_employee_detail,
    list_company_employees,
    set_employee_status,
    update_company_employee,
)

router = APIRouter(prefix="/api/company/employees", tags=["Company Employees"])


@router.get("", response_model=List[EmployeeOut])
def get_employees(
    search: Optional[str] = Query(default=None, max_length=120),
    status_filter: Optional[str] = Query(default=None, alias="status", max_length=40),
    role: Optional[str] = Query(default=None, max_length=100),
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> List[EmployeeOut]:
    """List employees belonging strictly to the authenticated company."""
    return list_company_employees(
        db,
        principal=principal,
        search=search,
        status_filter=status_filter,
        role=role,
    )


@router.post("", response_model=EmployeeOut, status_code=status.HTTP_201_CREATED)
def post_employee(
    payload: EmployeeCreateRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> EmployeeOut:
    """Create a new employee in the authenticated company."""
    return create_company_employee(db, principal=principal, payload=payload)


@router.get("/{employee_id}", response_model=EmployeeDetailOut)
def get_employee_detail(
    employee_id: str,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> EmployeeDetailOut:
    """View employee profile and assigned work summary."""
    return get_company_employee_detail(db, principal=principal, employee_id=employee_id)


@router.put("/{employee_id}", response_model=EmployeeOut)
@router.patch("/{employee_id}", response_model=EmployeeOut)
def put_or_patch_employee(
    employee_id: str,
    payload: EmployeeUpdateRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> EmployeeOut:
    """Edit employee details, role, or project assignments."""
    return update_company_employee(
        db,
        principal=principal,
        employee_id=employee_id,
        payload=payload,
    )


@router.patch("/{employee_id}/deactivate", response_model=EmployeeOut)
def deactivate_employee(
    employee_id: str,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> EmployeeOut:
    """Deactivate an employee while preserving audit/assignment history."""
    return set_employee_status(
        db,
        principal=principal,
        employee_id=employee_id,
        new_status="Inactive",
    )


@router.patch("/{employee_id}/activate", response_model=EmployeeOut)
def activate_employee(
    employee_id: str,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> EmployeeOut:
    """Reactivate an inactive employee."""
    return set_employee_status(
        db,
        principal=principal,
        employee_id=employee_id,
        new_status="Active",
    )
