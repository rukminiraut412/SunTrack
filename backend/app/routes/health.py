from fastapi import APIRouter, Response, status

from app.schemas.health import HealthResponse, ReadinessResponse, RootResponse
from app.services.health_service import (
    get_health_status,
    get_readiness_status,
    get_root_info,
)

router = APIRouter(tags=["System"])


@router.get("/", response_model=RootResponse, summary="API Root")
def read_root() -> RootResponse:
    """Return basic SunTrack API metadata."""
    return get_root_info()


@router.get("/api/health", response_model=HealthResponse, summary="Health Check")
def health_check() -> HealthResponse:
    """Return service liveness, database status, and upload readiness."""
    return get_health_status()


@router.get(
    "/api/ready",
    response_model=ReadinessResponse,
    summary="Readiness Check",
    responses={
        503: {
            "model": ReadinessResponse,
            "description": "Database is not configured or unreachable",
        }
    },
)
def readiness_check(response: Response) -> ReadinessResponse:
    """Check whether the backend is ready to serve database-backed requests."""
    readiness = get_readiness_status()
    if not readiness.ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return readiness
