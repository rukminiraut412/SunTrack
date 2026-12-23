"""Regression tests for Neon URL normalization, production startup validation, proxy rate limits, and safe logging."""

from __future__ import annotations

import logging

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.core.config import get_settings, is_valid_encryption_key, normalize_database_url
from app.core.crypto import decrypt_secret, encrypt_secret
from app.core.logging_config import SafeKeyValueFormatter
from app.database.connection import _build_connect_args
from app.main import app


def test_normalize_database_url_neon_and_encoded_credentials():
    # Neon postgres:// URL with URL-encoded password characters (@, #, %) and SSL params
    raw_postgres = "postgres://neon_user:p%40ss%23word%25@ep-cool-rain-12345.us-east-2.aws.neon.tech:5432/neondb?sslmode=require&channel_binding=require"
    assert (
        normalize_database_url(raw_postgres)
        == "postgresql+psycopg://neon_user:p%40ss%23word%25@ep-cool-rain-12345.us-east-2.aws.neon.tech:5432/neondb?sslmode=require&channel_binding=require"
    )

    # Standard postgresql:// URL -> postgresql+psycopg://
    raw_postgresql = "postgresql://user:secret@ep-pooler.ap-south-1.aws.neon.tech/suntrack_db?sslmode=require"
    assert (
        normalize_database_url(raw_postgresql)
        == "postgresql+psycopg://user:secret@ep-pooler.ap-south-1.aws.neon.tech/suntrack_db?sslmode=require"
    )

    # Legacy psycopg2 scheme normalized to psycopg3
    raw_psycopg2 = "postgresql+psycopg2://user:secret@localhost:5432/suntrack_db"
    assert (
        normalize_database_url(raw_psycopg2)
        == "postgresql+psycopg://user:secret@localhost:5432/suntrack_db"
    )

    # Already psycopg3 preserved intact
    raw_psycopg3 = "postgresql+psycopg://user:secret@localhost:5432/suntrack_db?sslmode=require"
    assert normalize_database_url(raw_psycopg3) == raw_psycopg3

    # Empty string stays empty
    assert normalize_database_url("   ") == ""

    # Connect args apply connect_timeout for both postgres:// and postgresql://
    assert _build_connect_args(raw_postgres, 5) == {"connect_timeout": 5}
    assert _build_connect_args(raw_psycopg3, 7) == {"connect_timeout": 7}


def test_production_startup_validation_blocks_missing_or_insecure_settings(monkeypatch):
    def _set_valid_prod():
        monkeypatch.setenv("ENVIRONMENT", "production")
        monkeypatch.setenv(
            "DATABASE_URL",
            "postgresql://user:pass@ep-cool.neon.tech/suntrack?sslmode=require",
        )
        monkeypatch.setenv("JWT_SECRET_KEY", "S" * 48)
        monkeypatch.setenv("RAZORPAY_ENCRYPTION_KEY", Fernet.generate_key().decode("utf-8"))
        monkeypatch.setenv("CLOUDINARY_CLOUD_NAME", "demo-cloud")
        monkeypatch.setenv("CLOUDINARY_API_KEY", "123456789")
        monkeypatch.setenv("CLOUDINARY_API_SECRET", "supersecretcloudinarykey")
        monkeypatch.setenv("CORS_ORIGINS", "https://suntrack.vercel.app")
        monkeypatch.setenv("TRUST_PROXY_HEADERS", "true")
        get_settings.cache_clear()

    # 1. Valid production configuration succeeds cleanly with zero warnings
    _set_valid_prod()
    warnings = get_settings().validate_production_config()
    assert warnings == []
    assert (
        get_settings().normalized_database_url
        == "postgresql+psycopg://user:pass@ep-cool.neon.tech/suntrack?sslmode=require"
    )

    # 2. Missing/placeholder JWT secret rejected without leaking secret value
    monkeypatch.setenv("JWT_SECRET_KEY", "short-insecure-secret")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError) as exc_info:
        get_settings().validate_production_config()
    assert "JWT_SECRET_KEY" in str(exc_info.value)
    assert "short-insecure-secret" not in str(exc_info.value)

    # 3. Missing encryption key rejected
    _set_valid_prod()
    monkeypatch.setenv("RAZORPAY_ENCRYPTION_KEY", "")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError) as exc_enc:
        get_settings().validate_production_config()
    assert "RAZORPAY_ENCRYPTION_KEY" in str(exc_enc.value)

    # 4. Missing Cloudinary rejected in production
    _set_valid_prod()
    monkeypatch.setenv("CLOUDINARY_API_SECRET", "")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError) as exc_cld:
        get_settings().validate_production_config()
    assert "CLOUDINARY_" in str(exc_cld.value)

    # 5. Placeholder DATABASE_URL rejected in production
    _set_valid_prod()
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://postgres:CHANGE_ME@localhost:5432/suntrack_db",
    )
    get_settings.cache_clear()
    with pytest.raises(RuntimeError) as exc_db:
        get_settings().validate_production_config()
    assert "DATABASE_URL" in str(exc_db.value)

    # 6. App lifespan blocks startup in production when config invalid
    with pytest.raises(RuntimeError):
        with TestClient(app):
            pass


