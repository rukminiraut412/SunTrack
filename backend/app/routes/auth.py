from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.rate_limit import rate_limit
from app.core.security import AuthPrincipal, require_company_admin, require_customer
from app.database.connection import get_db
from app.schemas.auth import (
    AuthenticatedMeResponse,
    CompanyAuthResponse,
    CompanyLoginRequest,
    CompanyRegisterRequest,
    CustomerAccessTokenRequest,
    CustomerAuthResponse,
    CustomerLoginRequest,
    CustomerMeResponse,
    CustomerVerifyResponse,
)
from app.services.auth_service import (
    authenticate_customer_by_access_token,
    get_company_admin_me,
    get_customer_me,
    login_company_admin,
    login_customer,
    register_company,
    verify_customer_session,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post(
    "/company/register",
    response_model=CompanyAuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register Solar Company & Primary Admin",
)
def register_company_endpoint(
    payload: CompanyRegisterRequest,
    db: Session = Depends(get_db),
) -> CompanyAuthResponse:
    """Create a new solar company tenant and its primary administrator account."""
    return register_company(db, payload)


@router.post(
    "/company/login",
    response_model=CompanyAuthResponse,
    status_code=status.HTTP_200_OK,
    summary="Company Admin Login",
    dependencies=[Depends(rate_limit("company_login", "rate_limit_company_login_max"))],
)
def login_company_endpoint(
    payload: CompanyLoginRequest,
    db: Session = Depends(get_db),
) -> CompanyAuthResponse:
    """Authenticate a company administrator and issue a JWT access token."""
    return login_company_admin(db, payload)


@router.get(
    "/me",
    response_model=AuthenticatedMeResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Current Company Admin Profile",
)
def read_current_admin(
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> AuthenticatedMeResponse:
    """Return the authenticated company admin and company profile."""
    return get_company_admin_me(db, principal)


# ---------------------------------------------------------------------------
# Phase 3: Customer Authentication Endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/customer/access",
    response_model=CustomerAuthResponse,
    status_code=status.HTTP_200_OK,
    summary="Customer Portal Access via Unique Link Token",
    dependencies=[Depends(rate_limit("customer_access", "rate_limit_customer_access_max"))],
)
def customer_access_token_login(
    payload: CustomerAccessTokenRequest,
    db: Session = Depends(get_db),
) -> CustomerAuthResponse:
    """Authenticate a customer using their unique customer portal access token."""
    return authenticate_customer_by_access_token(db, payload)


@router.post(
    "/customer/login",
    response_model=CustomerAuthResponse,
    status_code=status.HTTP_200_OK,
    summary="Customer Portal Login via Email/Mobile & Secure Access Token",
    dependencies=[Depends(rate_limit("customer_login", "rate_limit_customer_login_max"))],
)
def customer_credential_login(
    payload: CustomerLoginRequest,
    db: Session = Depends(get_db),
) -> CustomerAuthResponse:
    """Authenticate a customer using email/phone and their access token or reference ID."""
    return login_customer(db, payload)


@router.get(
    "/customer/me",
    response_model=CustomerMeResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Authenticated Customer Profile",
)
def read_current_customer(
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> CustomerMeResponse:
    """Return the authenticated customer's profile and associated solar company."""
    return get_customer_me(db, principal)


@router.get(
    "/customer/verify",
    response_model=CustomerVerifyResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify Customer Authentication Session",
)
def verify_current_customer(
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> CustomerVerifyResponse:
    """Verify the caller's customer JWT and active association with their solar company."""
    return verify_customer_session(db, principal)
