"""Company Settings routes for profile, payment configuration, admin profile, and password (Module 9)."""

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.core.security import AuthPrincipal, require_company_admin
from app.database.connection import get_db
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
from app.services.settings_service import (
    change_admin_password,
    get_admin_user_profile,
    get_company_payment_settings,
    get_company_profile_settings,
    get_company_razorpay_settings,
    get_company_settings_overview,
    update_admin_user_profile,
    update_company_payment_settings,
    update_company_profile_settings,
    update_company_razorpay_settings,
    upload_company_logo,
)

router = APIRouter(prefix="/api/company/settings", tags=["Company Settings"])


@router.get("", response_model=CompanySettingsOverviewOut)
def get_all_settings(
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> CompanySettingsOverviewOut:
    """Return company profile, admin profile, and payment settings."""
    return get_company_settings_overview(db, principal=principal)


@router.get("/profile", response_model=CompanyProfileSettingsOut)
def get_profile_settings(
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> CompanyProfileSettingsOut:
    return get_company_profile_settings(db, principal=principal)


@router.put("/profile", response_model=CompanyProfileSettingsOut)
@router.patch("/profile", response_model=CompanyProfileSettingsOut)
def put_or_patch_profile_settings(
    payload: CompanyProfileSettingsUpdateRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> CompanyProfileSettingsOut:
    return update_company_profile_settings(db, principal=principal, payload=payload)


@router.post("/logo", response_model=CompanyProfileSettingsOut)
async def post_company_logo(
    logo: UploadFile = File(...),
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> CompanyProfileSettingsOut:
    """Upload and validate company logo image."""
    return await upload_company_logo(db, principal=principal, logo_file=logo)


@router.get("/payment", response_model=CompanyPaymentSettingsOut)
def get_payment_settings(
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> CompanyPaymentSettingsOut:
    return get_company_payment_settings(db, principal=principal)


@router.put("/payment", response_model=CompanyPaymentSettingsOut)
@router.patch("/payment", response_model=CompanyPaymentSettingsOut)
def put_or_patch_payment_settings(
    payload: CompanyPaymentSettingsUpdateRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> CompanyPaymentSettingsOut:
    return update_company_payment_settings(db, principal=principal, payload=payload)


@router.get("/user", response_model=AdminUserProfileOut)
def get_user_settings(
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> AdminUserProfileOut:
    return get_admin_user_profile(db, principal=principal)


@router.put("/user", response_model=AdminUserProfileOut)
@router.patch("/user", response_model=AdminUserProfileOut)
def put_or_patch_user_settings(
    payload: AdminUserProfileUpdateRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> AdminUserProfileOut:
    return update_admin_user_profile(db, principal=principal, payload=payload)


@router.post("/change-password")
def post_change_password(
    payload: ChangePasswordRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Update authenticated company admin password."""
    return change_admin_password(db, principal=principal, payload=payload)


@router.get("/razorpay", response_model=CompanyRazorpaySettingsOut)
def get_razorpay_settings(
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> CompanyRazorpaySettingsOut:
    """Retrieve masked company-specific Razorpay configuration status."""
    return get_company_razorpay_settings(db, principal=principal)


@router.put("/razorpay", response_model=CompanyRazorpaySettingsOut)
@router.patch("/razorpay", response_model=CompanyRazorpaySettingsOut)
def put_or_patch_razorpay_settings(
    payload: CompanyRazorpaySettingsUpdateRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> CompanyRazorpaySettingsOut:
    """Configure company-specific Razorpay test and/or live merchant credentials (secrets encrypted at rest)."""
    return update_company_razorpay_settings(db, principal=principal, payload=payload)
