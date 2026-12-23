"""Safe asset delivery & short-lived signed URL routes enforcing tenant and customer isolation."""

from datetime import datetime, timedelta, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    AuthPrincipal,
    UserRole,
    assert_company_ownership,
    bearer_scheme,
    decode_access_token,
)
from app.database.connection import get_db
from app.models.operations import Enquiry, ProjectUpdate
from app.models.payment import MediaAsset, Payment, PaymentTransaction
from app.services.storage_service import (
    ALLOWED_DOCUMENT_EXTENSIONS,
    PUBLIC_UPLOAD_CATEGORIES,
    storage_service,
)

router = APIRouter(prefix="/api/uploads", tags=["Uploads"])


class SignedAssetUrlOut(BaseModel):
    """Short-lived signed delivery URL response for private Cloudinary assets."""

    signed_url: str
    expires_in: int
    expires_at: datetime
    storage_provider: str
    public_id: str


def _verify_customer_file_ownership(
    db: Session,
    principal: AuthPrincipal,
    category: str,
    asset_url: str,
) -> None:
    """Ensure a customer can only download files belonging to their own records."""
    if category == "enquiries":
        enquiries = db.scalars(
            select(Enquiry.photos).where(
                Enquiry.company_id == principal.company_id,
                Enquiry.customer_id == principal.customer_id,
            )
        ).all()
        if any(asset_url in (photos or []) for photos in enquiries):
            return
    elif category == "project_updates":
        updates = db.scalars(
            select(ProjectUpdate.attachments).where(
                ProjectUpdate.company_id == principal.company_id,
                ProjectUpdate.customer_id == principal.customer_id,
            )
        ).all()
        if any(asset_url in (atts or []) for atts in updates):
            return
    elif category == "payment_proofs":
        pay_match = db.scalar(
            select(Payment.id).where(
                Payment.company_id == principal.company_id,
                Payment.customer_id == principal.customer_id,
                Payment.proof_image_url == asset_url,
            )
        )
        if pay_match is not None:
            return
        tx_match = db.scalar(
            select(PaymentTransaction.id).where(
                PaymentTransaction.company_id == principal.company_id,
                PaymentTransaction.customer_id == principal.customer_id,
                PaymentTransaction.proof_image_url == asset_url,
            )
        )
        if tx_match is not None:
            return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access denied: uploaded file does not belong to your account.",
    )


def _authorize_asset_request(
    db: Session,
    *,
    category: str,
    company_id: str,
    filename: str,
    credentials: HTTPAuthorizationCredentials | None,
) -> tuple[bool, str]:
    is_public = category in PUBLIC_UPLOAD_CATEGORIES
    asset_url = f"/api/uploads/{category}/{company_id}/{filename}"
    if not is_public:
        if credentials is None or not credentials.credentials:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication is required to access private company files.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        principal = decode_access_token(credentials.credentials)
        assert_company_ownership(principal, company_id)

        if principal.role == UserRole.CUSTOMER:
            if not principal.customer_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Customer identity missing from token.",
                )
            _verify_customer_file_ownership(db, principal, category, asset_url)
    return is_public, asset_url


@router.get("/{category}/{company_id}/{filename}/signed-url", response_model=SignedAssetUrlOut)
def get_signed_asset_url(
    category: str,
    company_id: str,
    filename: str,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> SignedAssetUrlOut:
    """Issue a short-lived signed Cloudinary URL for an authorized private asset."""
    _is_public, asset_url = _authorize_asset_request(
        db,
        category=category,
        company_id=company_id,
        filename=filename,
        credentials=credentials,
    )
    asset = db.scalar(
        select(MediaAsset).where(
            MediaAsset.company_id == company_id,
            MediaAsset.access_url == asset_url,
        )
    )
    if asset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Asset metadata record not found.",
        )
    if asset.storage_provider != "cloudinary":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Short-lived signed URLs are only issued for Cloudinary-backed assets.",
        )

    signed_url, ttl = storage_service.generate_signed_cloudinary_url(asset)
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=ttl)
    return SignedAssetUrlOut(
        signed_url=signed_url,
        expires_in=ttl,
        expires_at=expires_at,
        storage_provider=asset.storage_provider,
        public_id=asset.public_id,
    )


@router.get("/{category}/{company_id}/{filename}")
async def get_uploaded_asset(
    category: str,
    company_id: str,
    filename: str,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Response:
    """Serve validated uploaded files via authenticated Cloudinary delivery or local fallback."""
    is_public, asset_url = _authorize_asset_request(
        db,
        category=category,
        company_id=company_id,
        filename=filename,
        credentials=credentials,
    )
    cache_control = "public, max-age=3600" if is_public else "private, no-store"

    asset = db.scalar(
        select(MediaAsset).where(
            MediaAsset.company_id == company_id,
            MediaAsset.access_url == asset_url,
        )
    )
    if asset is not None and asset.storage_provider == "cloudinary":
        signed_url, _ttl = storage_service.generate_signed_cloudinary_url(asset)
        cfg = get_settings()
        try:
            async with httpx.AsyncClient(
                timeout=cfg.cloudinary_upload_timeout_seconds
            ) as client:
                remote = await client.get(signed_url)
        except httpx.TimeoutException as exc:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Timed out fetching asset from Cloudinary.",
            ) from exc
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to fetch asset from Cloudinary.",
            ) from exc

        if remote.status_code >= 400:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Asset could not be retrieved from Cloudinary.",
            )
        media_type = asset.mime_type or ALLOWED_DOCUMENT_EXTENSIONS.get(
            f".{asset.file_format}", "application/octet-stream"
        )
        return Response(
            content=remote.content,
            media_type=media_type,
            headers={
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": cache_control,
            },
        )

    file_path = storage_service.resolve_asset_path(category, company_id, filename)
    media_type = ALLOWED_DOCUMENT_EXTENSIONS.get(
        file_path.suffix.lower(), "application/octet-stream"
    )
    return FileResponse(
        path=file_path,
        media_type=media_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": cache_control,
        },
    )