@pytest.mark.parametrize(
    "bad_key",
    [
        "",
        "   ",
        "CHANGE_ME",
        "REPLACE_WITH_SECURE_KEY",
        "arbitrary16chars",
        "not-a-valid-fernet-passphrase-at-all",
        "0123456789abcdef0123456789abcdef",  # 32-char hex string, not Fernet
        "A" * 43,  # missing base64 padding
        "A" * 44,  # 33 bytes decoded, invalid Fernet length
        "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA+=",  # non-url-safe '+'
        "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA/=",  # non-url-safe '/'
        "not!valid@fernet#key$%^&*()_+1234567890abcd=",  # invalid base64 symbols
        f"{Fernet.generate_key().decode('utf-8')[:20]} {Fernet.generate_key().decode('utf-8')[21:]}",
    ],
)
def test_production_rejects_missing_placeholder_and_malformed_fernet_keys(monkeypatch, bad_key):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://user:pass@ep-cool.neon.tech/suntrack?sslmode=require",
    )
    monkeypatch.setenv("JWT_SECRET_KEY", "S" * 48)
    monkeypatch.setenv("RAZORPAY_ENCRYPTION_KEY", bad_key)
    monkeypatch.setenv("CLOUDINARY_CLOUD_NAME", "demo-cloud")
    monkeypatch.setenv("CLOUDINARY_API_KEY", "123456789")
    monkeypatch.setenv("CLOUDINARY_API_SECRET", "supersecretcloudinarykey")
    monkeypatch.setenv("CORS_ORIGINS", "https://suntrack.vercel.app")
    monkeypatch.setenv("TRUST_PROXY_HEADERS", "true")
    get_settings.cache_clear()

    assert is_valid_encryption_key(bad_key) is False
    with pytest.raises(RuntimeError) as exc_info:
        get_settings().validate_production_config()
    msg = str(exc_info.value)
    assert "RAZORPAY_ENCRYPTION_KEY" in msg
    if bad_key.strip():
        assert bad_key.strip() not in msg


def test_production_accepts_valid_fernet_key_and_preserves_local_dev(monkeypatch):
    valid_fernet_key = Fernet.generate_key().decode("utf-8")
    assert is_valid_encryption_key(valid_fernet_key) is True

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://user:pass@ep-cool.neon.tech/suntrack?sslmode=require",
    )
    monkeypatch.setenv("JWT_SECRET_KEY", "S" * 48)
    monkeypatch.setenv("RAZORPAY_ENCRYPTION_KEY", valid_fernet_key)
    monkeypatch.setenv("CLOUDINARY_CLOUD_NAME", "demo-cloud")
    monkeypatch.setenv("CLOUDINARY_API_KEY", "123456789")
    monkeypatch.setenv("CLOUDINARY_API_SECRET", "supersecretcloudinarykey")
    monkeypatch.setenv("CORS_ORIGINS", "https://suntrack.vercel.app")
    monkeypatch.setenv("TRUST_PROXY_HEADERS", "true")
    get_settings.cache_clear()

    assert get_settings().validate_production_config() == []
    encrypted = encrypt_secret("rzp_test_secret_value")
    assert decrypt_secret(encrypted) == "rzp_test_secret_value"

    # Local development behavior remains preserved (arbitrary >= 16-char dev passphrase still works in dev)
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("RAZORPAY_ENCRYPTION_KEY", "local-dev-passphrase-16")
    get_settings.cache_clear()
    assert get_settings().validate_production_config() == []
    dev_encrypted = encrypt_secret("local_secret")
    assert decrypt_secret(dev_encrypted) == "local_secret"


