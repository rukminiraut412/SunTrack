from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel


class RootResponse(BaseModel):
    """Root API metadata response."""

    service: str
    version: str
    status: str
    docs_url: str
    health_url: str
    ready_url: str


class HealthResponse(BaseModel):
    """System liveness and basic health check response."""

    status: Literal["ok", "degraded"]
    service: str
    version: str
    environment: str
    database: Literal["connected", "not_configured", "unreachable"]
    uploads_ready: bool
    timestamp: datetime


class ReadinessResponse(BaseModel):
    """Database readiness probe response."""

    ready: bool
    database: Literal["connected", "not_configured", "unreachable"]
    detail: Optional[str] = None
    timestamp: datetime
