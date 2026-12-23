"""Cloudinary-backed asset storage service with local dev fallback for SunTrack.

Organizes assets strictly by company and category:
- ``companies/{company_id}/enquiries`` (private, ``delivery_type="authenticated"``)
- ``companies/{company_id}/project_updates`` (private, ``delivery_type="authenticated"``)
- ``companies/{company_id}/payment_proofs`` (private, ``delivery_type="authenticated"``)
- ``companies/{company_id}/logos`` (public, ``delivery_type="upload"``)

All file uploads enforce extension, MIME, size, and binary magic-byte checks
before any bytes leave the backend. When Cloudinary credentials are present in
environment variables, uploads are backend-signed and metadata is stored in
``media_assets``. When Cloudinary is unconfigured in non-production local dev,
``CloudinaryUploadStorage`` delegates to local disk storage while keeping the
exact same database metadata and access-control model.
"""

from __future__ import annotations

import hashlib
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import urlencode
from uuid import uuid4

import httpx
from fastapi import HTTPException, UploadFile, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.payment import MediaAsset

MAX_ENQUIRY_PHOTOS = 5
MAX_ATTACHMENT_FILES = 5

ALLOWED_IMAGE_EXTENSIONS: dict[str, str] = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}

ALLOWED_DOCUMENT_EXTENSIONS: dict[str, str] = {
    **ALLOWED_IMAGE_EXTENSIONS,
    ".pdf": "application/pdf",
}

ALLOWED_IMAGE_MIME_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/pjpeg",
    "image/png",
    "image/webp",
}

ALLOWED_DOCUMENT_MIME_TYPES = {
    *ALLOWED_IMAGE_MIME_TYPES,
    "application/pdf",
}

ALLOWED_CATEGORIES = {
    "enquiries",
    "project_updates",
    "payment_proofs",
    "company_logos",
}

PUBLIC_UPLOAD_CATEGORIES = {"company_logos"}

_CATEGORY_FOLDER_MAP = {
    "enquiries": "enquiries",
    "project_updates": "project_updates",
    "payment_proofs": "payment_proofs",
    "company_logos": "logos",
}

_SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
_SAFE_FILENAME_RE = re.compile(r"^[a-f0-9]{32}\.(jpg|jpeg|png|webp|pdf)$")


@dataclass(frozen=True)
class StagedUploadFile:
    original_filename: str
    stored_filename: str
    file_stem: str
    extension: str
    mime_type: str
    content: bytes
    bytes_size: int
    resource_type: str
    delivery_type: str


def _has_valid_signature(data: bytes, extension: str) -> bool:
    """Verify binary magic header matches the declared file extension."""
    if extension == ".pdf":
        return len(data) >= 5 and data[:5] == b"%PDF-"
    if len(data) < 12:
        return False
    if extension in {".jpg", ".jpeg"}:
        return data[:3] == b"\xff\xd8\xff"
    if extension == ".png":
        return data[:8] == b"\x89PNG\r\n\x1a\n"
    if extension == ".webp":
        return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return False


def _validate_safe_segment(value: str, label: str) -> str:
    if not _SAFE_SEGMENT_RE.match(value):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {label}.",
        )
    return value


def build_cloudinary_signature(params: Dict[str, Any], api_secret: str) -> str:
    """Sign sorted non-empty Cloudinary API parameters using SHA-256."""
    filtered = {
        k: v
        for k, v in params.items()
        if v is not None and v != "" and k not in {"file", "api_key", "resource_type", "signature"}
    }
    serialized = "&".join(f"{k}={filtered[k]}" for k in sorted(filtered.keys()))
    payload = f"{serialized}{api_secret}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


