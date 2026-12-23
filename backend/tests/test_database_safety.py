"""Tests ensuring automated pytest runs refuse Neon, production, and local dev (suntrack_db) databases."""

from __future__ import annotations

import pytest

import app.database.connection as db_connection
from app.core.config import get_settings
from tests.conftest import (
    _guarded_get_engine,
    resolve_configured_test_database_url,
    validate_safe_test_database_url,
)


@pytest.mark.parametrize(
    ("raw_url", "expected"),
    [
        (
            "postgresql+psycopg://postgres:dummy_local_pw@localhost:5432/suntrack_test_db",
            "postgresql+psycopg://postgres:dummy_local_pw@localhost:5432/suntrack_test_db",
        ),
        (
            "postgres://postgres:p%40ss@127.0.0.1:5432/test_suntrack",
            "postgresql+psycopg://postgres:p%40ss@127.0.0.1:5432/test_suntrack",
        ),
    ],
)
def test_validate_safe_test_database_url_accepts_local_test_dbs(raw_url, expected):
    assert validate_safe_test_database_url(raw_url, environment="development") == expected


@pytest.mark.parametrize(
    "unsafe_url",
    [
        "",
        "   ",
        "postgresql+psycopg://postgres:CHANGE_ME@localhost:5432/suntrack_test_db",
        "postgresql+psycopg://testuser:dummy_pw_123@ep-example-db.us-east-2.aws.neon.tech/neondb?sslmode=require",
        "postgres://testuser:dummy_pw_123@ep-example-pooler.us-east-2.aws.neon.tech/suntrack_test_db?sslmode=require",
        "postgresql://testuser:dummy_pw_123@dpg-example.oregon-postgres.render.com/suntrack_test_db",
        "postgresql://testuser:dummy_pw_123@10.0.1.25:5432/suntrack_test_db",
        "postgresql+psycopg://postgres:dummy_local_pw@localhost:5432/suntrack_db",
        "postgresql+psycopg://postgres:dummy_local_pw@127.0.0.1:5432/postgres",
        "postgresql+psycopg://postgres:dummy_local_pw@localhost:5432/local_dev_db",
    ],
)
def test_validate_safe_test_database_url_refuses_neon_remote_and_dev_dbs(unsafe_url):
    with pytest.raises(RuntimeError) as exc_info:
        validate_safe_test_database_url(unsafe_url, environment="development")
    msg = str(exc_info.value)
    assert "dummy_pw_123" not in msg
    assert "dummy_local_pw" not in msg


def test_validate_safe_test_database_url_refuses_production_environment():
    with pytest.raises(RuntimeError, match="ENVIRONMENT=production"):
        validate_safe_test_database_url(
            "postgresql+psycopg://postgres:pw@localhost:5432/suntrack_test_db",
            environment="production",
        )


def test_guarded_get_engine_refuses_neon_and_suntrack_db(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://testuser:dummy_pw_123@ep-example-guard.us-east-2.aws.neon.tech/neondb?sslmode=require",
    )
    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="cloud/production database host"):
        _guarded_get_engine()

    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://postgres:dummy_local_pw@localhost:5432/suntrack_db",
    )
    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="protected database 'suntrack_db'"):
        _guarded_get_engine()

    # Even via connection module get_engine when TEST_DATABASE_URL is not configured
    with pytest.raises(RuntimeError, match="protected database 'suntrack_db'"):
        db_connection.get_engine()


def test_test_database_url_setting_prefers_env_and_keeps_production_vars_untouched(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgres://prodapp:pw@ep-cool-pooler.neon.tech/neondb?sslmode=require",
    )
    monkeypatch.setenv(
        "MIGRATION_DATABASE_URL",
        "postgresql://prodmig:pw@ep-cool.neon.tech/neondb?sslmode=require",
    )
    monkeypatch.setenv(
        "TEST_DATABASE_URL",
        "postgresql+psycopg://postgres:pw@localhost:5432/suntrack_test_db",
    )
    get_settings.cache_clear()

    cfg = get_settings()
    assert cfg.normalized_test_database_url == "postgresql+psycopg://postgres:pw@localhost:5432/suntrack_test_db"
    assert cfg.normalized_database_url.startswith("postgresql+psycopg://prodapp:")
    assert cfg.resolve_migration_database_url().startswith("postgresql+psycopg://prodmig:")
    assert (
        resolve_configured_test_database_url()
        == "postgresql+psycopg://postgres:pw@localhost:5432/suntrack_test_db"
    )
