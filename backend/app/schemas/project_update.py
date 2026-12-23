"""Schemas for Company Admin and Customer project progress updates (Module 6)."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProjectUpdateCreatePayload(BaseModel):
    """Validated fields for creating a project progress update."""

    title: str = Field(..., min_length=2, max_length=200)
    description: str = Field(default="", max_length=3000)
    update_date: Optional[str] = Field(default=None, max_length=32)

    @field_validator("title", mode="before")
    @classmethod
    def strip_title(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Update title cannot be blank.")
            return cleaned
        return value


class ProjectUpdateOut(BaseModel):
    """Project update history entry returned to company admins and owning customers."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    project_id: str
    customer_id: str
    title: str
    description: str
    update_date: str
    attachments: List[str]
    created_by_user_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
