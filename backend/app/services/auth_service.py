import secrets
import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.security import (
    AuthPrincipal,
    UserRole,
    assert_company_ownership,
    assert_customer_ownership,
    create_access_token,
    hash_password,
    verify_password,
)
from app.models.company import Company, CompanyPaymentSettings, CompanyUser
from app.models.customer import Customer
from app.schemas.auth import (
    AuthenticatedMeResponse,
    CompanyAdminProfileOut,
    CompanyAuthResponse,
    CompanyLoginRequest,
    CompanyPublicOut,
    CompanyRegisterRequest,
    CustomerAccessTokenRequest,
    CustomerAuthResponse,
    CustomerLoginRequest,
    CustomerMeResponse,
    CustomerProfileOut,
    CustomerVerifyResponse,
)


def _derive_location(payload: CompanyRegisterRequest) -> str:
    if payload.location:
        return payload.location
    parts = [p.strip() for p in payload.business_address.split(",") if p.strip()]
    if len(parts) >= 2:
        return parts[-2][:120]
    return parts[-1][:120] if parts else "India"


def _build_auth_response(company: Company, admin_user: CompanyUser) -> CompanyAuthResponse:
    token = create_access_token(
        subject=admin_user.id,
        role=UserRole.COMPANY_ADMIN,
        company_id=company.id,
        email=admin_user.email,
    )
    return CompanyAuthResponse(
        access_token=token,
        token_type="bearer",
        role=UserRole.COMPANY_ADMIN,
        company_id=company.id,
        user=CompanyAdminProfileOut.model_validate(admin_user),
        company=CompanyPublicOut.model_validate(company),
    )


def register_company(db: Session, payload: CompanyRegisterRequest) -> CompanyAuthResponse:
    """Register a new solar company and its primary admin in one atomic transaction."""
    normalized_email = payload.email.strip().lower()

    existing_company = db.scalar(
        select(Company.id).where(func.lower(Company.email) == normalized_email)
    )
    existing_user = db.scalar(
        select(CompanyUser.id).where(func.lower(CompanyUser.email) == normalized_email)
    )
    if existing_company or existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A company or administrator with this email is already registered.",
        )

    company_id = f"comp-{uuid.uuid4().hex[:12]}"
    admin_user_id = f"usr-{uuid.uuid4().hex[:12]}"
    payment_settings_id = f"cps-{uuid.uuid4().hex[:12]}"

    city = _derive_location(payload)
    services = (
        [s.strip() for s in payload.services if s and s.strip()]
        if payload.services
        else ["Residential", "Commercial"]
    )
    short_desc = (
        payload.short_description.strip()
        or f"Solar rooftop EPC and installation services in {city}."
    )

    try:
        password_hash = hash_password(payload.password)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    company = Company(
        id=company_id,
        name=payload.company_name,
        location=city,
        email=normalized_email,
        contact=payload.phone_number,
        address=payload.business_address,
        short_description=short_desc,
        about=short_desc,
        services=services,
        installation_types=[f"{s} Solar Systems" for s in services],
        logo_url=None,
    )

    admin_user = CompanyUser(
        id=admin_user_id,
        company_id=company_id,
        name=payload.owner_name,
        email=normalized_email,
        contact=payload.phone_number,
        role="Company Owner",
        password_hash=password_hash,
        is_active=True,
    )

    default_payment_settings = CompanyPaymentSettings(
        id=payment_settings_id,
        company_id=company_id,
        upi_id="",
        account_holder_name=payload.company_name,
        bank_name="",
        account_number="",
        ifsc_code="",
        instructions="Please mention your Payment ID or Quotation ID in transfer remarks.",
    )

    try:
        db.add(company)
        db.add(admin_user)
        db.add(default_payment_settings)
        db.commit()
        db.refresh(company)
        db.refresh(admin_user)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A company or administrator with this email is already registered.",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to complete company registration right now.",
        ) from exc

    return _build_auth_response(company, admin_user)


def login_company_admin(db: Session, payload: CompanyLoginRequest) -> CompanyAuthResponse:
    """Authenticate a company admin by email and password and return a JWT."""
    normalized_email = payload.email.strip().lower()

    admin_user = db.scalar(
        select(CompanyUser).where(func.lower(CompanyUser.email) == normalized_email)
    )
    if admin_user is None or not verify_password(
        payload.password, admin_user.password_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not admin_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This administrator account is inactive.",
        )

    company = db.scalar(
        select(Company).where(Company.id == admin_user.company_id)
    )
    if company is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Associated solar company record was not found.",
        )
    if not company.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This solar company account is inactive.",
        )

    return _build_auth_response(company, admin_user)


def get_company_admin_me(
    db: Session,
    principal: AuthPrincipal,
) -> AuthenticatedMeResponse:
    """Return the authenticated company admin's profile after enforcing ownership."""
    admin_user = db.scalar(
        select(CompanyUser).where(CompanyUser.id == principal.subject)
    )
    if admin_user is None or not admin_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated administrator account not found or inactive.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Enforce strict company ownership between JWT claim and persisted admin record
    assert_company_ownership(principal, admin_user.company_id)

    company = db.scalar(
        select(Company).where(Company.id == admin_user.company_id)
    )
    if company is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Associated solar company record was not found.",
        )
    if not company.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This solar company account is inactive.",
        )

    return AuthenticatedMeResponse(
        role=principal.role,
        company_id=company.id,
        user=CompanyAdminProfileOut.model_validate(admin_user),
        company=CompanyPublicOut.model_validate(company),
    )


