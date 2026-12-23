"""Company Admin payment management, verification, refund, receipt, and gateway status routes (Module 7)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.security import AuthPrincipal, require_company_admin
from app.database.connection import get_db
from app.schemas.payment import (
    PaymentApproveRequest,
    PaymentCreateRequest,
    PaymentGatewayStatusOut,
    PaymentOut,
    PaymentOverviewSummaryOut,
    PaymentReceiptOut,
    PaymentRefundRequest,
    PaymentRejectRequest,
    PaymentStatusUpdateRequest,
)
from app.services.payment_service import (
    approve_company_payment,
    build_payment_receipt,
    create_payment_request,
    get_company_payment_detail,
    get_company_payment_overview,
    list_company_payments,
    refund_company_payment,
    reject_company_payment,
    send_payment_due_reminder,
    update_company_payment_status,
)
from app.services.razorpay_service import get_company_gateway_status

router = APIRouter(prefix="/api/company/payments", tags=["Company Payments"])


@router.get("/overview", response_model=PaymentOverviewSummaryOut)
def get_payments_overview(
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> PaymentOverviewSummaryOut:
    """Return company-wide payment metrics counting verified received funds only."""
    return get_company_payment_overview(db, principal=principal)


@router.get("/gateway/status", response_model=PaymentGatewayStatusOut)
def get_gateway_status(
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> PaymentGatewayStatusOut:
    """Report company-specific Razorpay configuration status without exposing secrets."""
    return get_company_gateway_status(db, principal=principal)


@router.get("", response_model=List[PaymentOut])
def get_payments(
    search: Optional[str] = Query(default=None, max_length=120),
    status_filter: Optional[str] = Query(default=None, alias="status", max_length=40),
    customer_id: Optional[str] = Query(default=None, max_length=64),
    project_id: Optional[str] = Query(default=None, max_length=64),
    quotation_id: Optional[str] = Query(default=None, max_length=64),
    sort_by: str = Query(default="newest", pattern="^(newest|dueAsc|amountDesc|amountAsc)$"),
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> List[PaymentOut]:
    """List company payments with search, filtering, and sorting."""
    return list_company_payments(
        db,
        principal=principal,
        search=search,
        status_filter=status_filter,
        customer_id=customer_id,
        project_id=project_id,
        quotation_id=quotation_id,
        sort_by=sort_by,
    )


@router.post("", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def post_payment_request(
    payload: PaymentCreateRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> PaymentOut:
    """Create a payment request / installment for a customer."""
    return create_payment_request(db, principal=principal, payload=payload)


@router.get("/{payment_id}", response_model=PaymentOut)
def get_payment_detail(
    payment_id: str,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> PaymentOut:
    """Retrieve a single company payment record and transaction history."""
    return get_company_payment_detail(db, principal=principal, payment_id=payment_id)


@router.patch("/{payment_id}/approve", response_model=PaymentOut)
def patch_approve_payment(
    payment_id: str,
    payload: PaymentApproveRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> PaymentOut:
    """Approve a manual payment proof or record a verified partial/full payment."""
    return approve_company_payment(
        db, principal=principal, payment_id=payment_id, payload=payload
    )


@router.patch("/{payment_id}/reject", response_model=PaymentOut)
def patch_reject_payment(
    payment_id: str,
    payload: PaymentRejectRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> PaymentOut:
    """Reject submitted payment proof with reason."""
    return reject_company_payment(
        db, principal=principal, payment_id=payment_id, payload=payload
    )


@router.patch("/{payment_id}/refund", response_model=PaymentOut)
def patch_refund_payment(
    payment_id: str,
    payload: PaymentRefundRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> PaymentOut:
    """Record a refund against previously approved payment funds."""
    return refund_company_payment(
        db, principal=principal, payment_id=payment_id, payload=payload
    )


@router.patch("/{payment_id}/status", response_model=PaymentOut)
def patch_payment_status(
    payment_id: str,
    payload: PaymentStatusUpdateRequest,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> PaymentOut:
    """Update payment status or internal notes."""
    return update_company_payment_status(
        db, principal=principal, payment_id=payment_id, payload=payload
    )


@router.post("/{payment_id}/remind")
def post_payment_reminder(
    payment_id: str,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Send a payment due reminder notification to the customer."""
    return send_payment_due_reminder(db, principal=principal, payment_id=payment_id)


@router.get("/{payment_id}/receipt", response_model=PaymentReceiptOut)
def get_company_payment_receipt(
    payment_id: str,
    principal: AuthPrincipal = Depends(require_company_admin),
    db: Session = Depends(get_db),
) -> PaymentReceiptOut:
    """Generate structured printable receipt for a verified payment."""
    return build_payment_receipt(
        db, principal=principal, payment_id=payment_id, customer_mode=False
    )