class LocalUploadStorage:
    """Local-disk storage helper preserved for unconfigured development environments."""

    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = (base_dir or get_settings().upload_path).resolve()

    def write_staged(
        self,
        category: str,
        safe_company_id: str,
        staged: List[StagedUploadFile],
    ) -> List[Tuple[StagedUploadFile, str, str]]:
        target_dir = (self.base_dir / category / safe_company_id).resolve()
        if not str(target_dir).startswith(str(self.base_dir)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid upload directory.",
            )
        target_dir.mkdir(parents=True, exist_ok=True)
        written_paths: List[Path] = []
        results: List[Tuple[StagedUploadFile, str, str]] = []
        folder_seg = _CATEGORY_FOLDER_MAP[category]

        try:
            for item in staged:
                dest_path = target_dir / item.stored_filename
                dest_path.write_bytes(item.content)
                written_paths.append(dest_path)
                access_url = f"/api/uploads/{category}/{safe_company_id}/{item.stored_filename}"
                public_id = f"companies/{safe_company_id}/{folder_seg}/{item.file_stem}"
                results.append((item, public_id, access_url))
        except Exception:
            for path in written_paths:
                path.unlink(missing_ok=True)
            raise
        return results

    def resolve_asset_path(self, category: str, company_id: str, filename: str) -> Path:
        if category not in ALLOWED_CATEGORIES:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")
        safe_company_id = _validate_safe_segment(company_id, "company identifier")
        if not _SAFE_FILENAME_RE.match(filename):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")
        candidate = (self.base_dir / category / safe_company_id / filename).resolve()
        expected_parent = (self.base_dir / category / safe_company_id).resolve()
        if candidate.parent != expected_parent or not candidate.is_file():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")
        return candidate

    def delete_local_url(self, url: str) -> None:
        prefix = "/api/uploads/"
        if not isinstance(url, str) or not url.startswith(prefix):
            return
        remainder = url[len(prefix) :]
        parts = remainder.split("/")
        if len(parts) != 3:
            return
        category, company_id, filename = parts
        if (
            category not in ALLOWED_CATEGORIES
            or not _SAFE_SEGMENT_RE.match(company_id)
            or not _SAFE_FILENAME_RE.match(filename)
        ):
            return
        candidate = (self.base_dir / category / company_id / filename).resolve()
        expected_parent = (self.base_dir / category / company_id).resolve()
        if candidate.parent == expected_parent and candidate.is_file():
            candidate.unlink(missing_ok=True)


