import base64
from functools import lru_cache
from pathlib import Path
from typing import List
from urllib.parse import urlsplit, urlunsplit

from cryptography.fernet import Fernet
from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_ROOT / ".env"

if ENV_FILE.exists():
    load_dotenv(dotenv_path=ENV_FILE)

_INSECURE_SECRET_PLACEHOLDERS = {
    "",
    "replace_with_secure_random_secret_key",
    "replace_with_secure_key",
    "change_me",
    "secret",
    "jwt-secret",
    "dev-secret",
    "test-secret",
}


def normalize_database_url(raw_url: str) -> str:
    """Normalize PostgreSQL URLs (including Neon postgres:// / postgresql://) to psycopg3.

    Preserves URL-encoded credentials and query parameters (e.g., sslmode=require)
    without decoding/re-encoding password characters or logging sensitive strings.
    """
    cleaned = (raw_url or "").strip()
    if not cleaned:
        return ""

    parts = urlsplit(cleaned)
    scheme = (parts.scheme or "").lower()
    if scheme in {"postgres", "postgresql", "postgresql+psycopg2"}:
        return urlunsplit(("postgresql+psycopg", parts.netloc, parts.path, parts.query, parts.fragment))
    return cleaned


def _is_usable_database_url(normalized_url: str) -> bool:
    return (
        bool(normalized_url)
        and "CHANGE_ME" not in normalized_url
        and "placeholder" not in normalized_url.lower()
    )