def test_migration_database_url_preference_normalization_and_fallback(monkeypatch):
    pooled_runtime = "postgres://neon_app:p%40ss@ep-cool-pooler.us-east-2.aws.neon.tech:5432/neondb?sslmode=require"
    direct_migration = "postgresql://neon_mig:d%23rect@ep-cool.us-east-2.aws.neon.tech:5432/neondb?sslmode=require"

    # 1. MIGRATION_DATABASE_URL takes precedence for Alembic while FastAPI stays on DATABASE_URL
    monkeypatch.setenv("DATABASE_URL", pooled_runtime)
    monkeypatch.setenv("MIGRATION_DATABASE_URL", direct_migration)
    get_settings.cache_clear()
    cfg = get_settings()
    assert (
        cfg.normalized_database_url
        == "postgresql+psycopg://neon_app:p%40ss@ep-cool-pooler.us-east-2.aws.neon.tech:5432/neondb?sslmode=require"
    )
    assert (
        cfg.normalized_migration_database_url
        == "postgresql+psycopg://neon_mig:d%23rect@ep-cool.us-east-2.aws.neon.tech:5432/neondb?sslmode=require"
    )
    assert cfg.resolve_migration_database_url(offline=False) == cfg.normalized_migration_database_url

    # 2. Empty/placeholder MIGRATION_DATABASE_URL falls back cleanly to normalized DATABASE_URL
    for blank_or_placeholder in ("", "   ", "postgresql+psycopg://postgres:CHANGE_ME@localhost:5432/suntrack_db"):
        monkeypatch.setenv("MIGRATION_DATABASE_URL", blank_or_placeholder)
        get_settings.cache_clear()
        cfg = get_settings()
        assert cfg.resolve_migration_database_url(offline=False) == cfg.normalized_database_url

    # 3. Neither URL configured -> offline returns dialect placeholder, online raises RuntimeError
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("MIGRATION_DATABASE_URL", "")
    get_settings.cache_clear()
    cfg = get_settings()
    assert cfg.is_migration_database_configured is False
    assert cfg.resolve_migration_database_url(offline=True) == "postgresql+psycopg://"
    with pytest.raises(RuntimeError) as exc_info:
        cfg.resolve_migration_database_url(offline=False)
    assert "MIGRATION_DATABASE_URL" in str(exc_info.value)


def test_alembic_env_offline_mode_uses_migration_database_url(monkeypatch, capsys):
    from pathlib import Path
    from alembic import command
    from alembic.config import Config

    monkeypatch.setenv("DATABASE_URL", "postgres://app:pass@runtime-pooler.neon.tech/db?sslmode=require")
    monkeypatch.setenv("MIGRATION_DATABASE_URL", "postgresql://mig:pass@direct-host.neon.tech/db?sslmode=require")
    get_settings.cache_clear()

    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    # Running sql=True emits DDL in memory without opening any DB connection
    command.upgrade(alembic_cfg, "0001_initial_schema", sql=True)
    ddl_output = capsys.readouterr().out
    assert "CREATE TABLE companies" in ddl_output
    assert "runtime-pooler.neon.tech" not in ddl_output


def test_alembic_env_online_prefers_migration_database_url_and_falls_back(monkeypatch):
    from pathlib import Path
    import sqlalchemy as sa
    from alembic import command
    from alembic.config import Config

    captured_urls: list[str] = []

    class _DummyConn:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, *args, **kwargs):
            return None

        def run_callable(self, *args, **kwargs):
            return None

    class _DummyEngine:
        dialect = sa.dialects.postgresql.dialect()

        def connect(self):
            return _DummyConn()

    def _fake_engine_from_config(section, prefix="sqlalchemy.", poolclass=None):
        captured_urls.append(section[f"{prefix}url"])
        raise RuntimeError("stop-before-running-migrations")

    monkeypatch.setattr(sa, "engine_from_config", _fake_engine_from_config)

    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    # 1. With MIGRATION_DATABASE_URL set -> Alembic receives normalized MIGRATION_DATABASE_URL
    monkeypatch.setenv("DATABASE_URL", "postgres://app:pass@runtime-pooler.neon.tech/db?sslmode=require")
    monkeypatch.setenv("MIGRATION_DATABASE_URL", "postgresql://mig:p%40ss@direct-host.neon.tech/db?sslmode=require")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="stop-before-running-migrations"):
        command.current(alembic_cfg)
    assert captured_urls[-1] == "postgresql+psycopg://mig:p%40ss@direct-host.neon.tech/db?sslmode=require"

    # 2. Without MIGRATION_DATABASE_URL -> Alembic falls back to normalized DATABASE_URL
    monkeypatch.setenv("MIGRATION_DATABASE_URL", "")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="stop-before-running-migrations"):
        command.current(alembic_cfg)
    assert captured_urls[-1] == "postgresql+psycopg://app:pass@runtime-pooler.neon.tech/db?sslmode=require"