# ---------------------------------------------------------------------------
# Phase 3: Customer Authentication Service
# ---------------------------------------------------------------------------


def _build_customer_auth_response(
    company: Company,
    customer: Customer,
) -> CustomerAuthResponse:
    token = create_access_token(
        subject=customer.id,
        role=UserRole.CUSTOMER,
        company_id=company.id,
        customer_id=customer.id,
        email=customer.email,
    )
    return CustomerAuthResponse(
        access_token=token,
        token_type="bearer",
        role=UserRole.CUSTOMER,
        company_id=company.id,
        customer_id=customer.id,
        customer=CustomerProfileOut.model_validate(customer),
        company=CompanyPublicOut.model_validate(company),
    )


def _digits_only(value: str) -> str:
    return "".join(ch for ch in (value or "") if ch.isdigit())


def _customer_matches_access_code(
    customer: Customer,
    access_code: str,
) -> bool:
    """Verify the customer's high-entropy portal access token using constant-time comparison."""
    clean_code = access_code.strip()
    stored_token = (customer.access_token or "").strip()
    if not clean_code or not stored_token:
        return False
    return secrets.compare_digest(stored_token, clean_code)


def authenticate_customer_by_access_token(
    db: Session,
    payload: CustomerAccessTokenRequest,
) -> CustomerAuthResponse:
    """Authenticate a customer using their unique /customer-access/:accessToken value."""
    clean_token = payload.access_token.strip()
    customer = db.scalar(
        select(Customer).where(Customer.access_token == clean_token)
    )
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired customer access link.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not customer.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This customer account is inactive.",
        )

    company = db.scalar(select(Company).where(Company.id == customer.company_id))
    if company is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Associated solar company record was not found.",
        )
    if not company.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Associated solar company account is inactive.",
        )

    return _build_customer_auth_response(company, customer)


def login_customer(
    db: Session,
    payload: CustomerLoginRequest,
) -> CustomerAuthResponse:
    """Authenticate a customer via email or mobile number and secure portal access token."""
    clean_identifier = payload.identifier.strip().lower()
    identifier_digits = _digits_only(clean_identifier)

    stmt = select(Customer)
    if payload.company_id:
        stmt = stmt.where(Customer.company_id == payload.company_id)

    candidates = list(db.scalars(stmt).all())
    matched_customers: list[Customer] = []

    for cust in candidates:
        email_match = cust.email.strip().lower() == clean_identifier
        cust_digits = _digits_only(cust.contact)
        phone_match = (
            len(identifier_digits) >= 10
            and len(cust_digits) >= 10
            and cust_digits[-10:] == identifier_digits[-10:]
        )
        if not email_match and not phone_match:
            continue

        if _customer_matches_access_code(cust, payload.access_code):
            matched_customers.append(cust)

    if not matched_customers:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid customer email/mobile or access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if len(matched_customers) > 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Multiple company records matched; please specify company_id or use your unique access link.",
        )

    customer = matched_customers[0]
    if not customer.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This customer account is inactive.",
        )

    company = db.scalar(select(Company).where(Company.id == customer.company_id))
    if company is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Associated solar company record was not found.",
        )
    if not company.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Associated solar company account is inactive.",
        )

    return _build_customer_auth_response(company, customer)


def _resolve_authenticated_customer(
    db: Session,
    principal: AuthPrincipal,
) -> tuple[Company, Customer]:
    if not principal.customer_id or principal.subject != principal.customer_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: customer identity claim mismatch.",
        )

    customer = db.scalar(
        select(Customer).where(
            Customer.id == principal.customer_id,
            Customer.company_id == principal.company_id,
        )
    )
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated customer record not found.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not customer.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This customer account is inactive.",
        )

    assert_customer_ownership(principal, customer.company_id, customer.id)

    company = db.scalar(select(Company).where(Company.id == customer.company_id))
    if company is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Associated solar company record was not found.",
        )
    if not company.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Associated solar company account is inactive.",
        )

    return company, customer


def get_customer_me(
    db: Session,
    principal: AuthPrincipal,
) -> CustomerMeResponse:
    """Return the authenticated customer's profile and associated solar company."""
    company, customer = _resolve_authenticated_customer(db, principal)
    return CustomerMeResponse(
        role=principal.role,
        company_id=company.id,
        customer_id=customer.id,
        customer=CustomerProfileOut.model_validate(customer),
        company=CompanyPublicOut.model_validate(company),
    )


def verify_customer_session(
    db: Session,
    principal: AuthPrincipal,
) -> CustomerVerifyResponse:
    """Verify that the customer JWT is valid and bound to an existing customer and company."""
    company, customer = _resolve_authenticated_customer(db, principal)
    return CustomerVerifyResponse(
        authenticated=True,
        role=principal.role,
        company_id=company.id,
        customer_id=customer.id,
        email=customer.email,
    )