def is_valid_encryption_key(raw_key: str) -> bool:
    """Validate RAZORPAY_ENCRYPTION_KEY against actual Fernet key requirements."""
    cleaned = (raw_key or "").strip()
    if not cleaned or cleaned.lower() in _INSECURE_SECRET_PLACEHOLDERS:
        return False
    if any(ch.isspace() for ch in cleaned):
        return False
    if "+" in cleaned or "/" in cleaned:
        return False
    try:
        key_bytes = cleaned.encode("ascii")
        decoded = base64.urlsafe_b64decode(key_bytes)
        if len(decoded) != 32:
            return False
        Fernet(key_bytes)
        return True
    except Exception:
        return False


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = Field(default="SunTrack API")
    app_version: str = Field(default="0.1.0")
    environment: str = Field(default="development")
    debug: bool = Field(default=False)

    # Database (configured via .env; empty/unset disables live DB connection until provided)
    database_url: str = Field(default="")
    migration_database_url: str = Field(default="")
    test_database_url: str = Field(default="")
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=10, ge=0, le=100)
    db_pool_timeout: int = Field(default=10, ge=1, le=120)
    db_pool_recycle: int = Field(default=300, ge=60)
    db_connect_timeout: int = Field(default=5, ge=1, le=60)

    # JWT Security
    jwt_secret_key: str = Field(default="")
    jwt_algorithm: str = Field(default="HS256")
    jwt_access_token_expire_minutes: int = Field(default=60)

    # CORS
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173"
    )
    cors_allow_methods: str = Field(
        default="GET,POST,PUT,PATCH,DELETE,OPTIONS"
    )
    cors_allow_headers: str = Field(
        default="Authorization,Content-Type,Accept,Origin,X-Requested-With"
    )

    # Rate Limiting (sliding window per client IP; single-instance in-memory store)
    rate_limit_enabled: bool = Field(default=True)
    rate_limit_window_seconds: int = Field(default=60, ge=1, le=3600)
    rate_limit_company_login_max: int = Field(default=10, ge=1, le=1000)
    rate_limit_customer_login_max: int = Field(default=10, ge=1, le=1000)
    rate_limit_customer_access_max: int = Field(default=15, ge=1, le=1000)
    rate_limit_public_enquiry_max: int = Field(default=10, ge=1, le=1000)
    trust_proxy_headers: bool = Field(default=False)

    # Uploads & Cloudinary Storage
    upload_dir: str = Field(default="uploads")
    max_upload_size_mb: int = Field(default=10)
    cloudinary_cloud_name: str = Field(default="")
    cloudinary_api_key: str = Field(default="")
    cloudinary_api_secret: str = Field(default="")
    cloudinary_api_base_url: str = Field(default="https://api.cloudinary.com/v1_1")
    cloudinary_upload_timeout_seconds: int = Field(default=20, ge=1, le=120)
    cloudinary_signed_url_ttl_seconds: int = Field(default=300, ge=30, le=3600)

    # Company-Specific Razorpay Secret Encryption & API Settings
    razorpay_encryption_key: str = Field(default="")
    razorpay_api_base_url: str = Field(default="https://api.razorpay.com/v1")
    razorpay_timeout_seconds: int = Field(default=15, ge=1, le=60)

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]

    @property
    def cors_allow_methods_list(self) -> List[str]:
        methods = [
            m.strip().upper()
            for m in self.cors_allow_methods.split(",")
            if m.strip() and m.strip() != "*"
        ]
        return methods or ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]

    @property
    def cors_allow_headers_list(self) -> List[str]:
        headers = [
            h.strip()
            for h in self.cors_allow_headers.split(",")
            if h.strip() and h.strip() != "*"
        ]
        return headers or ["Authorization", "Content-Type", "Accept", "Origin"]

    @property
    def normalized_database_url(self) -> str:
        return normalize_database_url(self.database_url)

    @property
    def normalized_migration_database_url(self) -> str:
        """Prefer MIGRATION_DATABASE_URL for Alembic; fall back to DATABASE_URL when unset/placeholder."""
        migration_url = normalize_database_url(self.migration_database_url)
        if _is_usable_database_url(migration_url):
            return migration_url
        runtime_url = self.normalized_database_url
        if _is_usable_database_url(runtime_url):
            return runtime_url
        return ""

    @property
    def is_database_configured(self) -> bool:
        return _is_usable_database_url(self.normalized_database_url)

    @property
    def is_migration_database_configured(self) -> bool:
        return bool(self.normalized_migration_database_url)

    @property
    def normalized_test_database_url(self) -> str:
        cleaned = normalize_database_url(self.test_database_url)
        return cleaned if _is_usable_database_url(cleaned) else ""

    def resolve_migration_database_url(self, *, offline: bool = False) -> str:
        """Resolve the database URL used by Alembic migrations without exposing credentials."""
        target = self.normalized_migration_database_url
        if target:
            return target
        if offline:
            return "postgresql+psycopg://"
        raise RuntimeError(
            "Neither MIGRATION_DATABASE_URL nor DATABASE_URL is configured. "
            "Set MIGRATION_DATABASE_URL (optional) or DATABASE_URL in backend/.env before running online migrations."
        )

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"

    def validate_production_config(self) -> List[str]:
        """Validate required secrets/services when ENVIRONMENT=production without exposing values.

        Returns non-fatal deployment warning codes (e.g. localhost CORS origins).
        Raises RuntimeError with safe variable names if critical settings are missing/insecure.
        """
        if not self.is_production:
            return []

        errors: List[str] = []
        warnings: List[str] = []

        if not self.is_database_configured:
            errors.append("DATABASE_URL is missing or contains placeholder text.")
        elif not self.normalized_database_url.startswith("postgresql+psycopg://"):
            errors.append("DATABASE_URL must be a valid PostgreSQL connection string.")

        jwt_secret = self.jwt_secret_key.strip()
        if jwt_secret.lower() in _INSECURE_SECRET_PLACEHOLDERS or len(jwt_secret) < 32:
            errors.append(
                "JWT_SECRET_KEY must be set to a strong random secret (at least 32 characters)."
            )

        if not is_valid_encryption_key(self.razorpay_encryption_key):
            errors.append(
                "RAZORPAY_ENCRYPTION_KEY must be a valid Fernet key (32 url-safe base64-encoded bytes)."
            )

        if not self.is_cloudinary_configured:
            errors.append(
                "CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET are required in production."
            )

        if any(
            origin.startswith(("http://localhost", "http://127.0.0.1"))
            for origin in self.cors_origin_list
        ):
            warnings.append("CORS_ORIGINS still includes localhost/127.0.0.1 in production.")

        if not self.trust_proxy_headers:
            warnings.append(
                "TRUST_PROXY_HEADERS is false; enable it behind Render/reverse proxies for per-client rate limiting."
            )

        if errors:
            raise RuntimeError(
                "Invalid SunTrack production configuration: " + " ".join(errors)
            )

        return warnings

    @property
    def is_cloudinary_configured(self) -> bool:
        return bool(
            self.cloudinary_cloud_name.strip()
            and self.cloudinary_api_key.strip()
            and self.cloudinary_api_secret.strip()
        )

    @property
    def upload_path(self) -> Path:
        path = Path(self.upload_dir)
        if not path.is_absolute():
            return BACKEND_ROOT / path
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()
