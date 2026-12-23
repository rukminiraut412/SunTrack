from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.logging_config import configure_logging
from app.database.connection import dispose_engine
from app.routes.auth import router as auth_router
from app.routes.customer_portal import router as customer_portal_router
from app.routes.customers import router as customers_router
from app.routes.employees import router as employees_router
from app.routes.enquiries import router as enquiries_router
from app.routes.health import router as health_router
from app.routes.notifications import router as notifications_router
from app.routes.payments import router as payments_router
from app.routes.projects import router as projects_router
from app.routes.public import router as public_router
from app.routes.quotations import router as quotations_router
from app.routes.settings import router as settings_router
from app.routes.site_visits import router as site_visits_router
from app.routes.uploads import router as uploads_router
from app.routes.webhooks import router as webhooks_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    logger = configure_logging(debug=settings.debug)

    try:
        warnings = settings.validate_production_config()
    except Exception as exc:
        logger.critical("startup_configuration_invalid reason=%s", str(exc))
        raise

    for warn in warnings:
        logger.warning("startup_configuration_warning detail=%s", warn)

    settings.upload_path.mkdir(parents=True, exist_ok=True)
    logger.info(
        "suntrack_startup_ready environment=%s db_configured=%s cloudinary_configured=%s cors_origins_count=%d",
        settings.environment,
        settings.is_database_configured,
        settings.is_cloudinary_configured,
        len(settings.cors_origin_list),
    )
    try:
        yield
    finally:
        dispose_engine()
        logger.info("suntrack_shutdown_complete")


def create_app() -> FastAPI:
    settings = get_settings()
    logger = configure_logging(debug=settings.debug)

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "SunTrack Multi-Company Solar Business Management SaaS Backend API"
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error(
            "unhandled_application_error method=%s path=%s error_type=%s",
            request.method,
            request.url.path,
            type(exc).__name__,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error."},
        )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=settings.cors_allow_methods_list,
        allow_headers=settings.cors_allow_headers_list,
    )

    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(public_router)
    application.include_router(customers_router)
    application.include_router(employees_router)
    application.include_router(enquiries_router)
    application.include_router(site_visits_router)
    application.include_router(quotations_router)
    application.include_router(projects_router)
    application.include_router(payments_router)
    application.include_router(notifications_router)
    application.include_router(settings_router)
    application.include_router(customer_portal_router)
    application.include_router(uploads_router)
    application.include_router(webhooks_router)
    return application


app = create_app()
