"""Service layer for Company Settings, logo uploads, payment settings, and user profile (Module 9)."""

from __future__ import annotations

import uuid

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.crypto import encrypt_secret
from app.core.security import AuthPrincipal, hash_password, verify_password
from app.models.company import Company, CompanyPaymentSettings, CompanyUser
from app.schemas.settings import (
    AdminUserProfileOut,
    AdminUserProfileUpdateRequest,
    ChangePasswordRequest,
    CompanyPaymentSettingsOut,
    CompanyPaymentSettingsUpdateRequest,
    CompanyProfileSettingsOut,
    CompanyProfileSettingsUpdateRequest,
    CompanyRazorpaySettingsOut,
    CompanyRazorpaySettingsUpdateRequest,
    CompanySettingsOverviewOut,
)
from app.services.storage_service import storage_service


def _get_company(db: Session, company_id: str) -> Company:
    company = db.scalar(select(Company).where(Company.id == company_id))
    if company is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Company not found.",
        )
    return company


def _get_admin_user(db: Session, principal: AuthPrincipal) -> CompanyUser:
    user = db.scalar(
        select(CompanyUser).where(
            CompanyUser.id == principal.subject,
            CompanyUser.company_id == principal.company_id,
        )
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Authenticated administrator account not found.",
        )
    return user


def get_or_create_payment_settings(
    db: Session, company_id: str
) -> CompanyPaymentSettings:
    settings = db.scalar(
        select(CompanyPaymentSettings).where(
            CompanyPaymentSettings.company_id == company_id
        )
    )
    if settings is None:
        settings = CompanyPaymentSettings(
            id=f"cps-{uuid.uuid4().hex[:12]}",
            company_id=company_id,
        )
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


def get_company_settings_overview(
    db: Session,
    principal: AuthPrincipal,
) -> CompanySettingsOverviewOut:
    company = _get_company(db, principal.company_id)
    user = _get_admin_user(db, principal)
    pay_settings = get_or_create_payment_settings(db, company.id)
    return CompanySettingsOverviewOut(
        profile=CompanyProfileSettingsOut.model_validate(company),
        user=AdminUserProfileOut.model_validate(user),
        payment_settings=CompanyPaymentSettingsOut.model_validate(pay_settings),
    )


def get_company_profile_settings(
    db: Session,
    principal: AuthPrincipal,
) -> CompanyProfileSettingsOut:
    return CompanyProfileSettingsOut.model_validate(
        _get_company(db, principal.company_id)
    )


def update_company_profile_settings(
    db: Session,
    principal: AuthPrincipal,
    payload: CompanyProfileSettingsUpdateRequest,
) -> CompanyProfileSettingsOut:
    company = _get_company(db, principal.company_id)

    if payload.email is not None and payload.email != company.email.strip().lower():
        conflict = db.scalar(
            select(Company.id).where(
                func.lower(Company.email) == payload.email,
                Company.id != company.id,
            )
        )
        if conflict is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Another solar company is already registered with this email.",
            )
        company.email = payload.email

    if payload.name is not None:
        company.name = payload.name
    if payload.location is not None:
        company.location = payload.location
    if payload.contact is not None:
        company.contact = payload.contact
    if payload.address is not None:
        company.address = payload.address
    if payload.short_description is not None:
        company.short_description = payload.short_description.strip()
    if payload.about is not None:
        company.about = payload.about.strip()
    if payload.services is not None:
        company.services = [s.strip() for s in payload.services if s and s.strip()]
    if payload.installation_types is not None:
        company.installation_types = [
            s.strip() for s in payload.installation_types if s and s.strip()
        ]
    if payload.is_active is not None:
        company.is_active = payload.is_active

    try:
        db.commit()
        db.refresh(company)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update company profile settings.",
        ) from exc

    return CompanyProfileSettingsOut.model_validate(company)


async def upload_company_logo(
    db: Session,
    principal: AuthPrincipal,
    logo_file: UploadFile,
) -> CompanyProfileSettingsOut:
    company = _get_company(db, principal.company_id)
    saved_urls = await storage_service.save_company_files(
        "company_logos",
        company.id,
        [logo_file],
        allow_pdf=False,
        max_files=1,
        db=db,
    )
    if not saved_urls:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A valid image file is required.",
        )

    old_logo = company.logo_url
    company.logo_url = saved_urls[0]
    try:
        db.commit()
        db.refresh(company)
    except SQLAlchemyError as exc:
        storage_service.cleanup_failed_commit(db, saved_urls)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update company logo.",
        ) from exc

    if old_logo and old_logo != company.logo_url:
        storage_service.delete_by_urls([old_logo], db=db)
        db.commit()

    return CompanyProfileSettingsOut.model_validate(company)


def get_company_payment_settings(
    db: Session,
    principal: AuthPrincipal,
) -> CompanyPaymentSettingsOut:
    settings = get_or_create_payment_settings(db, principal.company_id)
    return CompanyPaymentSettingsOut.model_validate(settings)


def update_company_payment_settings(
    db: Session,
    principal: AuthPrincipal,
    payload: CompanyPaymentSettingsUpdateRequest,
) -> CompanyPaymentSettingsOut:
    settings = get_or_create_payment_settings(db, principal.company_id)
    settings.upi_id = payload.upi_id
    settings.account_holder_name = payload.account_holder_name
    settings.bank_name = payload.bank_name
    settings.account_number = payload.account_number
    settings.ifsc_code = payload.ifsc_code
    settings.instructions = payload.instructions.strip()

    try:
        db.commit()
        db.refresh(settings)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update company payment settings.",
        ) from exc

    return CompanyPaymentSettingsOut.model_validate(settings)


