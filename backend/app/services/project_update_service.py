"""Service layer for project progress updates with safe attachments and customer isolation (Module 6)."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Iterable, List

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.security import (
    AuthPrincipal,
    assert_company_ownership,
    assert_customer_ownership,
)
from app.models.operations import Project, ProjectUpdate
from app.schemas.project_update import ProjectUpdateCreatePayload, ProjectUpdateOut
from app.services.notification_service import record_notification
from app.services.storage_service import storage_service


def _get_project_for_admin(
    db: Session,
    principal: AuthPrincipal,
    project_id: str,
) -> Project:
    project = db.scalar(select(Project).where(Project.id == project_id))
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    assert_company_ownership(principal, project.company_id)
    return project


def _get_project_for_customer(
    db: Session,
    principal: AuthPrincipal,
    project_id: str,
) -> Project:
    project = db.scalar(select(Project).where(Project.id == project_id))
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    assert_customer_ownership(principal, project.company_id, project.customer_id)
    return project


async def create_project_update(
    db: Session,
    principal: AuthPrincipal,
    project_id: str,
    payload: ProjectUpdateCreatePayload,
    attachments: Iterable[UploadFile] = (),
) -> ProjectUpdateOut:
    """Post a progress update + validated attachments on a company-owned project."""
    project = _get_project_for_admin(db, principal, project_id)
    saved_urls = await storage_service.save_company_files(
        "project_updates",
        project.company_id,
        attachments,
        allow_pdf=True,
        max_files=5,
        db=db,
    )
    update_date = (payload.update_date or date.today().isoformat()).strip()

    row = ProjectUpdate(
        id=f"UPD-{uuid.uuid4().hex[:10].upper()}",
        company_id=project.company_id,
        project_id=project.id,
        customer_id=project.customer_id,
        title=payload.title,
        description=payload.description.strip(),
        update_date=update_date,
        attachments=saved_urls,
        created_by_user_id=principal.subject,
    )

    summary_list = list(project.progress_updates or [])
    summary_list.insert(
        0,
        {
            "id": row.id,
            "title": row.title,
            "message": row.description or row.title,
            "date": row.update_date,
            "attachments": saved_urls,
        },
    )
    project.progress_updates = summary_list

    record_notification(
        db,
        company_id=project.company_id,
        customer_id=project.customer_id,
        audience="customer",
        category="Project",
        title=f"Project Update: {row.title}",
        message=row.description or f"New progress update posted for {project.name}.",
    )

    try:
        db.add(row)
        db.commit()
        db.refresh(row)
    except SQLAlchemyError as exc:
        storage_service.cleanup_failed_commit(db, saved_urls)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save project update.",
        ) from exc
    except Exception:
        storage_service.cleanup_failed_commit(db, saved_urls)
        db.rollback()
        raise

    return ProjectUpdateOut.model_validate(row)


def list_company_project_updates(
    db: Session,
    principal: AuthPrincipal,
    project_id: str,
) -> List[ProjectUpdateOut]:
    """List full update history for a company-owned project."""
    project = _get_project_for_admin(db, principal, project_id)
    stmt = (
        select(ProjectUpdate)
        .where(
            ProjectUpdate.company_id == project.company_id,
            ProjectUpdate.project_id == project.id,
        )
        .order_by(ProjectUpdate.update_date.desc(), ProjectUpdate.created_at.desc())
    )
    return [ProjectUpdateOut.model_validate(u) for u in db.scalars(stmt).all()]


def list_customer_project_updates(
    db: Session,
    principal: AuthPrincipal,
    project_id: str,
) -> List[ProjectUpdateOut]:
    """List project updates strictly for a project owned by the authenticated customer."""
    project = _get_project_for_customer(db, principal, project_id)
    stmt = (
        select(ProjectUpdate)
        .where(
            ProjectUpdate.company_id == project.company_id,
            ProjectUpdate.project_id == project.id,
            ProjectUpdate.customer_id == principal.customer_id,
        )
        .order_by(ProjectUpdate.update_date.desc(), ProjectUpdate.created_at.desc())
    )
    return [ProjectUpdateOut.model_validate(u) for u in db.scalars(stmt).all()]
