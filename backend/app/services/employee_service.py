"""Service layer for Company Admin employee CRUD, deactivation, and assignment (Module 2)."""

from __future__ import annotations

import uuid
from typing import Iterable, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.core.security import AuthPrincipal, assert_company_ownership
from app.models.operations import Employee, Project
from app.schemas.employee import (
    EmployeeAssignedEnquirySummary,
    EmployeeCreateRequest,
    EmployeeDetailOut,
    EmployeeOut,
    EmployeeUpdateRequest,
)


def _validate_company_project_ids(
    db: Session,
    company_id: str,
    project_ids: Iterable[str],
) -> List[str]:
    cleaned = [pid.strip() for pid in project_ids if pid and pid.strip()]
    if not cleaned:
        return []
    unique_ids = list(dict.fromkeys(cleaned))
    projects = list(db.scalars(select(Project).where(Project.id.in_(unique_ids))).all())
    found_map = {p.id: p for p in projects}
    for pid in unique_ids:
        proj = found_map.get(pid)
        if proj is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project {pid} was not found.",
            )
        if proj.company_id != company_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: cannot assign project belonging to another company.",
            )
    return unique_ids


def _check_employee_duplicate_email(
    db: Session,
    company_id: str,
    email: str,
    exclude_employee_id: Optional[str] = None,
) -> None:
    norm = email.strip().lower()
    rows = list(db.scalars(select(Employee).where(Employee.company_id == company_id)).all())
    for emp in rows:
        if exclude_employee_id and emp.id == exclude_employee_id:
            continue
        if emp.email.strip().lower() == norm:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An employee with this email already exists in your company.",
            )


def _to_employee_out(emp: Employee) -> EmployeeOut:
    return EmployeeOut(
        id=emp.id,
        company_id=emp.company_id,
        name=emp.name,
        email=emp.email,
        contact=emp.contact,
        role=emp.role,
        assigned_projects=list(emp.assigned_projects or []),
        status=emp.status,
        assigned_enquiry_count=len(emp.assigned_enquiries or []),
        created_at=emp.created_at,
        updated_at=emp.updated_at,
    )


def get_owned_employee(
    db: Session,
    principal: AuthPrincipal,
    employee_id: str,
    require_active: bool = False,
) -> Employee:
    emp = db.scalar(
        select(Employee)
        .options(selectinload(Employee.assigned_enquiries))
        .where(Employee.id == employee_id)
    )
    if emp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )
    assert_company_ownership(principal, emp.company_id)
    if require_active and emp.status != "Active":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive employees cannot be assigned to new work.",
        )
    return emp


def list_company_employees(
    db: Session,
    principal: AuthPrincipal,
    search: Optional[str] = None,
    status_filter: Optional[str] = None,
    role: Optional[str] = None,
) -> List[EmployeeOut]:
    """List employees strictly scoped to the authenticated company."""
    stmt = (
        select(Employee)
        .options(selectinload(Employee.assigned_enquiries))
        .where(Employee.company_id == principal.company_id)
        .order_by(Employee.created_at.desc(), Employee.name.asc())
    )
    employees = list(db.scalars(stmt).all())

    clean_search = (search or "").strip().lower()
    clean_status = (status_filter or "").strip()
    clean_role = (role or "").strip().lower()

    results: List[EmployeeOut] = []
    for emp in employees:
        if clean_status and clean_status.lower() != "all" and emp.status != clean_status:
            continue
        if clean_role and clean_role != "all" and clean_role not in emp.role.lower():
            continue
        if clean_search:
            haystack = " ".join(
                [emp.id, emp.name, emp.email, emp.contact, emp.role]
            ).lower()
            if clean_search not in haystack:
                continue
        results.append(_to_employee_out(emp))
    return results


def create_company_employee(
    db: Session,
    principal: AuthPrincipal,
    payload: EmployeeCreateRequest,
) -> EmployeeOut:
    """Create a new employee under the authenticated company."""
    _check_employee_duplicate_email(db, principal.company_id, payload.email)
    valid_project_ids = _validate_company_project_ids(
        db, principal.company_id, payload.assigned_projects
    )

    emp = Employee(
        id=f"emp-{uuid.uuid4().hex[:12]}",
        company_id=principal.company_id,
        name=payload.name,
        email=payload.email,
        contact=payload.contact,
        role=payload.role,
        assigned_projects=valid_project_ids,
        status=payload.status,
    )
    try:
        db.add(emp)
        db.commit()
        db.refresh(emp)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create employee record.",
        ) from exc

    return EmployeeOut(
        id=emp.id,
        company_id=emp.company_id,
        name=emp.name,
        email=emp.email,
        contact=emp.contact,
        role=emp.role,
        assigned_projects=list(emp.assigned_projects or []),
        status=emp.status,
        assigned_enquiry_count=0,
        created_at=emp.created_at,
        updated_at=emp.updated_at,
    )


def get_company_employee_detail(
    db: Session,
    principal: AuthPrincipal,
    employee_id: str,
) -> EmployeeDetailOut:
    """Return full employee profile and assigned work summaries."""
    emp = get_owned_employee(db, principal, employee_id)
    return EmployeeDetailOut(
        id=emp.id,
        company_id=emp.company_id,
        name=emp.name,
        email=emp.email,
        contact=emp.contact,
        role=emp.role,
        assigned_projects=list(emp.assigned_projects or []),
        status=emp.status,
        assigned_enquiry_count=len(emp.assigned_enquiries or []),
        created_at=emp.created_at,
        updated_at=emp.updated_at,
        assigned_enquiries=[
            EmployeeAssignedEnquirySummary.model_validate(e)
            for e in (emp.assigned_enquiries or [])
        ],
    )


def update_company_employee(
    db: Session,
    principal: AuthPrincipal,
    employee_id: str,
    payload: EmployeeUpdateRequest,
) -> EmployeeOut:
    """Update employee details or assigned projects."""
    emp = get_owned_employee(db, principal, employee_id)

    if payload.email is not None:
        _check_employee_duplicate_email(
            db,
            principal.company_id,
            payload.email,
            exclude_employee_id=emp.id,
        )
        emp.email = payload.email
    if payload.name is not None:
        emp.name = payload.name
    if payload.contact is not None:
        emp.contact = payload.contact
    if payload.role is not None:
        emp.role = payload.role
    if payload.status is not None:
        emp.status = payload.status
    if payload.assigned_projects is not None:
        emp.assigned_projects = _validate_company_project_ids(
            db, principal.company_id, payload.assigned_projects
        )

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update employee record.",
        ) from exc

    return _to_employee_out(get_owned_employee(db, principal, emp.id))


def set_employee_status(
    db: Session,
    principal: AuthPrincipal,
    employee_id: str,
    new_status: str,
) -> EmployeeOut:
    """Activate or deactivate an employee without breaking historical references."""
    emp = get_owned_employee(db, principal, employee_id)
    try:
        emp.status = new_status
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update employee status.",
        ) from exc
    return _to_employee_out(get_owned_employee(db, principal, emp.id))
