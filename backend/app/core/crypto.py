"""Authenticated secret encryption at rest using Fernet (AES-128-CBC + HMAC-SHA256)."""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException, status

from app.core.config import get_settings

_PREFIX = "enc:v1:"


def _get_fernet() -> Fernet:
    raw_key = get_settings().razorpay_encryption_key.strip()
    if not raw_key or raw_key in {
        "REPLACE_WITH_SECURE_KEY",
        "CHANGE_ME",
    }:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="RAZORPAY_ENCRYPTION_KEY is not configured in the server environment.",
        )

    # Support either a standard 44-char Fernet key or derive a 32-byte key from a passphrase (>= 16 chars)
    try:
        decoded = base64.urlsafe_b64decode(raw_key.encode("utf-8"))
        if len(decoded) == 32:
            return Fernet(raw_key.encode("utf-8"))
    except Exception:
        pass

    if len(raw_key) < 16:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="RAZORPAY_ENCRYPTION_KEY must be at least 16 characters or a valid Fernet key.",
        )

    derived = base64.urlsafe_b64encode(hashlib.sha256(raw_key.encode("utf-8")).digest())
    return Fernet(derived)


def encrypt_secret(plaintext: str) -> str:
    """Encrypt a sensitive merchant secret before saving to PostgreSQL."""
    cleaned = (plaintext or "").strip()
    if not cleaned:
        return ""
    token = _get_fernet().encrypt(cleaned.encode("utf-8")).decode("utf-8")
    return f"{_PREFIX}{token}"


def decrypt_secret(ciphertext: str) -> str:
    """Decrypt a stored merchant secret inside backend memory only."""
    cleaned = (ciphertext or "").strip()
    if not cleaned:
        return ""
    if not cleaned.startswith(_PREFIX):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Stored merchant credential format is invalid.",
        )
    token = cleaned[len(_PREFIX) :]
    try:
        return _get_fernet().decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to decrypt company Razorpay secret with current RAZORPAY_ENCRYPTION_KEY.",
        ) from exc
