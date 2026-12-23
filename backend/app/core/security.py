from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Optional

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.core.config import get_settings


class UserRole(str, Enum):
    COMPANY_ADMIN = "company_admin"
    CUSTOMER = "customer"


class AuthPrincipal(BaseModel):
    """Authenticated caller identity extracted from JWT."""

    subject: str
    role: UserRole
    company_id: str
    customer_id: Optional[str] = None
    email: Optional[str] = None


bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt (rejecting empty or >72-byte inputs cleanly)."""
    if not plain_password:
        raise ValueError("Password cannot be empty.")
    password_bytes = plain_password.encode("utf-8")
    if len(password_bytes) > 72:
        raise ValueError("Password cannot exceed 72 UTF-8 bytes for bcrypt.")
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    if not plain_password or not password_hash:
        return False
    password_bytes = plain_password.encode("utf-8")
    if len(password_bytes) > 72:
        return False
    try:
        return bcrypt.checkpw(
            password_bytes,
            password_hash.encode("utf-8"),
        )
    except ValueError:
        return False


def _require_jwt_secret() -> str:
    settings = get_settings()
    secret = settings.jwt_secret_key.strip()
    if not secret or secret == "REPLACE_WITH_SECURE_RANDOM_SECRET_KEY":
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="JWT_SECRET_KEY is not configured in the server environment.",
        )
    return secret


def create_access_token(
    *,
    subject: str,
    role: UserRole,
    company_id: str,
    customer_id: Optional[str] = None,
    email: Optional[str] = None,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create a signed JWT token containing role and tenant ownership claims."""
    settings = get_settings()
    secret = _require_jwt_secret()

    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.jwt_access_token_expire_minutes)
    )

    payload = {
        "sub": subject,
        "role": role.value,
        "company_id": company_id,
        "iat": now,
        "exp": expire,
    }
    if customer_id:
        payload["customer_id"] = customer_id
    if email:
        payload["email"] = email

    return jwt.encode(payload, secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> AuthPrincipal:
    """Decode and validate a JWT access token into an AuthPrincipal."""
    settings = get_settings()
    secret = _require_jwt_secret()

    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[settings.jwt_algorithm],
        )
        return AuthPrincipal(
            subject=str(payload["sub"]),
            role=UserRole(payload["role"]),
            company_id=str(payload["company_id"]),
            customer_id=payload.get("customer_id"),
            email=payload.get("email"),
        )
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def get_current_principal(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> AuthPrincipal:
    """FastAPI dependency returning the authenticated caller."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return decode_access_token(credentials.credentials)


def require_company_admin(
    principal: AuthPrincipal = Depends(get_current_principal),
) -> AuthPrincipal:
    """Restrict route access to authenticated Company Admin users."""
    if principal.role != UserRole.COMPANY_ADMIN or not principal.company_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Company Admin privileges are required.",
        )
    return principal


def require_customer(
    principal: AuthPrincipal = Depends(get_current_principal),
) -> AuthPrincipal:
    """Restrict route access to authenticated Customer portal sessions."""
    if (
        principal.role != UserRole.CUSTOMER
        or not principal.company_id
        or not principal.customer_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Customer portal privileges are required.",
        )
    return principal


def assert_company_ownership(
    principal: AuthPrincipal,
    target_company_id: str,
) -> None:
    """Enforce strict multi-company tenant isolation."""
    if principal.company_id != target_company_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: resource belongs to another solar company.",
        )


def assert_customer_ownership(
    principal: AuthPrincipal,
    target_company_id: str,
    target_customer_id: str,
) -> None:
    """Enforce strict company-wise and customer-wise ownership."""
    assert_company_ownership(principal, target_company_id)
    if principal.role == UserRole.CUSTOMER and (
        not principal.customer_id or principal.customer_id != target_customer_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: resource belongs to another customer.",
        )
