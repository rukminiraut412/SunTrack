from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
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
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    yield
    dispose_engine()


def create_app() -> FastAPI:
    settings = get_settings()

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "SunTrack Multi-Company Solar Business Management SaaS Backend API "
            "(Phase 1 Foundation)"
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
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