class CloudinaryUploadStorage:
    """Cloudinary-backed asset storage preserving SunTrack's storage interface."""

    def __init__(self, base_dir: Path | None = None) -> None:
        self._local = LocalUploadStorage(base_dir=base_dir)
        self._remote_meta_by_url: Dict[str, Tuple[str, str, str]] = {}

    @property
    def base_dir(self) -> Path:
        return self._local.base_dir

    async def _validate_and_stage(
        self,
        category: str,
        company_id: str,
        files: Iterable[UploadFile],
        *,
        allow_pdf: bool,
        max_files: int,
    ) -> tuple[str, List[StagedUploadFile]]:
        if category not in ALLOWED_CATEGORIES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid upload category.",
            )

        upload_list = [f for f in files if f and (f.filename or "").strip()]
        if not upload_list:
            return _validate_safe_segment(company_id, "company identifier"), []

        if len(upload_list) > max_files:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"At most {max_files} files may be uploaded at once.",
            )

        safe_company_id = _validate_safe_segment(company_id, "company identifier")
        allowed_exts = ALLOWED_DOCUMENT_EXTENSIONS if allow_pdf else ALLOWED_IMAGE_EXTENSIONS
        allowed_mimes = ALLOWED_DOCUMENT_MIME_TYPES if allow_pdf else ALLOWED_IMAGE_MIME_TYPES
        ext_label = "JPG, JPEG, PNG, WEBP, or PDF" if allow_pdf else "JPG, JPEG, PNG, or WEBP"

        max_mb = max(1, get_settings().max_upload_size_mb)
        max_bytes = max_mb * 1024 * 1024
        delivery_type = "upload" if category in PUBLIC_UPLOAD_CATEGORIES else "authenticated"

        staged: List[StagedUploadFile] = []
        for upload in upload_list:
            raw_name = Path(upload.filename or "").name
            ext = Path(raw_name).suffix.lower()
            if ext not in allowed_exts:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Only {ext_label} files are allowed.",
                )

            content_type = (upload.content_type or "").lower().split(";")[0].strip()
            if content_type and content_type not in allowed_mimes:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Unsupported file MIME type.",
                )

            content = await upload.read(max_bytes + 1)
            if len(content) == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Uploaded file cannot be empty.",
                )
            if len(content) > max_bytes:
                raise HTTPException(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE
                    if hasattr(status, "HTTP_413_CONTENT_TOO_LARGE")
                    else status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"Each file must be {max_mb} MB or smaller.",
                )
            if not _has_valid_signature(content, ext):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Uploaded file failed content signature validation.",
                )

            stem = uuid4().hex
            stored_filename = f"{stem}{ext}"
            resource_type = "raw" if ext == ".pdf" else "image"
            staged.append(
                StagedUploadFile(
                    original_filename=raw_name[:255],
                    stored_filename=stored_filename,
                    file_stem=stem,
                    extension=ext,
                    mime_type=content_type or allowed_exts[ext],
                    content=content,
                    bytes_size=len(content),
                    resource_type=resource_type,
                    delivery_type=delivery_type,
                )
            )
        return safe_company_id, staged

    async def _upload_single_to_cloudinary(
        self,
        *,
        category: str,
        company_id: str,
        item: StagedUploadFile,
    ) -> Dict[str, Any]:
        cfg = get_settings()
        cloud_name = cfg.cloudinary_cloud_name.strip()
        api_key = cfg.cloudinary_api_key.strip()
        api_secret = cfg.cloudinary_api_secret.strip()
        base_url = cfg.cloudinary_api_base_url.rstrip("/")

        folder = f"companies/{company_id}/{_CATEGORY_FOLDER_MAP[category]}"
        timestamp = int(time.time())
        public_id = item.file_stem if item.resource_type == "image" else item.stored_filename

        sign_params = {
            "folder": folder,
            "public_id": public_id,
            "timestamp": timestamp,
            "type": item.delivery_type,
        }
        signature = build_cloudinary_signature(sign_params, api_secret)

        upload_url = f"{base_url}/{cloud_name}/{item.resource_type}/upload"
        form_data = {
            "folder": folder,
            "public_id": public_id,
            "timestamp": str(timestamp),
            "type": item.delivery_type,
            "api_key": api_key,
            "signature": signature,
        }

        try:
            async with httpx.AsyncClient(
                timeout=cfg.cloudinary_upload_timeout_seconds
            ) as client:
                resp = await client.post(
                    upload_url,
                    data=form_data,
                    files={"file": (item.stored_filename, item.content, item.mime_type)},
                )
        except httpx.TimeoutException as exc:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Cloudinary upload timed out. Please retry.",
            ) from exc
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Unable to connect to Cloudinary upload service.",
            ) from exc

        if resp.status_code >= 400:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Cloudinary rejected the uploaded asset.",
            )
        return resp.json()

    async def _destroy_cloudinary_asset(
        self,
        *,
        public_id: str,
        resource_type: str,
        delivery_type: str,
    ) -> None:
        cfg = get_settings()
        if not cfg.is_cloudinary_configured:
            return
        cloud_name = cfg.cloudinary_cloud_name.strip()
        api_key = cfg.cloudinary_api_key.strip()
        api_secret = cfg.cloudinary_api_secret.strip()
        base_url = cfg.cloudinary_api_base_url.rstrip("/")

        timestamp = int(time.time())
        sign_params = {
            "invalidate": "true",
            "public_id": public_id,
            "timestamp": timestamp,
            "type": delivery_type,
        }
        signature = build_cloudinary_signature(sign_params, api_secret)
        destroy_url = f"{base_url}/{cloud_name}/{resource_type}/destroy"
        try:
            async with httpx.AsyncClient(
                timeout=cfg.cloudinary_upload_timeout_seconds
            ) as client:
                await client.post(
                    destroy_url,
                    data={
                        "public_id": public_id,
                        "type": delivery_type,
                        "invalidate": "true",
                        "timestamp": str(timestamp),
                        "api_key": api_key,
                        "signature": signature,
                    },
                )
        except httpx.HTTPError:
            pass

    def _destroy_cloudinary_asset_sync(
        self,
        *,
        public_id: str,
        resource_type: str,
        delivery_type: str,
    ) -> None:
        cfg = get_settings()
        if not cfg.is_cloudinary_configured:
            return
        cloud_name = cfg.cloudinary_cloud_name.strip()
        api_key = cfg.cloudinary_api_key.strip()
        api_secret = cfg.cloudinary_api_secret.strip()
        base_url = cfg.cloudinary_api_base_url.rstrip("/")

        timestamp = int(time.time())
        sign_params = {
            "invalidate": "true",
            "public_id": public_id,
            "timestamp": timestamp,
            "type": delivery_type,
        }
        signature = build_cloudinary_signature(sign_params, api_secret)
        destroy_url = f"{base_url}/{cloud_name}/{resource_type}/destroy"
        try:
            with httpx.Client(timeout=cfg.cloudinary_upload_timeout_seconds) as client:
                client.post(
                    destroy_url,
                    data={
                        "public_id": public_id,
                        "type": delivery_type,
                        "invalidate": "true",
                        "timestamp": str(timestamp),
                        "api_key": api_key,
                        "signature": signature,
                    },
                )
        except httpx.HTTPError:
            pass

    async def save_company_files(
        self,
        category: str,
        company_id: str,
        files: Iterable[UploadFile],
        *,
        allow_pdf: bool = False,
        max_files: int = MAX_ATTACHMENT_FILES,
        db: Optional[Session] = None,
    ) -> List[str]:
        """Validate, upload to Cloudinary (or local dev fallback), and persist MediaAsset rows."""
        safe_company_id, staged = await self._validate_and_stage(
            category,
            company_id,
            files,
            allow_pdf=allow_pdf,
            max_files=max_files,
        )
        if not staged:
            return []

        cfg = get_settings()
        is_public = category in PUBLIC_UPLOAD_CATEGORIES
        folder_seg = _CATEGORY_FOLDER_MAP[category]

        if cfg.is_cloudinary_configured:
            uploaded_meta: List[Tuple[str, str, str]] = []
            access_urls: List[str] = []
            try:
                for item in staged:
                    res = await self._upload_single_to_cloudinary(
                        category=category,
                        company_id=safe_company_id,
                        item=item,
                    )
                    full_public_id = str(
                        res.get("public_id")
                        or f"companies/{safe_company_id}/{folder_seg}/{item.file_stem}"
                    )
                    secure_url = str(res.get("secure_url") or res.get("url") or "")
                    if not secure_url:
                        raise HTTPException(
                            status_code=status.HTTP_502_BAD_GATEWAY,
                            detail="Cloudinary response missing secure asset URL.",
                        )
                    # Public company logos expose secure_url directly; private assets use gated /api/uploads path
                    access_url = (
                        secure_url
                        if is_public
                        else f"/api/uploads/{category}/{safe_company_id}/{item.stored_filename}"
                    )
                    uploaded_meta.append(
                        (full_public_id, item.resource_type, item.delivery_type)
                    )
                    access_urls.append(access_url)
                    self._remote_meta_by_url[access_url] = (
                        full_public_id,
                        item.resource_type,
                        item.delivery_type,
                    )
                    if len(self._remote_meta_by_url) > 1000:
                        oldest_key = next(iter(self._remote_meta_by_url))
                        self._remote_meta_by_url.pop(oldest_key, None)

                    if db is not None:
                        db.add(
                            MediaAsset(
                                id=f"ast-{uuid4().hex[:12]}",
                                company_id=safe_company_id,
                                category=category,
                                storage_provider="cloudinary",
                                public_id=full_public_id,
                                resource_type=item.resource_type,
                                delivery_type=item.delivery_type,
                                file_format=item.extension.lstrip("."),
                                bytes_size=int(res.get("bytes") or item.bytes_size),
                                mime_type=item.mime_type,
                                secure_url=secure_url,
                                access_url=access_url,
                                original_filename=item.original_filename,
                            )
                        )
                return access_urls
            except Exception:
                for pub_id, r_type, d_type in uploaded_meta:
                    await self._destroy_cloudinary_asset(
                        public_id=pub_id,
                        resource_type=r_type,
                        delivery_type=d_type,
                    )
                raise

        if cfg.environment.lower() == "production":
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Cloudinary storage is required in production environments.",
            )

        written = self._local.write_staged(category, safe_company_id, staged)
        urls: List[str] = []
        for item, public_id, access_url in written:
            urls.append(access_url)
            if db is not None:
                db.add(
                    MediaAsset(
                        id=f"ast-{uuid4().hex[:12]}",
                        company_id=safe_company_id,
                        category=category,
                        storage_provider="local",
                        public_id=public_id,
                        resource_type=item.resource_type,
                        delivery_type=item.delivery_type,
                        file_format=item.extension.lstrip("."),
                        bytes_size=item.bytes_size,
                        mime_type=item.mime_type,
                        secure_url=access_url,
                        access_url=access_url,
                        original_filename=item.original_filename,
                    )
                )
        return urls

    async def save_enquiry_photos(
        self,
        company_id: str,
        files: Iterable[UploadFile],
        *,
        db: Optional[Session] = None,
    ) -> List[str]:
        """Validate and persist uploaded enquiry site photos."""
        return await self.save_company_files(
            "enquiries",
            company_id,
            files,
            allow_pdf=False,
            max_files=MAX_ENQUIRY_PHOTOS,
            db=db,
        )

    def resolve_asset_path(self, category: str, company_id: str, filename: str) -> Path:
        return self._local.resolve_asset_path(category, company_id, filename)

    def generate_signed_cloudinary_url(
        self,
        asset: MediaAsset,
        *,
        ttl_seconds: Optional[int] = None,
    ) -> tuple[str, int]:
        """Create a short-lived Cloudinary signed download URL for an authenticated asset."""
        cfg = get_settings()
        if not cfg.is_cloudinary_configured:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Cloudinary credentials are not configured.",
            )
        ttl = ttl_seconds or cfg.cloudinary_signed_url_ttl_seconds
        now = int(time.time())
        expires_at = now + ttl
        api_secret = cfg.cloudinary_api_secret.strip()
        api_key = cfg.cloudinary_api_key.strip()
        cloud_name = cfg.cloudinary_cloud_name.strip()
        base_url = cfg.cloudinary_api_base_url.rstrip("/")

        sign_params = {
            "attachment": "false",
            "expires_at": expires_at,
            "public_id": asset.public_id,
            "timestamp": now,
            "type": asset.delivery_type,
        }
        signature = build_cloudinary_signature(sign_params, api_secret)
        query = urlencode(
            {
                "api_key": api_key,
                "attachment": "false",
                "expires_at": expires_at,
                "public_id": asset.public_id,
                "signature": signature,
                "timestamp": now,
                "type": asset.delivery_type,
            }
        )
        return (
            f"{base_url}/{cloud_name}/{asset.resource_type}/download?{query}",
            ttl,
        )

    def delete_by_urls(
        self,
        urls: Iterable[str],
        *,
        db: Optional[Session] = None,
    ) -> None:
        """Best-effort cleanup for stored upload URLs on Cloudinary, local disk, and DB."""
        url_list = [u for u in urls if isinstance(u, str) and u.strip()]
        if not url_list:
            return

        for url in url_list:
            self._local.delete_local_url(url)

        if db is not None:
            assets = list(
                db.scalars(
                    select(MediaAsset).where(MediaAsset.access_url.in_(url_list))
                ).all()
            )
            for asset in assets:
                if asset.storage_provider == "cloudinary":
                    self._destroy_cloudinary_asset_sync(
                        public_id=asset.public_id,
                        resource_type=asset.resource_type,
                        delivery_type=asset.delivery_type,
                    )
            db.execute(delete(MediaAsset).where(MediaAsset.access_url.in_(url_list)))

    def cleanup_failed_commit(
        self,
        db: Optional[Session],
        urls: Iterable[str],
    ) -> None:
        """Destroy Cloudinary/local assets uploaded in a failed transaction."""
        url_list = [u for u in urls if isinstance(u, str) and u.strip()]
        if not url_list:
            return

        for url in url_list:
            self._local.delete_local_url(url)
            meta = self._remote_meta_by_url.pop(url, None)
            if meta is not None:
                pub_id, res_type, deliv_type = meta
                self._destroy_cloudinary_asset_sync(
                    public_id=pub_id,
                    resource_type=res_type,
                    delivery_type=deliv_type,
                )

        # Fallback if a caller staged MediaAsset directly
        if db is not None:
            for obj in list(db.new):
                if (
                    isinstance(obj, MediaAsset)
                    and obj.access_url in url_list
                    and obj.storage_provider == "cloudinary"
                ):
                    self._destroy_cloudinary_asset_sync(
                        public_id=obj.public_id,
                        resource_type=obj.resource_type,
                        delivery_type=obj.delivery_type,
                    )


storage_service = CloudinaryUploadStorage()
