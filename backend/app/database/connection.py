from typing import Any, Dict, Generator, Optional

from fastapi import HTTPException, status
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings, normalize_database_url
from app.core.logging_config import get_logger

logger = get_logger("database")

_engine: Optional[Engine] = None
_SessionLocal: Optional[sessionmaker[Session]] = None


def _build_connect_args(database_url: str, connect_timeout: int) -> Dict[str, Any]:
    """Return driver-appropriate connection timeout arguments."""
    normalized = normalize_database_url(database_url)
    if normalized.startswith("postgresql"):
        return {"connect_timeout": connect_timeout}
    return {}


def get_engine() -> Optional[Engine]:
    """Lazily build and cache the SQLAlchemy PostgreSQL engine when configured."""
    global _engine, _SessionLocal
    settings = get_settings()

    if not settings.is_database_configured:
        return None

    if _engine is None:
        normalized_url = settings.normalized_database_url
        _engine = create_engine(
            normalized_url,
            pool_pre_ping=True,
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            pool_timeout=settings.db_pool_timeout,
            pool_recycle=settings.db_pool_recycle,
            connect_args=_build_connect_args(
                normalized_url, settings.db_connect_timeout
            ),
        )
        _SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=_engine,
        )
    return _engine


def dispose_engine() -> None:
    """Dispose pooled connections cleanly on application shutdown."""
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
        _engine = None
        _SessionLocal = None
        logger.info("database_engine_disposed")


def get_db() -> Generator[Session, None, None]:
    """Reusable FastAPI dependency providing a scoped SQLAlchemy session."""
    engine = get_engine()
    if engine is None or _SessionLocal is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="PostgreSQL database is not configured. Set DATABASE_URL in .env.",
        )

    db = _SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_health() -> str:
    """Check PostgreSQL connectivity without exposing connection credentials."""
    try:
        engine = get_engine()
    except Exception as exc:
        logger.error("database_engine_init_failed error_type=%s", type(exc).__name__)
        return "unreachable"

    if engine is None:
        return "not_configured"

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return "connected"
    except SQLAlchemyError as exc:
        logger.warning("database_connectivity_check_failed error_type=%s", type(exc).__name__)
        return "unreachable"
