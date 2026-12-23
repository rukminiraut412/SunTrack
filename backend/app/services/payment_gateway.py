"""Multi-company Razorpay gateway adapter (Module 7 & Razorpay Integration).

Credentials are resolved per solar company from ``company_payment_settings`` and
decrypted inside backend memory using ``RAZORPAY_ENCRYPTION_KEY``. No global
merchant keys or secrets are stored or returned in API responses.
"""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from typing import Any, Dict

import httpx
from fastapi import HTTPException, status

from app.core.config import get_settings
from app.core.crypto import decrypt_secret
from app.models.company import CompanyPaymentSettings


@dataclass(frozen=True)
class CompanyRazorpayCredentials:
    company_id: str
    mode: str  # "test" or "live"
    key_id: str
    key_secret: str
    webhook_secret: str


@dataclass(frozen=True)
class GatewayStatus:
    provider: str
    configured: bool
    live_mode: bool
    mode: str
    key_id: str
    webhook_configured: bool
    message: str


class RazorpayGatewayAdapter:
    """Stateless Razorpay HTTP & signature helper scoped per company credentials."""

    provider_name = "razorpay"

    def get_company_status(
        self,
        settings_row: CompanyPaymentSettings | None,
    ) -> GatewayStatus:
        if settings_row is None:
            return GatewayStatus(
                provider=self.provider_name,
                configured=False,
                live_mode=False,
                mode="test",
                key_id="",
                webhook_configured=False,
                message="Company Razorpay merchant credentials are not configured.",
            )

        mode = "live" if settings_row.razorpay_mode == "live" else "test"
        if mode == "live":
            key_id = settings_row.razorpay_live_key_id.strip()
            has_secret = bool(settings_row.razorpay_live_key_secret_enc)
            has_webhook = bool(settings_row.razorpay_live_webhook_secret_enc)
        else:
            key_id = settings_row.razorpay_test_key_id.strip()
            has_secret = bool(settings_row.razorpay_test_key_secret_enc)
            has_webhook = bool(settings_row.razorpay_test_webhook_secret_enc)

        configured = bool(settings_row.razorpay_enabled and key_id and has_secret)
        msg = (
            f"Razorpay configured in {mode} mode for this company."
            if configured
            else "Company Razorpay merchant credentials are not enabled or incomplete."
        )
        return GatewayStatus(
            provider=self.provider_name,
            configured=configured,
            live_mode=configured and mode == "live",
            mode=mode,
            key_id=key_id if configured else "",
            webhook_configured=has_webhook,
            message=msg,
        )

    def resolve_company_credentials(
        self,
        settings_row: CompanyPaymentSettings | None,
        *,
        mode_override: str | None = None,
        require_enabled: bool = True,
    ) -> CompanyRazorpayCredentials:
        if settings_row is None:
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail="Razorpay is not configured for this solar company.",
            )
        if require_enabled and not settings_row.razorpay_enabled:
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail="Online Razorpay payments are not enabled for this solar company.",
            )

        mode = mode_override or ("live" if settings_row.razorpay_mode == "live" else "test")
        if mode == "live":
            key_id = settings_row.razorpay_live_key_id.strip()
            secret_enc = settings_row.razorpay_live_key_secret_enc
            webhook_enc = settings_row.razorpay_live_webhook_secret_enc
        else:
            key_id = settings_row.razorpay_test_key_id.strip()
            secret_enc = settings_row.razorpay_test_key_secret_enc
            webhook_enc = settings_row.razorpay_test_webhook_secret_enc

        if not key_id or not secret_enc:
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail=f"Razorpay {mode} credentials are incomplete for this solar company.",
            )

        return CompanyRazorpayCredentials(
            company_id=settings_row.company_id,
            mode=mode,
            key_id=key_id,
            key_secret=decrypt_secret(secret_enc),
            webhook_secret=decrypt_secret(webhook_enc) if webhook_enc else "",
        )

    def create_remote_order(
        self,
        creds: CompanyRazorpayCredentials,
        *,
        amount_paise: int,
        currency: str,
        receipt: str,
        notes: Dict[str, str],
    ) -> Dict[str, Any]:
        """Call Razorpay Orders API using the recipient company's merchant credentials."""
        cfg = get_settings()
        base_url = cfg.razorpay_api_base_url.rstrip("/")
        url = f"{base_url}/orders"
        payload = {
            "amount": amount_paise,
            "currency": currency,
            "receipt": receipt[:40],
            "notes": notes,
        }
        try:
            with httpx.Client(timeout=cfg.razorpay_timeout_seconds) as client:
                resp = client.post(
                    url,
                    json=payload,
                    auth=(creds.key_id, creds.key_secret),
                )
        except httpx.TimeoutException as exc:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Razorpay API timed out while creating order.",
            ) from exc
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Unable to reach Razorpay API.",
            ) from exc

        if resp.status_code >= 400:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Razorpay rejected the order creation request.",
            )
        return resp.json()

    def fetch_remote_payment(
        self,
        creds: CompanyRazorpayCredentials,
        razorpay_payment_id: str,
    ) -> Dict[str, Any]:
        """Fetch authoritative payment status and amount directly from Razorpay API."""
        cfg = get_settings()
        base_url = cfg.razorpay_api_base_url.rstrip("/")
        url = f"{base_url}/payments/{razorpay_payment_id}"
        try:
            with httpx.Client(timeout=cfg.razorpay_timeout_seconds) as client:
                resp = client.get(url, auth=(creds.key_id, creds.key_secret))
        except httpx.TimeoutException as exc:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Razorpay API timed out while verifying payment.",
            ) from exc
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Unable to reach Razorpay API for payment verification.",
            ) from exc

        if resp.status_code >= 400:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Razorpay payment record could not be verified with merchant credentials.",
            )
        return resp.json()

    @staticmethod
    def verify_checkout_signature(
        key_secret: str,
        razorpay_order_id: str,
        razorpay_payment_id: str,
        signature: str,
    ) -> bool:
        if not key_secret or not razorpay_order_id or not razorpay_payment_id or not signature:
            return False
        message = f"{razorpay_order_id}|{razorpay_payment_id}".encode("utf-8")
        expected = hmac.new(
            key_secret.encode("utf-8"), message, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, signature.strip())

    @staticmethod
    def verify_webhook_signature(
        webhook_secret: str,
        raw_body: bytes,
        signature: str,
    ) -> bool:
        if not webhook_secret or not raw_body or not signature:
            return False
        expected = hmac.new(
            webhook_secret.encode("utf-8"), raw_body, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, signature.strip())


payment_gateway = RazorpayGatewayAdapter()