def get_admin_user_profile(
    db: Session,
    principal: AuthPrincipal,
) -> AdminUserProfileOut:
    return AdminUserProfileOut.model_validate(_get_admin_user(db, principal))


def update_admin_user_profile(
    db: Session,
    principal: AuthPrincipal,
    payload: AdminUserProfileUpdateRequest,
) -> AdminUserProfileOut:
    user = _get_admin_user(db, principal)
    if payload.email is not None and payload.email != user.email.strip().lower():
        conflict = db.scalar(
            select(CompanyUser.id).where(
                func.lower(CompanyUser.email) == payload.email,
                CompanyUser.id != user.id,
            )
        )
        if conflict is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An administrator account with this email already exists.",
            )
        user.email = payload.email

    if payload.name is not None:
        user.name = payload.name.strip()
    if payload.contact is not None:
        user.contact = payload.contact
    if payload.role is not None:
        user.role = payload.role.strip()

    try:
        db.commit()
        db.refresh(user)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update administrator profile.",
        ) from exc

    return AdminUserProfileOut.model_validate(user)


def change_admin_password(
    db: Session,
    principal: AuthPrincipal,
    payload: ChangePasswordRequest,
) -> dict[str, str]:
    if payload.new_password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password and confirmation do not match.",
        )
    if payload.current_password == payload.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from your current password.",
        )

    user = _get_admin_user(db, principal)
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    user.password_hash = hash_password(payload.new_password)
    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update password.",
        ) from exc

    return {"message": "Password updated successfully."}


def _serialize_razorpay_settings(
    settings: CompanyPaymentSettings,
) -> CompanyRazorpaySettingsOut:
    mode = "live" if settings.razorpay_mode == "live" else "test"
    if mode == "live":
        active_ready = bool(
            settings.razorpay_live_key_id
            and settings.razorpay_live_key_secret_enc
        )
    else:
        active_ready = bool(
            settings.razorpay_test_key_id
            and settings.razorpay_test_key_secret_enc
        )
    return CompanyRazorpaySettingsOut(
        company_id=settings.company_id,
        razorpay_enabled=bool(settings.razorpay_enabled),
        razorpay_mode=mode,
        test_key_id=settings.razorpay_test_key_id,
        has_test_key_secret=bool(settings.razorpay_test_key_secret_enc),
        has_test_webhook_secret=bool(settings.razorpay_test_webhook_secret_enc),
        live_key_id=settings.razorpay_live_key_id,
        has_live_key_secret=bool(settings.razorpay_live_key_secret_enc),
        has_live_webhook_secret=bool(settings.razorpay_live_webhook_secret_enc),
        active_mode_configured=active_ready,
    )


def get_company_razorpay_settings(
    db: Session,
    principal: AuthPrincipal,
) -> CompanyRazorpaySettingsOut:
    settings = get_or_create_payment_settings(db, principal.company_id)
    return _serialize_razorpay_settings(settings)


def update_company_razorpay_settings(
    db: Session,
    principal: AuthPrincipal,
    payload: CompanyRazorpaySettingsUpdateRequest,
) -> CompanyRazorpaySettingsOut:
    settings = get_or_create_payment_settings(db, principal.company_id)

    if payload.test_key_id is not None:
        cleaned = payload.test_key_id.strip()
        if cleaned and not cleaned.startswith("rzp_test_"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Test Razorpay Key ID must start with 'rzp_test_'.",
            )
        settings.razorpay_test_key_id = cleaned

    if payload.live_key_id is not None:
        cleaned = payload.live_key_id.strip()
        if cleaned and not cleaned.startswith("rzp_live_"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Live Razorpay Key ID must start with 'rzp_live_'.",
            )
        settings.razorpay_live_key_id = cleaned

    if payload.test_key_secret is not None:
        cleaned = payload.test_key_secret.strip()
        settings.razorpay_test_key_secret_enc = encrypt_secret(cleaned) if cleaned else ""

    if payload.test_webhook_secret is not None:
        cleaned = payload.test_webhook_secret.strip()
        settings.razorpay_test_webhook_secret_enc = encrypt_secret(cleaned) if cleaned else ""

    if payload.live_key_secret is not None:
        cleaned = payload.live_key_secret.strip()
        settings.razorpay_live_key_secret_enc = encrypt_secret(cleaned) if cleaned else ""

    if payload.live_webhook_secret is not None:
        cleaned = payload.live_webhook_secret.strip()
        settings.razorpay_live_webhook_secret_enc = encrypt_secret(cleaned) if cleaned else ""

    if payload.razorpay_mode is not None:
        settings.razorpay_mode = payload.razorpay_mode
    if payload.razorpay_enabled is not None:
        settings.razorpay_enabled = payload.razorpay_enabled

    if settings.razorpay_enabled:
        if settings.razorpay_mode == "live" and not (
            settings.razorpay_live_key_id and settings.razorpay_live_key_secret_enc
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Live mode Key ID and Key Secret are required before enabling Razorpay in live mode.",
            )
        if settings.razorpay_mode == "test" and not (
            settings.razorpay_test_key_id and settings.razorpay_test_key_secret_enc
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Test mode Key ID and Key Secret are required before enabling Razorpay in test mode.",
            )

    try:
        db.commit()
        db.refresh(settings)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save Razorpay merchant settings.",
        ) from exc

    return _serialize_razorpay_settings(settings)
