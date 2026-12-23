from functools import lru_cache
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_ROOT / ".env"

if ENV_FILE.exists():
    load_dotenv(dotenv_path=ENV_FILE)


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = Field(default="SunTrack API")
    app_version: str = Field(default="0.1.0")
    environment: str = Field(default="development")
    debug: bool = Field(default=False)

    # Database (configured via .env; empty/unset disables live DB connection until provided)
    database_url: str = Field(default="")
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=10, ge=0, le=100)
    db_pool_timeout: int = Field(default=10, ge=1, le=120)
    db_pool_recycle: int = Field(default=1800, ge=60)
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
    def is_database_configured(self) -> bool:
        url = self.database_url.strip()
        return (
            bool(url)
            and "CHANGE_ME" not in url
            and "placeholder" not in url.lower()
        )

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
