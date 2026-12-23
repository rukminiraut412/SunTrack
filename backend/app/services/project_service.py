"""Service layer for solar installation projects, progress tracking, and duplicate prevention (Module 5)."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.security import AuthPrincipal, assert_company_ownership
from app.models.customer import Customer
from app.models.operations import Employee, Project, Quotation
from app.schemas.project import (
    ProjectAssignEmployeeRequest,
    ProjectAssignEmployeesRequest,
    ProjectCreateRequest,
    ProjectMilestoneCreateRequest,
    ProjectOut,
    ProjectStatusUpdateRequest,
    ProjectUpdateRequest,
)
from app.services.notification_service import record_notification

DEFAULT_MILESTONES = [
    ("ms-1", "Site Survey & Engineering Design"),
    ("ms-2", "Net Metering Application"),
    ("ms-3", "Mounting Structure & Panel Installation"),
    ("ms-4", "Inverter & Electrical Wiring"),
    ("ms-5", "Testing & Commissioning"),
    ("ms-6", "Final Handover"),
]


def _default_milestones() -> List[Dict[str, Any]]:
    return [
        {"id": mid, "title": title, "completed": False, "completed_at": None}
        for mid, title in DEFAULT_MILESTONES
    ]


def _compute_progress(milestones: List[Dict[str, Any]]) -> int:
    if not milestones:
        return 0
    done = sum(1 for item in milestones if bool(item.get("completed")))
    return int(round((done / len(milestones)) * 100))


def serialize_project(project: Project) -> ProjectOut:
    return ProjectOut(
        id=project.id,
        company_id=project.company_id,
        customer_id=project.customer_id,
        customer_name=project.customer.name if project.customer else "Customer",
        quotation_id=project.quotation_id,
        quotation_number=project.quotation.quotation_number
        if project.quotation
        else None,
        name=project.name,
        system_capacity=project.system_capacity,
        start_date=project.start_date,
        expected_completion=project.expected_completion,
        actual_completion_date=project.actual_completion_date,
        description=project.description,
        site_location=project.site_location,
        installation_address=project.installation_address,
        net_metering_status=project.net_metering_status,
        status=project.status,
        progress_percentage=int(project.progress_percentage or 0),
        assigned_employee_id=project.assigned_employee_id,
        assigned_employee_name=project.assigned_employee.name
        if project.assigned_employee
        else None,
        assigned_employee_ids=list(project.assigned_employee_ids or []),
        milestones=list(project.milestones or []),
        progress_updates=list(project.progress_updates or []),
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def _validate_active_employees(
    db: Session,
    principal: AuthPrincipal,
    employee_ids: List[str],
) -> List[str]:
    """Validate active company-owned employees in a single batched query."""
    clean_ids = list(
        dict.fromkeys(eid.strip() for eid in employee_ids if eid and eid.strip())
    )
    if not clean_ids:
        return []
    employees = list(
        db.scalars(select(Employee).where(Employee.id.in_(clean_ids))).all()
    )
    emp_map = {emp.id: emp for emp in employees}
    for emp_id in clean_ids:
        emp = emp_map.get(emp_id)
        if emp is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Employee not found.",
            )
        assert_company_ownership(principal, emp.company_id)
        if emp.status != "Active":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Inactive employees cannot be assigned to new work.",
            )
    return clean_ids


def _get_owned_project(
    db: Session,
    principal: AuthPrincipal,
    project_id: str,
) -> Project:
    proj = db.scalar(
        select(Project)
        .options(
            joinedload(Project.customer),
            joinedload(Project.quotation),
            joinedload(Project.assigned_employee),
        )
        .where(Project.id == project_id)
    )
    if proj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    assert_company_ownership(principal, proj.company_id)
    return proj


def _sync_employee_project_links(
    db: Session,
    company_id: str,
    project_id: str,
    assigned_emp_ids: List[str],
) -> None:
    """Keep Employee.assigned_projects synchronized with project assignments."""
    target_set = set(assigned_emp_ids)
    company_employees = list(
        db.scalars(select(Employee).where(Employee.company_id == company_id)).all()
    )
    for emp in company_employees:
        current = list(emp.assigned_projects or [])
        if emp.id in target_set:
            if project_id not in current:
                current.append(project_id)
                emp.assigned_projects = current
        else:
            if project_id in current:
                emp.assigned_projects = [pid for pid in current if pid != project_id]


def list_company_projects(
    db: Session,
    principal: AuthPrincipal,
    search: Optional[str] = None,
    status_filter: Optional[str] = None,
    customer_id: Optional[str] = None,
    employee_id: Optional[str] = None,
) -> List[ProjectOut]:
    """List projects belonging strictly to the authenticated company."""
    stmt = (
        select(Project)
        .options(
            joinedload(Project.customer),
            joinedload(Project.quotation),
            joinedload(Project.assigned_employee),
        )
        .where(Project.company_id == principal.company_id)
        .order_by(Project.created_at.desc(), Project.id.desc())
    )
    rows = list(db.scalars(stmt).all())

    clean_search = (search or "").strip().lower()
    clean_status = (status_filter or "").strip()

    results: List[ProjectOut] = []
    for row in rows:
        if clean_status and clean_status.lower() != "all" and row.status != clean_status:
            continue
        if customer_id and row.customer_id != customer_id:
            continue
        if employee_id:
            emp_ids = set(row.assigned_employee_ids or [])
            if row.assigned_employee_id != employee_id and employee_id not in emp_ids:
                continue

        item = serialize_project(row)
        if clean_search:
            haystack = " ".join(
                [
                    item.id,
                    item.name,
                    item.customer_name,
                    item.site_location,
                    item.quotation_number or "",
                ]
            ).lower()
            if clean_search not in haystack:
                continue
        results.append(item)
    return results


def create_company_project(
    db: Session,
    principal: AuthPrincipal,
    payload: ProjectCreateRequest,
) -> ProjectOut:
    """Create a solar installation project, enforcing accepted quotation and no duplicates."""
    quotation: Optional[Quotation] = None
    if payload.quotation_id and payload.quotation_id.strip():
        quotation = db.scalar(
            select(Quotation).where(Quotation.id == payload.quotation_id.strip())
        )
        if quotation is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Quotation not found.",
            )
        assert_company_ownership(principal, quotation.company_id)

        if quotation.status != "Accepted":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Projects can only be created from an Accepted quotation.",
            )

        existing_for_quote = db.scalar(
            select(Project.id).where(Project.quotation_id == quotation.id)
        )
        if existing_for_quote is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A project has already been created for this quotation.",
            )

    target_customer_id = (payload.customer_id or "").strip() or (
        quotation.customer_id if quotation else ""
    )
    if not target_customer_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A valid customer_id or accepted quotation_id is required.",
        )

    customer = db.scalar(select(Customer).where(Customer.id == target_customer_id))
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found.",
        )
    assert_company_ownership(principal, customer.company_id)

    if quotation and quotation.customer_id != customer.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Quotation belongs to a different customer.",
        )

    # Prevent duplicate project with exact same name under same customer
    dup_name = db.scalar(
        select(Project.id).where(
            Project.company_id == principal.company_id,
            Project.customer_id == customer.id,
            func.lower(Project.name) == payload.name.strip().lower(),
        )
    )
    if dup_name is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A project with this name already exists for this customer.",
        )

    requested_emp_ids: List[str] = []
    if payload.assigned_employee_id and payload.assigned_employee_id.strip():
        requested_emp_ids.append(payload.assigned_employee_id.strip())
    requested_emp_ids.extend(payload.assigned_employee_ids or [])

    clean_emp_ids = _validate_active_employees(
        db, principal, requested_emp_ids
    )

    capacity = payload.system_capacity or (quotation.system_capacity if quotation else 0.0)
    if capacity <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="System capacity (kW) must be greater than zero.",
        )

    milestones_data = (
        [m.model_dump() for m in payload.milestones]
        if payload.milestones
        else _default_milestones()
    )
    progress_pct = 100 if payload.status == "Completed" else _compute_progress(milestones_data)
    actual_completion = (
        date.today().isoformat() if payload.status == "Completed" else None
    )

    project = Project(
        id=f"PRJ-{uuid.uuid4().hex[:10].upper()}",
        company_id=principal.company_id,
        customer_id=customer.id,
        quotation_id=quotation.id if quotation else None,
        name=payload.name.strip(),
        system_capacity=float(capacity),
        start_date=payload.start_date,
        expected_completion=payload.expected_completion,
        actual_completion_date=actual_completion,
        description=payload.description.strip(),
        site_location=(payload.site_location or customer.location).strip(),
        installation_address=(payload.installation_address or customer.address).strip(),
        net_metering_status=payload.net_metering_status.strip() or "Pending",
        status=payload.status,
        progress_percentage=progress_pct,
        assigned_employee_id=clean_emp_ids[0] if clean_emp_ids else None,
        assigned_employee_ids=clean_emp_ids,
        milestones=milestones_data,
        progress_updates=[],
    )

    record_notification(
        db,
        company_id=principal.company_id,
        customer_id=customer.id,
        audience="customer",
        category="Project",
        title=f"Solar Project Created: {project.name}",
        message=(
            f"Your {project.system_capacity} kW installation project ({project.name}) "
            f"is scheduled from {project.start_date} to {project.expected_completion}."
        ),
    )

    try:
        db.add(project)
        db.flush()
        _sync_employee_project_links(
            db, principal.company_id, project.id, clean_emp_ids
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A project already exists for this quotation.",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create project.",
        ) from exc

    return serialize_project(_get_owned_project(db, principal, project.id))


def get_company_project_detail(
    db: Session,
    principal: AuthPrincipal,
    project_id: str,
) -> ProjectOut:
    return serialize_project(_get_owned_project(db, principal, project_id))


def update_company_project(
    db: Session,
    principal: AuthPrincipal,
    project_id: str,
    payload: ProjectUpdateRequest,
) -> ProjectOut:
    """Update project installation details, dates, net-metering, or status."""
    project = _get_owned_project(db, principal, project_id)
    prev_status = project.status

    if payload.name is not None:
        project.name = payload.name
    if payload.system_capacity is not None:
        project.system_capacity = payload.system_capacity
    if payload.start_date is not None:
        project.start_date = payload.start_date
    if payload.expected_completion is not None:
        project.expected_completion = payload.expected_completion
    if payload.description is not None:
        project.description = payload.description.strip()
    if payload.site_location is not None:
        project.site_location = payload.site_location.strip()
    if payload.installation_address is not None:
        project.installation_address = payload.installation_address.strip()
    if payload.net_metering_status is not None:
        project.net_metering_status = payload.net_metering_status.strip()
    if payload.progress_percentage is not None:
        project.progress_percentage = payload.progress_percentage
    if payload.actual_completion_date is not None:
        project.actual_completion_date = payload.actual_completion_date.strip() or None
    if payload.status is not None:
        project.status = payload.status
        if payload.status == "Completed" and not project.actual_completion_date:
            project.actual_completion_date = date.today().isoformat()
        if payload.status == "Completed" and project.progress_percentage < 100:
            project.progress_percentage = 100

    if payload.assigned_employee_ids is not None or payload.assigned_employee_id is not None:
        prev_primary = project.assigned_employee_id
        next_emp_ids: List[str] = []
        if payload.assigned_employee_id and payload.assigned_employee_id.strip():
            next_emp_ids.append(payload.assigned_employee_id.strip())
        if payload.assigned_employee_ids is not None:
            next_emp_ids.extend(payload.assigned_employee_ids)
        elif project.assigned_employee_ids:
            # Preserve co-assigned secondary engineers when only primary assigned_employee_id is changed
            next_emp_ids.extend(
                eid
                for eid in project.assigned_employee_ids
                if eid and eid != prev_primary
            )
        clean_emp_ids = _validate_active_employees(db, principal, next_emp_ids)
        project.assigned_employee_ids = clean_emp_ids
        project.assigned_employee_id = clean_emp_ids[0] if clean_emp_ids else None
        _sync_employee_project_links(
            db, principal.company_id, project.id, clean_emp_ids
        )

    if payload.status is not None and payload.status != prev_status:
        record_notification(
            db,
            company_id=principal.company_id,
            customer_id=project.customer_id,
            audience="customer",
            category="Project",
            title=f"Project Status Updated: {project.status}",
            message=f"Project {project.name} is now '{project.status}'.",
        )

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update project.",
        ) from exc

    return serialize_project(_get_owned_project(db, principal, project.id))


def update_company_project_status(
    db: Session,
    principal: AuthPrincipal,
    project_id: str,
    payload: ProjectStatusUpdateRequest,
) -> ProjectOut:
    return update_company_project(
        db,
        principal,
        project_id,
        ProjectUpdateRequest(
            status=payload.status,
            actual_completion_date=payload.actual_completion_date,
        ),
    )


def assign_employees_to_project(
    db: Session,
    principal: AuthPrincipal,
    project_id: str,
    payload: ProjectAssignEmployeesRequest,
) -> ProjectOut:
    """Assign active employees to a company project and synchronize employee records."""
    project = _get_owned_project(db, principal, project_id)
    clean_emp_ids = _validate_active_employees(db, principal, payload.employee_ids)

    project.assigned_employee_ids = clean_emp_ids
    project.assigned_employee_id = clean_emp_ids[0] if clean_emp_ids else None
    _sync_employee_project_links(db, principal.company_id, project.id, clean_emp_ids)

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to assign employees to project.",
        ) from exc

    return serialize_project(_get_owned_project(db, principal, project.id))


def assign_single_employee_to_project(
    db: Session,
    principal: AuthPrincipal,
    project_id: str,
    payload: ProjectAssignEmployeeRequest,
) -> ProjectOut:
    """Assign or unassign the primary installation engineer while preserving co-assigned crew."""
    project = _get_owned_project(db, principal, project_id)
    prev_primary = project.assigned_employee_id
    clean_id = (payload.employee_id or "").strip()
    next_ids: List[str] = [clean_id] if clean_id else []
    next_ids.extend(
        eid
        for eid in (project.assigned_employee_ids or [])
        if eid and eid != prev_primary and eid != clean_id
    )
    return assign_employees_to_project(
        db,
        principal,
        project_id,
        ProjectAssignEmployeesRequest(employee_ids=next_ids),
    )


def add_project_milestone(
    db: Session,
    principal: AuthPrincipal,
    project_id: str,
    payload: ProjectMilestoneCreateRequest,
) -> ProjectOut:
    project = _get_owned_project(db, principal, project_id)
    milestones = list(project.milestones or [])
    milestones.append(
        {
            "id": f"ms-{uuid.uuid4().hex[:8]}",
            "title": payload.title,
            "completed": False,
            "completed_at": None,
        }
    )
    project.milestones = milestones
    project.progress_percentage = _compute_progress(milestones)

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to add project milestone.",
        ) from exc

    return serialize_project(_get_owned_project(db, principal, project.id))


def toggle_project_milestone(
    db: Session,
    principal: AuthPrincipal,
    project_id: str,
    milestone_id: str,
) -> ProjectOut:
    project = _get_owned_project(db, principal, project_id)
    milestones = list(project.milestones or [])
    target = None
    updated_list: List[Dict[str, Any]] = []
    for item in milestones:
        copy = dict(item)
        if copy.get("id") == milestone_id:
            next_done = not bool(copy.get("completed"))
            copy["completed"] = next_done
            copy["completed_at"] = date.today().isoformat() if next_done else None
            target = copy
        updated_list.append(copy)

    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project milestone not found.",
        )

    project.milestones = updated_list
    project.progress_percentage = _compute_progress(updated_list)
    if project.progress_percentage > 0 and project.status == "Pending":
        project.status = "In Progress"

    if target["completed"]:
        record_notification(
            db,
            company_id=principal.company_id,
            customer_id=project.customer_id,
            audience="customer",
            category="Project",
            title=f"Milestone Completed: {target['title']}",
            message=(
                f"Milestone '{target['title']}' for project {project.name} "
                f"is completed ({project.progress_percentage}% overall progress)."
            ),
        )

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update project milestone.",
        ) from exc

    return serialize_project(_get_owned_project(db, principal, project.id))
