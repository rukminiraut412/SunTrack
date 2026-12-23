"""Company Admin project management endpoints (Module 5)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.security import AuthPrincipal, require_company_admin
from app.database.connection import get_db
from app.schemas.project import (
    ProjectAssignEmployeeRequest,
    ProjectAssignEmployeesRequest,
    ProjectCreateRequest,
    ProjectMilestoneCreateRequest,
    ProjectOut,
    ProjectStatusUpdateRequest,
    ProjectUpdateRequest,
)
from app.schemas.project_update import ProjectUpdateCreatePayload, ProjectUpdateOut
from app.services.project_service import (
    add_project_milestone,
    assign_employees_to_project,
    assign_single_employee_to_project,
    create_company_project,
    get_company_project_detail,
    list_company_projects,
    toggle_project_milestone,
    update_company_project,
    update_company_project_status,
)
from app.services.project_update_service import (
    create_project_update,
    list_company_project_updates,
)

router = APIRouter(prefix="/api/company/projects", tags=["Company Projects"])


@router.get("", response_model=List[ProjectOut])
def get_projects(
    search: Optional[str] = Query(default=None, max_length=120),
    status_filter: Optional[str] = Query(default=None, alias="status", max_length=40),
    customer_id: Optional[str] = Query(default=None, max_length=64),
    employee_id: Optional[str] = Query(default=None, max_length=64),
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> List[ProjectOut]:
    """List projects belonging strictly to the authenticated company."""
    return list_company_projects(
        db,
        principal=principal,
        search=search,
        status_filter=status_filter,
        customer_id=customer_id,
        employee_id=employee_id,
    )


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def post_project(
    payload: ProjectCreateRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> ProjectOut:
    """Create a solar installation project (validating accepted quotation & duplicates)."""
    return create_company_project(db, principal=principal, payload=payload)


@router.get("/{project_id}", response_model=ProjectOut)
def get_project_detail(
    project_id: str,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> ProjectOut:
    """Retrieve full details and progress milestones of a company project."""
    return get_company_project_detail(db, principal=principal, project_id=project_id)


@router.put("/{project_id}", response_model=ProjectOut)
@router.patch("/{project_id}", response_model=ProjectOut)
def put_or_patch_project(
    project_id: str,
    payload: ProjectUpdateRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> ProjectOut:
    """Update project installation details or target dates."""
    return update_company_project(
        db, principal=principal, project_id=project_id, payload=payload
    )


@router.patch("/{project_id}/status", response_model=ProjectOut)
def patch_project_status(
    project_id: str,
    payload: ProjectStatusUpdateRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> ProjectOut:
    """Update project status and notify customer."""
    return update_company_project_status(
        db, principal=principal, project_id=project_id, payload=payload
    )


@router.patch("/{project_id}/assign-employees", response_model=ProjectOut)
def patch_project_employees(
    project_id: str,
    payload: ProjectAssignEmployeesRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> ProjectOut:
    """Assign active employees to a project."""
    return assign_employees_to_project(
        db, principal=principal, project_id=project_id, payload=payload
    )


@router.patch("/{project_id}/assign-employee", response_model=ProjectOut)
def patch_project_single_employee(
    project_id: str,
    payload: ProjectAssignEmployeeRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> ProjectOut:
    """Assign or unassign the installation engineer on a project."""
    return assign_single_employee_to_project(
        db, principal=principal, project_id=project_id, payload=payload
    )


@router.post("/{project_id}/milestones", response_model=ProjectOut)
def post_project_milestone(
    project_id: str,
    payload: ProjectMilestoneCreateRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> ProjectOut:
    """Add a milestone item to a project checklist."""
    return add_project_milestone(
        db, principal=principal, project_id=project_id, payload=payload
    )


@router.patch("/{project_id}/milestones/{milestone_id}", response_model=ProjectOut)
def patch_toggle_project_milestone(
    project_id: str,
    milestone_id: str,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> ProjectOut:
    """Toggle milestone completion and recalculate project progress percentage."""
    return toggle_project_milestone(
        db, principal=principal, project_id=project_id, milestone_id=milestone_id
    )


@router.get("/{project_id}/updates", response_model=List[ProjectUpdateOut])
def get_project_updates(
    project_id: str,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> List[ProjectUpdateOut]:
    """List progress update history for a company-owned project."""
    return list_company_project_updates(
        db, principal=principal, project_id=project_id
    )


@router.post(
    "/{project_id}/updates",
    response_model=ProjectUpdateOut,
    status_code=status.HTTP_201_CREATED,
)
async def post_project_update(
    project_id: str,
    title: str = Form(...),
    description: str = Form(default=""),
    update_date: Optional[str] = Form(default=None),
    attachments: List[UploadFile] = File(default=[]),
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> ProjectUpdateOut:
    """Publish a progress update with optional photo/PDF attachments for a project."""
    try:
        payload = ProjectUpdateCreatePayload(
            title=title,
            description=description,
            update_date=update_date,
        )
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc

    return await create_project_update(
        db,
        principal=principal,
        project_id=project_id,
        payload=payload,
        attachments=attachments,
    )
