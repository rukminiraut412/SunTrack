"""Pytest environment & database isolation so tests never touch Neon, production, or local dev data."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional
from urllib.parse import urlsplit

import pytest
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from sqlalchemy import inspect

import app.database.connection as db_connection
from app.core.config import BACKEND_ROOT, get_settings, normalize_database_url
from app.core.rate_limit import rate_limiter

_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
_FORBIDDEN_CLOUD_HOST_MARKERS = (
    "neon.tech",
    "render.com",
    "rds.amazonaws.com",
    "supabase.co",
    "elephantsql.com",
    "railway.app",
    "fly.dev",
    "aivencloud.com",
    "azure.com",
)
_PROTECTED_DEV_DATABASES = {"suntrack_db", "postgres", "template0", "template1", "neondb"}

_ORIGINAL_GET_ENGINE = db_connection.get_engine
_SAFE_TEST_DB_URL: Optional[str] = None
_TEST_SCHEMA_INITIALIZED: bool = False


def validate_safe_test_database_url(
    raw_url: str,
    *,
    environment: Optional[str] = None,
) -> str:
    """Strictly validate that automated tests target ONLY a dedicated local test database.

    Refuses Neon, remote/cloud hosts, production mode, placeholders, or the local
    development database (`suntrack_db`). Never includes credentials in error messages.
    """
    env_name = (environment if environment is not None else os.environ.get("ENVIRONMENT", "development")).strip().lower()
    if env_name == "production":
        raise RuntimeError(
            "Refusing to run database tests while ENVIRONMENT=production."
        )

    cleaned = (raw_url or "").strip()
    if not cleaned or "CHANGE_ME" in cleaned or "placeholder" in cleaned.lower():
        raise RuntimeError(
            "TEST_DATABASE_URL is not configured with a valid local test database URL."
        )

    normalized = normalize_database_url(cleaned)
    if not normalized.startswith("postgresql+psycopg://"):
        raise RuntimeError(
            "TEST_DATABASE_URL must be a PostgreSQL connection URL (postgresql+psycopg://...)."
        )

    parsed = urlsplit(normalized)
    host = (parsed.hostname or "").strip().lower()
    db_name = parsed.path.lstrip("/").strip().lower()

    if any(marker in host for marker in _FORBIDDEN_CLOUD_HOST_MARKERS):
        raise RuntimeError(
            f"Refusing to run tests against cloud/production database host '{host}'."
        )

    if host not in _LOCAL_HOSTS:
        raise RuntimeError(
            f"Refusing to run tests against non-local database host '{host or 'unknown'}'. "
            "Only localhost / 127.0.0.1 is permitted for automated tests."
        )

    if not db_name or db_name in _PROTECTED_DEV_DATABASES:
        raise RuntimeError(
            f"Refusing to run tests against protected database '{db_name or 'empty'}'. "
            "Use a dedicated test database such as 'suntrack_test_db'."
        )

    if "test" not in db_name:
        raise RuntimeError(
            f"Refusing to run tests against database '{db_name}': test database name must contain 'test' (e.g. 'suntrack_test_db')."
        )

    return normalized


def resolve_configured_test_database_url() -> str:
    """Resolve TEST_DATABASE_URL from process env, backend/.env.test, or backend/.env.

    Never falls back to a Neon, remote, or production DATABASE_URL.
    """
    env_val = (os.environ.get("TEST_DATABASE_URL") or "").strip()
    if env_val:
        return env_val

    env_test_file = BACKEND_ROOT / ".env.test"
    if env_test_file.exists():
        val = (dotenv_values(env_test_file).get("TEST_DATABASE_URL") or "").strip()
        if val:
            return val

    env_file = BACKEND_ROOT / ".env"
    if env_file.exists():
        val = (dotenv_values(env_file).get("TEST_DATABASE_URL") or "").strip()
        if val:
            return val

    return ""


def _ensure_safe_test_schema(validated_url: str) -> None:
    """Ensure the dedicated local test database is migrated cleanly up to Alembic head."""
    global _TEST_SCHEMA_INITIALIZED
    if _TEST_SCHEMA_INITIALIZED:
        return

    validate_safe_test_database_url(validated_url, environment="development")
    os.environ["DATABASE_URL"] = validated_url
    os.environ["MIGRATION_DATABASE_URL"] = ""
    get_settings.cache_clear()
    db_connection.dispose_engine()

    engine = _ORIGINAL_GET_ENGINE()
    if engine is None:
        raise RuntimeError("Failed to initialize local test database engine.")

    existing_tables = set(inspect(engine).get_table_names())
    if "companies" not in existing_tables or "alembic_version" not in existing_tables:
        alembic_cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
        alembic_cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
        command.upgrade(alembic_cfg, "head")

    _TEST_SCHEMA_INITIALIZED = True


def _guarded_get_engine():
    """Block any test DB connection unless a verified local test database is active."""
    settings = get_settings()
    active_url = settings.normalized_database_url
    validate_safe_test_database_url(active_url, environment=settings.environment)
    return _ORIGINAL_GET_ENGINE()


@pytest.fixture(autouse=True)
def _isolate_live_external_services(monkeypatch):
    """Isolate Cloudinary, rate limits, and database target cleanly for every test."""
    global _SAFE_TEST_DB_URL

    configured_test_url = resolve_configured_test_database_url()
    if configured_test_url:
        validated_url = validate_safe_test_database_url(configured_test_url)
        if _SAFE_TEST_DB_URL != validated_url:
            _SAFE_TEST_DB_URL = validated_url
            _ensure_safe_test_schema(validated_url)
        monkeypatch.setenv("DATABASE_URL", validated_url)
        monkeypatch.setenv("MIGRATION_DATABASE_URL", "")
        monkeypatch.setenv("ENVIRONMENT", "development")

    monkeypatch.setattr(db_connection, "get_engine", _guarded_get_engine)

    monkeypatch.setenv("CLOUDINARY_CLOUD_NAME", "")
    monkeypatch.setenv("CLOUDINARY_API_KEY", "")
    monkeypatch.setenv("CLOUDINARY_API_SECRET", "")
    get_settings.cache_clear()
    rate_limiter.reset()
    yield
    rate_limiter.reset()
    db_connection.dispose_engine()
    get_settings.cache_clear()
