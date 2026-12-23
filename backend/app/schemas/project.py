"""Schemas for Company Admin project management APIs (Module 5)."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

AllowedProjectStatus = Literal["Pending", "In Progress", "Completed", "On Hold"]


class ProjectMilestoneItem(BaseModel):
    """Checklist milestone inside a solar installation project."""

    id: str = Field(..., min_length=1, max_length=64)
    title: str = Field(..., min_length=2, max_length=200)
    completed: bool = False
    completed_at: Optional[str] = None


class ProjectCreateRequest(BaseModel):
    """Payload to create a project from an accepted quotation or customer record."""

    customer_id: Optional[str] = Field(default=None, max_length=64)
    quotation_id: Optional[str] = Field(default=None, max_length=64)
    name: str = Field(..., min_length=2, max_length=200)
    system_capacity: Optional[float] = Field(default=None, gt=0, le=100000)
    start_date: str = Field(..., min_length=8, max_length=32)
    expected_completion: str = Field(..., min_length=8, max_length=32)
    description: str = Field(default="", max_length=3000)
    site_location: Optional[str] = Field(default=None, max_length=150)
    installation_address: Optional[str] = Field(default=None, max_length=1000)
    net_metering_status: str = Field(default="Pending", max_length=64)
    status: AllowedProjectStatus = "Pending"
    assigned_employee_id: Optional[str] = Field(default=None, max_length=64)
    assigned_employee_ids: List[str] = Field(default_factory=list)
    milestones: Optional[List[ProjectMilestoneItem]] = None

    @field_validator("name", "start_date", "expected_completion", mode="before")
    @classmethod
    def strip_required(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Field cannot be blank.")
            return cleaned
        return value


class ProjectUpdateRequest(BaseModel):
    """Payload to update project installation details or dates."""

    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    system_capacity: Optional[float] = Field(default=None, gt=0, le=100000)
    start_date: Optional[str] = Field(default=None, min_length=8, max_length=32)
    expected_completion: Optional[str] = Field(default=None, min_length=8, max_length=32)
    description: Optional[str] = Field(default=None, max_length=3000)
    site_location: Optional[str] = Field(default=None, max_length=150)
    installation_address: Optional[str] = Field(default=None, max_length=1000)
    net_metering_status: Optional[str] = Field(default=None, max_length=64)
    progress_percentage: Optional[int] = Field(default=None, ge=0, le=100)
    actual_completion_date: Optional[str] = Field(default=None, max_length=32)
    status: Optional[AllowedProjectStatus] = None
    assigned_employee_id: Optional[str] = Field(default=None, max_length=64)
    assigned_employee_ids: Optional[List[str]] = None


class ProjectStatusUpdateRequest(BaseModel):
    """Update project status and optional actual completion date."""

    status: AllowedProjectStatus
    actual_completion_date: Optional[str] = Field(default=None, max_length=32)


class ProjectAssignEmployeesRequest(BaseModel):
    """Assign one or more active company employees to a project."""

    employee_ids: List[str] = Field(default_factory=list)


class ProjectAssignEmployeeRequest(BaseModel):
    """Assign or unassign a single primary project installation engineer."""

    employee_id: Optional[str] = Field(default=None, max_length=64)


class ProjectMilestoneCreateRequest(BaseModel):
    """Add a new milestone checklist step to a project."""

    title: str = Field(..., min_length=2, max_length=200)

    @field_validator("title", mode="before")
    @classmethod
    def strip_title(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Milestone title cannot be blank.")
            return cleaned
        return value


class ProjectOut(BaseModel):
    """Solar installation project response."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    customer_id: str
    customer_name: str
    quotation_id: Optional[str] = None
    quotation_number: Optional[str] = None
    name: str
    system_capacity: float
    start_date: str
    expected_completion: str
    actual_completion_date: Optional[str] = None
    description: str
    site_location: str
    installation_address: str
    net_metering_status: str
    status: str
    progress_percentage: int
    assigned_employee_id: Optional[str] = None
    assigned_employee_name: Optional[str] = None
    assigned_employee_ids: List[str]
    milestones: List[Dict[str, Any]]
    progress_updates: List[Dict[str, Any]]
    created_at: datetime
    updated_at: datetime
