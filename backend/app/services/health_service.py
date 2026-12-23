from datetime import datetime, timezone

from app.core.config import get_settings
from app.database.connection import check_database_health
from app.schemas.health import HealthResponse, ReadinessResponse, RootResponse


def get_root_info() -> RootResponse:
    settings = get_settings()
    return RootResponse(
        service=settings.app_name,
        version=settings.app_version,
        status="running",
        docs_url="/docs",
        health_url="/api/health",
        ready_url="/api/ready",
    )


def get_health_status() -> HealthResponse:
    settings = get_settings()
    db_status = check_database_health()
    uploads_ready = settings.upload_path.exists() and settings.upload_path.is_dir()

    overall = "ok" if db_status in ("connected", "not_configured") else "degraded"

    return HealthResponse(
        status=overall,
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        database=db_status,
        uploads_ready=uploads_ready,
        timestamp=datetime.now(timezone.utc),
    )


def get_readiness_status() -> ReadinessResponse:
    db_status = check_database_health()
    is_ready = db_status == "connected"

    detail = None
    if db_status == "not_configured":
        detail = "PostgreSQL DATABASE_URL is not configured."
    elif db_status == "unreachable":
        detail = "PostgreSQL database is unreachable."

    return ReadinessResponse(
        ready=is_ready,
        database=db_status,
        detail=detail,
        timestamp=datetime.now(timezone.utc),
    )
