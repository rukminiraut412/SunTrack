"""Service layer for payment requests, manual proof verification, refunds, receipts, and summaries (Module 7)."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Iterable, List, Optional

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.security import (
    AuthPrincipal,
    assert_company_ownership,
    assert_customer_ownership,
)
from app.models.company import Company
from app.models.customer import Customer
from app.models.operations import Project, Quotation
from app.models.payment import Payment, PaymentTransaction
from app.schemas.payment import (
    CustomerManualPaymentPayload,
    CustomerPaymentSummaryOut,
    PaymentApproveRequest,
    PaymentCreateRequest,
    PaymentOut,
    PaymentOverviewSummaryOut,
    PaymentReceiptOut,
    PaymentRefundRequest,
    PaymentRejectRequest,
    PaymentStatusUpdateRequest,
    PaymentTransactionOut,
)
from app.services.notification_service import record_notification
from app.services.storage_service import storage_service


def _effective_status(payment: Payment) -> str:
    if payment.status in {"Pending", "Partially Paid"} and payment.due_date:
        today_str = date.today().isoformat()
        if payment.due_date < today_str and payment.paid_amount < payment.amount:
            return "Overdue"
    return payment.status


def serialize_payment(payment: Payment) -> PaymentOut:
    remaining = round(max(0.0, float(payment.amount) - float(payment.paid_amount)), 2)
    txs = sorted(
        list(payment.transactions or []),
        key=lambda t: (t.created_at, t.id),
        reverse=True,
    )
    return PaymentOut(
        id=payment.id,
        company_id=payment.company_id,
        customer_id=payment.customer_id,
        customer_name=payment.customer.name if payment.customer else "Customer",
        customer_contact=payment.customer.contact if payment.customer else "",
        project_id=payment.project_id,
        project_name=payment.project.name if payment.project else None,
        quotation_id=payment.quotation_id,
        quotation_number=payment.quotation.quotation_number
        if payment.quotation
        else None,
        description=payment.description,
        installment_type=payment.installment_type,
        amount=float(payment.amount),
        paid_amount=float(payment.paid_amount),
        submitted_amount=float(payment.submitted_amount),
        remaining_amount=remaining,
        refunded_amount=float(payment.refunded_amount or 0.0),
        payment_mode=payment.payment_mode,
        payment_method=payment.payment_method,
        due_date=payment.due_date,
        status=payment.status,
        effective_status=_effective_status(payment),
        instructions=payment.instructions,
        transaction_ref=payment.transaction_ref,
        payment_date=payment.payment_date,
        proof_image_url=payment.proof_image_url,
        rejection_reason=payment.rejection_reason,
        internal_notes=payment.internal_notes,
        receipt_number=payment.receipt_number,
        refund_reason=payment.refund_reason,
        is_demo=bool(payment.is_demo),
        transactions=[PaymentTransactionOut.model_validate(tx) for tx in txs],
        created_at=payment.created_at,
        updated_at=payment.updated_at,
    )


def _get_owned_payment(
    db: Session,
    principal: AuthPrincipal,
    payment_id: str,
    *,
    customer_mode: bool = False,
) -> Payment:
    payment = db.scalar(
        select(Payment)
        .options(
            joinedload(Payment.company),
            joinedload(Payment.customer),
            joinedload(Payment.project),
            joinedload(Payment.quotation),
            joinedload(Payment.transactions),
        )
        .where(Payment.id == payment_id)
    )
    if payment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment record not found.",
        )
    if customer_mode:
        assert_customer_ownership(principal, payment.company_id, payment.customer_id)
    else:
        assert_company_ownership(principal, payment.company_id)
    return payment


def list_company_payments(
    db: Session,
    principal: AuthPrincipal,
    search: Optional[str] = None,
    status_filter: Optional[str] = None,
    customer_id: Optional[str] = None,
    project_id: Optional[str] = None,
    quotation_id: Optional[str] = None,
    sort_by: str = "newest",
) -> List[PaymentOut]:
    """List payment records belonging strictly to the authenticated company."""
    stmt = (
        select(Payment)
        .options(
            joinedload(Payment.customer),
            joinedload(Payment.project),
            joinedload(Payment.quotation),
            joinedload(Payment.transactions),
        )
        .where(Payment.company_id == principal.company_id)
        .order_by(Payment.created_at.desc(), Payment.id.desc())
    )
    rows = list(db.scalars(stmt).unique().all())

    clean_search = (search or "").strip().lower()
    clean_status = (status_filter or "").strip()

    items: List[PaymentOut] = []
    for row in rows:
        item = serialize_payment(row)
        if clean_status and clean_status.lower() != "all":
            if item.effective_status != clean_status and item.status != clean_status:
                continue
        if customer_id and item.customer_id != customer_id:
            continue
        if project_id and item.project_id != project_id:
            continue
        if quotation_id and item.quotation_id != quotation_id:
            continue
        if clean_search:
            haystack = " ".join(
                [
                    item.id,
                    item.customer_name,
                    item.description,
                    item.transaction_ref,
                    item.project_name or "",
                    item.quotation_number or "",
                    item.receipt_number or "",
                ]
            ).lower()
            if clean_search not in haystack:
                continue
        items.append(item)

    if sort_by == "dueAsc":
        items.sort(key=lambda x: x.due_date)
    elif sort_by == "amountDesc":
        items.sort(key=lambda x: x.amount, reverse=True)
    elif sort_by == "amountAsc":
        items.sort(key=lambda x: x.amount)

    return items


def get_company_payment_overview(
    db: Session,
    principal: AuthPrincipal,
) -> PaymentOverviewSummaryOut:
    """Compute company-wide financial overview counting ONLY approved/paid amounts."""
    payments = list(
        db.scalars(
            select(Payment).where(Payment.company_id == principal.company_id)
        ).all()
    )
    accepted_quotes = list(
        db.scalars(
            select(Quotation).where(
                Quotation.company_id == principal.company_id,
                Quotation.status == "Accepted",
            )
        ).all()
    )
    tx_count = (
        db.scalar(
            select(func.count(PaymentTransaction.id)).where(
                PaymentTransaction.company_id == principal.company_id
            )
        )
        or 0
    )

    total_project_value = round(sum(float(q.total_cost) for q in accepted_quotes), 2)
    total_received = 0.0
    pending_amt = 0.0
    overdue_amt = 0.0
    verif_pending_amt = 0.0
    refunded_amt = 0.0

    today_str = date.today().isoformat()
    for pay in payments:
        eff = _effective_status(pay)
        refunded_amt += float(pay.refunded_amount or 0.0)
        if float(pay.paid_amount) > 0:
            net_paid = max(0.0, float(pay.paid_amount) - float(pay.refunded_amount or 0.0))
            total_received += net_paid

        remaining = max(0.0, float(pay.amount) - float(pay.paid_amount))
        if eff == "Overdue":
            overdue_amt += remaining
            pending_amt += remaining
        elif eff in {"Pending", "Partially Paid"}:
            pending_amt += remaining
        elif eff == "Rejected":
            pending_amt += remaining
            if pay.due_date and pay.due_date < today_str and remaining > 0:
                overdue_amt += remaining
        elif eff == "Verification Pending":
            verif_pending_amt += float(pay.submitted_amount or remaining)
            pending_amt += remaining

    return PaymentOverviewSummaryOut(
        total_project_value=round(total_project_value, 2),
        total_amount_received=round(total_received, 2),
        pending_amount=round(pending_amt, 2),
        overdue_amount=round(overdue_amt, 2),
        verification_pending_amount=round(verif_pending_amt, 2),
        refunded_amount=round(refunded_amt, 2),
        total_requests=len(payments),
        total_transactions=int(tx_count),
    )


def create_payment_request(
    db: Session,
    principal: AuthPrincipal,
    payload: PaymentCreateRequest,
) -> PaymentOut:
    """Create a payment request / installment for a customer with balance validation."""
    customer = db.scalar(select(Customer).where(Customer.id == payload.customer_id))
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found.",
        )
    assert_company_ownership(principal, customer.company_id)

    project: Optional[Project] = None
    if payload.project_id and payload.project_id.strip():
        project = db.scalar(select(Project).where(Project.id == payload.project_id.strip()))
        if project is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found.",
            )
        assert_company_ownership(principal, project.company_id)
        if project.customer_id != customer.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Project belongs to a different customer.",
            )

    if (
        project is not None
        and project.quotation_id
        and payload.quotation_id
        and payload.quotation_id.strip()
        and payload.quotation_id.strip() != project.quotation_id
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Quotation does not match the selected project.",
        )

    quotation_id = (payload.quotation_id or "").strip() or (
        project.quotation_id if project else ""
    )
    quotation: Optional[Quotation] = None
    if quotation_id:
        quotation = db.scalar(select(Quotation).where(Quotation.id == quotation_id))
        if quotation is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Quotation not found.",
            )
        assert_company_ownership(principal, quotation.company_id)
        if quotation.customer_id != customer.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Quotation belongs to a different customer.",
            )

        existing_for_quote = list(
            db.scalars(
                select(Payment).where(
                    Payment.company_id == principal.company_id,
                    Payment.quotation_id == quotation.id,
                    Payment.status.not_in(["Refunded", "Failed"]),
                )
            ).all()
        )
        already_requested = sum(float(p.amount) for p in existing_for_quote)
        remaining_quote_cap = round(float(quotation.total_cost) - already_requested, 2)
        if payload.amount > remaining_quote_cap + 0.01:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Payment request ({payload.amount:.2f}) exceeds remaining quotation "
                    f"balance ({max(0.0, remaining_quote_cap):.2f})."
                ),
            )

    payment = Payment(
        id=f"PAY-{uuid.uuid4().hex[:10].upper()}",
        company_id=principal.company_id,
        customer_id=customer.id,
        project_id=project.id if project else None,
        quotation_id=quotation.id if quotation else None,
        description=payload.description,
        installment_type=payload.installment_type,
        amount=round(float(payload.amount), 2),
        paid_amount=0.0,
        submitted_amount=0.0,
        payment_mode=payload.payment_mode,
        payment_method="Pending Selection",
        due_date=payload.due_date,
        status="Pending",
        instructions=payload.instructions.strip(),
        is_demo=False,
    )

    record_notification(
        db,
        company_id=principal.company_id,
        customer_id=customer.id,
        audience="customer",
        category="Payment",
        title=f"Payment Request Created: {payment.description}",
        message=(
            f"A payment request of INR {payment.amount:,.2f} ({payment.installment_type}) "
            f"is due on {payment.due_date}."
        ),
        entity_type="payment",
        entity_id=payment.id,
    )

    try:
        db.add(payment)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create payment request.",
        ) from exc

    return serialize_payment(_get_owned_payment(db, principal, payment.id))


def get_company_payment_detail(
    db: Session,
    principal: AuthPrincipal,
    payment_id: str,
) -> PaymentOut:
    return serialize_payment(_get_owned_payment(db, principal, payment_id))


def _ensure_receipt_number(payment: Payment) -> str:
    if payment.receipt_number:
        return payment.receipt_number
    code = f"RCPT-{date.today().year}-{uuid.uuid4().hex[:8].upper()}"
    payment.receipt_number = code
    return code


def approve_company_payment(
    db: Session,
    principal: AuthPrincipal,
    payment_id: str,
    payload: PaymentApproveRequest,
) -> PaymentOut:
    """Verify & approve a submitted or cash/manual payment (updates paid_amount and generates receipt)."""
    payment = _get_owned_payment(db, principal, payment_id)
    if payment.status == "Refunded":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Refunded payments cannot be re-approved.",
        )

    remaining = round(max(0.0, float(payment.amount) - float(payment.paid_amount)), 2)
    if remaining <= 0 and payment.status == "Paid":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This payment installment is already fully paid.",
        )

    credit_amount = payload.approved_amount
    if credit_amount is None:
        credit_amount = (
            float(payment.submitted_amount)
            if float(payment.submitted_amount) > 0
            else remaining
        )
    credit_amount = round(float(credit_amount), 2)

    if credit_amount <= 0 or credit_amount > remaining + 0.01:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Approved amount must be between 0 and remaining balance ({remaining:.2f}).",
        )

    was_verif_pending = payment.status == "Verification Pending"
    payment.paid_amount = round(float(payment.paid_amount) + credit_amount, 2)
    payment.submitted_amount = 0.0
    payment.rejection_reason = ""
    if payload.payment_method:
        payment.payment_method = payload.payment_method.strip()
    elif payment.payment_method == "Pending Selection":
        payment.payment_method = "Manual"
    if payload.transaction_ref:
        payment.transaction_ref = payload.transaction_ref.strip()
    if payload.internal_notes:
        payment.internal_notes = payload.internal_notes.strip()
    if not was_verif_pending or not payment.payment_date:
        payment.payment_date = date.today().isoformat()

    if payment.paid_amount >= float(payment.amount) - 0.01:
        payment.paid_amount = float(payment.amount)
        payment.status = "Paid"
    else:
        payment.status = "Partially Paid"

    receipt_no = _ensure_receipt_number(payment)

    # Verify the active pending submission (newest first) and keep amount consistent
    pending_txs = sorted(
        [tx for tx in (payment.transactions or []) if tx.verification_status == "Verification Pending"],
        key=lambda t: (t.created_at, t.id),
        reverse=True,
    )
    if pending_txs:
        active_tx = pending_txs[0]
        active_tx.verification_status = "Verified"
        active_tx.amount = credit_amount
        active_tx.payment_method = payment.payment_method
        if payment.transaction_ref:
            active_tx.transaction_ref = payment.transaction_ref
        if payload.internal_notes:
            active_tx.notes = payload.internal_notes.strip()
        for stale_tx in pending_txs[1:]:
            stale_tx.verification_status = "Superseded"
    else:
        tx = PaymentTransaction(
            id=f"TXN-{uuid.uuid4().hex[:10].upper()}",
            company_id=payment.company_id,
            customer_id=payment.customer_id,
            payment_id=payment.id,
            amount=credit_amount,
            payment_date=payment.payment_date or date.today().isoformat(),
            payment_method=payment.payment_method,
            transaction_ref=payment.transaction_ref or f"ADM-{uuid.uuid4().hex[:6].upper()}",
            verification_status="Verified",
            is_demo=False,
            proof_image_url=payment.proof_image_url,
            notes=payload.internal_notes.strip(),
        )
        db.add(tx)

    record_notification(
        db,
        company_id=payment.company_id,
        customer_id=payment.customer_id,
        audience="customer",
        category="Payment",
        title=f"Payment Approved ({receipt_no})",
        message=(
            f"Your payment of INR {credit_amount:,.2f} for '{payment.description}' "
            f"has been verified. Receipt {receipt_no} is now available."
        ),
        entity_type="payment",
        entity_id=payment.id,
    )

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to approve payment.",
        ) from exc

    return serialize_payment(_get_owned_payment(db, principal, payment.id))


def reject_company_payment(
    db: Session,
    principal: AuthPrincipal,
    payment_id: str,
    payload: PaymentRejectRequest,
) -> PaymentOut:
    """Reject submitted payment proof with reason and notify customer."""
    payment = _get_owned_payment(db, principal, payment_id)
    if payment.status in {"Paid", "Refunded"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"'{payment.status}' installments cannot be rejected.",
        )
    if payment.status != "Verification Pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only verification-pending payment submissions can be rejected.",
        )

    payment.rejection_reason = payload.rejection_reason
    payment.submitted_amount = 0.0
    if payload.internal_notes:
        payment.internal_notes = payload.internal_notes.strip()
    payment.status = "Rejected" if payment.paid_amount <= 0 else "Partially Paid"

    for tx in (payment.transactions or []):
        if tx.verification_status == "Verification Pending":
            tx.verification_status = "Rejected"
            tx.rejection_reason = payload.rejection_reason

    record_notification(
        db,
        company_id=payment.company_id,
        customer_id=payment.customer_id,
        audience="customer",
        category="Payment",
        title=f"Payment Proof Rejected ({payment.id})",
        message=(
            f"Your payment submission for '{payment.description}' was rejected. "
            f"Reason: {payload.rejection_reason}"
        ),
        entity_type="payment",
        entity_id=payment.id,
    )

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to reject payment.",
        ) from exc

    return serialize_payment(_get_owned_payment(db, principal, payment.id))


def refund_company_payment(
    db: Session,
    principal: AuthPrincipal,
    payment_id: str,
    payload: PaymentRefundRequest,
) -> PaymentOut:
    """Record a refund against verified paid amounts."""
    payment = _get_owned_payment(db, principal, payment_id)
    refundable = round(
        max(0.0, float(payment.paid_amount) - float(payment.refunded_amount or 0.0)), 2
    )
    if refundable <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No verified paid balance is available to refund.",
        )
    if payload.refund_amount > refundable + 0.01:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Refund amount cannot exceed net paid balance ({refundable:.2f}).",
        )

    payment.refunded_amount = round(
        float(payment.refunded_amount or 0.0) + float(payload.refund_amount), 2
    )
    payment.refund_reason = payload.refund_reason
    if payment.refunded_amount >= float(payment.paid_amount) - 0.01:
        payment.status = "Refunded"

    tx = PaymentTransaction(
        id=f"TXN-{uuid.uuid4().hex[:10].upper()}",
        company_id=payment.company_id,
        customer_id=payment.customer_id,
        payment_id=payment.id,
        amount=-round(float(payload.refund_amount), 2),
        payment_date=date.today().isoformat(),
        payment_method=payment.payment_method or "Refund",
        transaction_ref=f"RFD-{uuid.uuid4().hex[:8].upper()}",
        verification_status="Refunded",
        is_demo=False,
        notes=payload.refund_reason,
    )
    db.add(tx)

    record_notification(
        db,
        company_id=payment.company_id,
        customer_id=payment.customer_id,
        audience="customer",
        category="Payment",
        title=f"Payment Refund Processed ({payment.id})",
        message=(
            f"A refund of INR {payload.refund_amount:,.2f} has been recorded for "
            f"'{payment.description}'. Reason: {payload.refund_reason}"
        ),
        entity_type="payment",
        entity_id=payment.id,
    )

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process refund.",
        ) from exc

    return serialize_payment(_get_owned_payment(db, principal, payment.id))


def update_company_payment_status(
    db: Session,
    principal: AuthPrincipal,
    payment_id: str,
    payload: PaymentStatusUpdateRequest,
) -> PaymentOut:
    """Update status/internal notes safely (e.g., marking Failed or Overdue)."""
    payment = _get_owned_payment(db, principal, payment_id)
    if payload.status == "Paid" and payment.paid_amount < payment.amount:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Use the approve endpoint to verify and settle paid amounts.",
        )
    if payload.status == "Refunded":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Use the refund endpoint to record payment refunds.",
        )
    if payload.status in {"Pending", "Failed"} and float(payment.paid_amount) > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot mark a payment with verified paid funds as Pending or Failed.",
        )
    payment.status = payload.status
    if payload.internal_notes is not None:
        payment.internal_notes = payload.internal_notes.strip()

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update payment status.",
        ) from exc

    return serialize_payment(_get_owned_payment(db, principal, payment.id))


def send_payment_due_reminder(
    db: Session,
    principal: AuthPrincipal,
    payment_id: str,
) -> dict[str, str]:
    """Send a due-date reminder notification to the customer."""
    payment = _get_owned_payment(db, principal, payment_id)
    remaining = max(0.0, float(payment.amount) - float(payment.paid_amount))
    if remaining <= 0 or payment.status in {"Paid", "Refunded"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot send reminder for a settled or refunded payment.",
        )

    record_notification(
        db,
        company_id=payment.company_id,
        customer_id=payment.customer_id,
        audience="customer",
        category="Payment",
        title=f"Payment Reminder: {payment.description}",
        message=(
            f"Reminder: INR {remaining:,.2f} is due on {payment.due_date} for "
            f"'{payment.description}'."
        ),
        entity_type="payment",
        entity_id=payment.id,
    )

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to send payment reminder.",
        ) from exc

    return {"message": "Payment reminder sent to customer.", "payment_id": payment.id}


# --- Customer-facing payment operations & receipts ---


def list_customer_payments(
    db: Session,
    principal: AuthPrincipal,
) -> List[PaymentOut]:
    stmt = (
        select(Payment)
        .options(
            joinedload(Payment.customer),
            joinedload(Payment.project),
            joinedload(Payment.quotation),
            joinedload(Payment.transactions),
        )
        .where(
            Payment.company_id == principal.company_id,
            Payment.customer_id == principal.customer_id,
        )
        .order_by(Payment.due_date.asc(), Payment.created_at.desc())
    )
    return [serialize_payment(p) for p in db.scalars(stmt).unique().all()]


def get_customer_payment_detail(
    db: Session,
    principal: AuthPrincipal,
    payment_id: str,
) -> PaymentOut:
    return serialize_payment(
        _get_owned_payment(db, principal, payment_id, customer_mode=True)
    )


def get_customer_payment_summary(
    db: Session,
    principal: AuthPrincipal,
) -> CustomerPaymentSummaryOut:
    payments = list(
        db.scalars(
            select(Payment).where(
                Payment.company_id == principal.company_id,
                Payment.customer_id == principal.customer_id,
            )
        ).all()
    )
    accepted_quotes = list(
        db.scalars(
            select(Quotation).where(
                Quotation.company_id == principal.company_id,
                Quotation.customer_id == principal.customer_id,
                Quotation.status == "Accepted",
            )
        ).all()
    )
    total_quote_amount = round(sum(float(q.total_cost) for q in accepted_quotes), 2)
    total_requested = round(
        sum(
            float(p.amount)
            for p in payments
            if p.status not in {"Refunded", "Failed"}
        ),
        2,
    )
    total_paid = round(
        sum(
            max(0.0, float(p.paid_amount) - float(p.refunded_amount or 0.0))
            for p in payments
        ),
        2,
    )
    base_total = total_quote_amount if total_quote_amount > 0 else total_requested
    remaining_balance = round(max(0.0, base_total - total_paid), 2)

    upcoming = sorted(
        [
            p
            for p in payments
            if p.status in {"Pending", "Partially Paid", "Overdue", "Rejected"}
            and p.paid_amount < p.amount
        ],
        key=lambda x: x.due_date,
    )
    next_due_date = upcoming[0].due_date if upcoming else None
    next_due_amount = (
        round(max(0.0, float(upcoming[0].amount) - float(upcoming[0].paid_amount)), 2)
        if upcoming
        else 0.0
    )

    if base_total <= 0 and not payments:
        overall = "No Payments Requested"
    elif remaining_balance <= 0 and total_paid > 0:
        overall = "Paid"
    elif any(_effective_status(p) == "Overdue" for p in payments):
        overall = "Overdue"
    elif any(p.status == "Verification Pending" for p in payments):
        overall = "Verification Pending"
    elif any(p.status == "Rejected" and p.paid_amount < p.amount for p in payments):
        overall = "Rejected"
    elif total_paid > 0:
        overall = "Partially Paid"
    else:
        overall = "Pending"

    return CustomerPaymentSummaryOut(
        total_quotation_amount=total_quote_amount,
        total_requested_amount=total_requested,
        total_paid=total_paid,
        remaining_balance=remaining_balance,
        next_payment_due_date=next_due_date,
        next_payment_amount=next_due_amount,
        overall_status=overall,
    )


async def submit_customer_manual_payment(
    db: Session,
    principal: AuthPrincipal,
    payment_id: str,
    payload: CustomerManualPaymentPayload,
    proof_files: Iterable[UploadFile] = (),
) -> PaymentOut:
    """Customer submits manual payment proof; awaits company admin verification."""
    payment = _get_owned_payment(db, principal, payment_id, customer_mode=True)
    if payment.status in {"Paid", "Refunded"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot submit payment for a '{payment.status}' record.",
        )
    if payment.status == "Verification Pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A manual payment submission is already awaiting verification.",
        )

    remaining = round(max(0.0, float(payment.amount) - float(payment.paid_amount)), 2)
    if payload.paid_amount > remaining + 0.01:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Submitted amount exceeds remaining installment balance ({remaining:.2f}).",
        )

    saved_urls = await storage_service.save_company_files(
        "payment_proofs",
        payment.company_id,
        proof_files,
        allow_pdf=True,
        max_files=1,
        db=db,
    )
    proof_url = saved_urls[0] if saved_urls else ""
    pay_date = (payload.payment_date or "").strip() or date.today().isoformat()
    tx_ref = payload.transaction_ref.strip()

    payment.submitted_amount = round(float(payload.paid_amount), 2)
    payment.payment_method = payload.payment_method
    if tx_ref:
        payment.transaction_ref = tx_ref
    payment.payment_date = pay_date
    payment.proof_image_url = proof_url
    payment.rejection_reason = ""
    payment.status = "Verification Pending"

    tx = PaymentTransaction(
        id=f"TXN-{uuid.uuid4().hex[:10].upper()}",
        company_id=payment.company_id,
        customer_id=payment.customer_id,
        payment_id=payment.id,
        amount=round(float(payload.paid_amount), 2),
        payment_date=pay_date,
        payment_method=payload.payment_method,
        transaction_ref=tx_ref,
        verification_status="Verification Pending",
        is_demo=False,
        proof_image_url=proof_url,
        notes=payload.notes.strip(),
    )

    cust_name = payment.customer.name if payment.customer else "Customer"
    record_notification(
        db,
        company_id=payment.company_id,
        customer_id=payment.customer_id,
        audience="company_admin",
        category="Payment",
        title=f"Payment Proof Submitted ({payment.id})",
        message=(
            f"{cust_name} submitted INR {payload.paid_amount:,.2f} via "
            f"{payload.payment_method} (Ref: {tx_ref or 'N/A'}) for verification."
        ),
        entity_type="payment",
        entity_id=payment.id,
    )

    try:
        db.add(tx)
        db.commit()
    except SQLAlchemyError as exc:
        storage_service.cleanup_failed_commit(db, saved_urls)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to submit manual payment proof.",
        ) from exc
    except Exception:
        storage_service.cleanup_failed_commit(db, saved_urls)
        db.rollback()
        raise

    return serialize_payment(
        _get_owned_payment(db, principal, payment.id, customer_mode=True)
    )


def build_payment_receipt(
    db: Session,
    principal: AuthPrincipal,
    payment_id: str,
    *,
    customer_mode: bool = False,
) -> PaymentReceiptOut:
    """Return structured printable receipt data for a verified payment."""
    payment = _get_owned_payment(
        db, principal, payment_id, customer_mode=customer_mode
    )
    if float(payment.paid_amount) <= 0 and not payment.receipt_number:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Receipt is only available once payment has been approved/paid.",
        )

    company: Optional[Company] = payment.company
    customer: Optional[Customer] = payment.customer
    remaining = round(max(0.0, float(payment.amount) - float(payment.paid_amount)), 2)

    return PaymentReceiptOut(
        receipt_number=payment.receipt_number or f"RCPT-{payment.id}",
        payment_id=payment.id,
        company_name=company.name if company else "SunTrack Solar Partner",
        company_email=company.email if company else "",
        company_contact=company.contact if company else "",
        company_address=company.address if company else "",
        customer_id=payment.customer_id,
        customer_name=customer.name if customer else "Customer",
        customer_email=customer.email if customer else "",
        customer_contact=customer.contact if customer else "",
        project_id=payment.project_id,
        project_name=payment.project.name if payment.project else None,
        quotation_id=payment.quotation_id,
        quotation_number=payment.quotation.quotation_number
        if payment.quotation
        else None,
        description=payment.description,
        payment_date=payment.payment_date or payment.updated_at.date().isoformat(),
        paid_amount=float(payment.paid_amount),
        total_installment_amount=float(payment.amount),
        remaining_balance=remaining,
        refunded_amount=float(payment.refunded_amount or 0.0),
        payment_method=payment.payment_method,
        transaction_ref=payment.transaction_ref,
        status=payment.status,
        is_demo=bool(payment.is_demo),
        generated_at=datetime.now(timezone.utc),
    )