def test_production_startup_succeeds_with_valid_config_and_warns_localhost_cors(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgres://user:pass@localhost:5432/suntrack_db",
    )
    monkeypatch.setenv("JWT_SECRET_KEY", "V" * 48)
    monkeypatch.setenv("RAZORPAY_ENCRYPTION_KEY", Fernet.generate_key().decode("utf-8"))
    monkeypatch.setenv("CLOUDINARY_CLOUD_NAME", "demo-cloud")
    monkeypatch.setenv("CLOUDINARY_API_KEY", "123456789")
    monkeypatch.setenv("CLOUDINARY_API_SECRET", "supersecretcloudinarykey")
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173")
    monkeypatch.setenv("TRUST_PROXY_HEADERS", "false")
    get_settings.cache_clear()

    warnings = get_settings().validate_production_config()
    assert any("CORS_ORIGINS" in w for w in warnings)
    assert any("TRUST_PROXY_HEADERS" in w for w in warnings)


def test_trust_proxy_headers_rate_limiting_behavior(monkeypatch):
    from fastapi import HTTPException
    from app.database.connection import get_db
    import app.routes.auth as auth_routes

    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_COMPANY_LOGIN_MAX", "2")
    monkeypatch.setenv("RATE_LIMIT_WINDOW_SECONDS", "60")
    monkeypatch.setenv("TRUST_PROXY_HEADERS", "true")
    get_settings.cache_clear()

    def _fake_db():
        yield object()

    def _fake_login(_db, _payload):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    monkeypatch.setattr(auth_routes, "login_company_admin", _fake_login)
    app.dependency_overrides[get_db] = _fake_db

    try:
        with TestClient(app) as client:
            # Spoofed/different X-Forwarded-For IPs receive independent buckets when TRUST_PROXY_HEADERS=true
            for _ in range(2):
                r = client.post(
                    "/api/auth/company/login",
                    json={"email": "nobody1@suntrack-test.in", "password": "wrongpassword"},
                    headers={"X-Forwarded-For": "198.51.100.10, 10.0.0.1"},
                )
                assert r.status_code == 401

            r_limited = client.post(
                "/api/auth/company/login",
                json={"email": "nobody1@suntrack-test.in", "password": "wrongpassword"},
                headers={"X-Forwarded-For": "198.51.100.10, 10.0.0.1"},
            )
            assert r_limited.status_code == 429

            # Different client IP behind Render proxy is not blocked
            r_other = client.post(
                "/api/auth/company/login",
                json={"email": "nobody1@suntrack-test.in", "password": "wrongpassword"},
                headers={"X-Forwarded-For": "198.51.100.20, 10.0.0.1"},
            )
            assert r_other.status_code == 401

            # Disable TRUST_PROXY_HEADERS -> spoofed header cannot bypass shared client IP bucket
            monkeypatch.setenv("TRUST_PROXY_HEADERS", "false")
            get_settings.cache_clear()
            for ip in ("203.0.113.1", "203.0.113.2"):
                assert (
                    client.post(
                        "/api/auth/company/login",
                        json={"email": "nobody2@suntrack-test.in", "password": "wrongpassword"},
                        headers={"X-Forwarded-For": ip},
                    ).status_code
                    == 401
                )
            assert (
                client.post(
                    "/api/auth/company/login",
                    json={"email": "nobody2@suntrack-test.in", "password": "wrongpassword"},
                    headers={"X-Forwarded-For": "203.0.113.99"},
                ).status_code
                == 429
            )
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_structured_logger_formatter():
    formatter = SafeKeyValueFormatter()
    record = logging.LogRecord(
        name="suntrack.database",
        level=logging.WARNING,
        pathname=__file__,
        lineno=1,
        msg="database_connectivity_check_failed error_type=%s",
        args=("OperationalError",),
        exc_info=None,
    )
    formatted = formatter.format(record)
    assert "WARNING" in formatted
    assert "suntrack.database" in formatted
    assert "OperationalError" in formatted
