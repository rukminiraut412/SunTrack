"""Multi-company Razorpay order creation, checkout verification, and idempotent webhook handling."""

from __future__ import annotations

import json
import uuid
from datetime import date
from typing import Any, Dict, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.security import AuthPrincipal, assert_customer_ownership
from app.models.company import CompanyPaymentSettings
from app.models.payment import (
    Payment,
    PaymentTransaction,
    RazorpayOrder,
    RazorpayWebhookEvent,
)
from app.schemas.payment import (
    PaymentGatewayStatusOut,
    PaymentOut,
    RazorpayCheckoutVerifyRequest,
    RazorpayOrderOut,
    RazorpayWebhookAckOut,
)
from app.services.notification_service import record_notification
from app.services.payment_gateway import payment_gateway
from app.services.payment_service import serialize_payment


def get_company_gateway_status(
    db: Session,
    principal: AuthPrincipal,
) -> PaymentGatewayStatusOut:
    settings_row = db.scalar(
        select(CompanyPaymentSettings).where(
            CompanyPaymentSettings.company_id == principal.company_id
        )
    )
    state = payment_gateway.get_company_status(settings_row)
    return PaymentGatewayStatusOut(
        provider=state.provider,
        configured=state.configured,
        live_mode=state.live_mode,
        mode=state.mode,
        key_id=state.key_id,
        webhook_configured=state.webhook_configured,
        message=state.message,
    )


def _load_owned_payment_with_company(
    db: Session,
    principal: AuthPrincipal,
    payment_id: str,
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
    assert_customer_ownership(principal, payment.company_id, payment.customer_id)
    return payment


def create_customer_razorpay_order(
    db: Session,
    principal: AuthPrincipal,
    payment_id: str,
) -> RazorpayOrderOut:
    """Create a server-side Razorpay order using the recipient solar company's credentials."""
    payment = _load_owned_payment_with_company(db, principal, payment_id)

    settings_row = db.scalar(
        select(CompanyPaymentSettings).where(
            CompanyPaymentSettings.company_id == payment.company_id
        )
    )
    creds = payment_gateway.resolve_company_credentials(settings_row, require_enabled=True)

    if payment.status in {"Paid", "Refunded"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot initiate online payment for a '{payment.status}' record.",
        )

    remaining_inr = round(max(0.0, float(payment.amount) - float(payment.paid_amount)), 2)
    amount_paise = int(round(remaining_inr * 100))
    if amount_paise <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Remaining payment balance must be greater than zero.",
        )

    remote_order = payment_gateway.create_remote_order(
        creds,
        amount_paise=amount_paise,
        currency="INR",
        receipt=payment.id,
        notes={
            "company_id": payment.company_id,
            "customer_id": payment.customer_id,
            "payment_id": payment.id,
            "mode": creds.mode,
        },
    )
    rp_order_id = str(remote_order.get("id") or "").strip()
    if not rp_order_id:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Razorpay response did not include an order ID.",
        )
    if str(remote_order.get("currency") or "INR").upper() != "INR" or int(
        remote_order.get("amount", -1)
    ) != amount_paise:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Razorpay order amount or currency mismatch.",
        )

    order_row = RazorpayOrder(
        id=f"RZO-{uuid.uuid4().hex[:10].upper()}",
        company_id=payment.company_id,
        customer_id=payment.customer_id,
        payment_id=payment.id,
        razorpay_order_id=rp_order_id,
        amount_paise=amount_paise,
        currency="INR",
        mode=creds.mode,
        status=str(remote_order.get("status") or "created"),
        receipt=payment.id,
    )
    try:
        db.add(order_row)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist Razorpay order record.",
        ) from exc

    return RazorpayOrderOut(
        order_id=rp_order_id,
        key_id=creds.key_id,
        amount_paise=amount_paise,
        amount_inr=remaining_inr,
        currency="INR",
        mode=creds.mode,
        payment_id=payment.id,
        company_id=payment.company_id,
        company_name=payment.company.name if payment.company else "Solar Company",
        description=payment.description,
        customer_name=payment.customer.name if payment.customer else "",
        customer_email=payment.customer.email if payment.customer else "",
        customer_contact=payment.customer.contact if payment.customer else "",
    )


def _apply_verified_razorpay_capture(
    db: Session,
    *,
    order: RazorpayOrder,
    payment: Payment,
    razorpay_payment_id: str,
    captured_amount_paise: int,
    currency: str,
    gateway_method: str,
    source_label: str,
) -> bool:
    """Atomically settle a verified captured Razorpay payment.

    Returns True if balance was credited now, False if already settled (idempotent).
    Caller commits the surrounding transaction.
    """
    if currency.upper() != "INR":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported payment currency; expected INR.",
        )
    if captured_amount_paise != order.amount_paise:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Captured Razorpay amount does not match expected order amount.",
        )

    existing_tx = db.scalar(
        select(PaymentTransaction).where(
            PaymentTransaction.gateway_payment_id == razorpay_payment_id,
            PaymentTransaction.verification_status == "Verified",
        )
    )
    if existing_tx is not None:
        if order.status != "paid":
            order.status = "paid"
            order.razorpay_payment_id = razorpay_payment_id
        return False

    credit_inr = round(captured_amount_paise / 100.0, 2)
    today_iso = date.today().isoformat()
    receipt_no = payment.receipt_number or f"RCPT-{date.today().year}-{uuid.uuid4().hex[:8].upper()}"

    payment.paid_amount = round(float(payment.paid_amount) + credit_inr, 2)
    if payment.paid_amount >= float(payment.amount) - 0.01:
        payment.paid_amount = float(payment.amount)
        payment.status = "Paid"
    else:
        payment.status = "Partially Paid"

    payment.submitted_amount = 0.0
    payment.rejection_reason = ""
    payment.payment_mode = "Online"
    payment.payment_method = f"Razorpay ({gateway_method})" if gateway_method else "Razorpay"
    payment.transaction_ref = razorpay_payment_id
    payment.payment_date = today_iso
    payment.receipt_number = receipt_no
    payment.is_demo = False

    order.status = "paid"
    order.razorpay_payment_id = razorpay_payment_id

    tx = PaymentTransaction(
        id=f"TXN-{uuid.uuid4().hex[:10].upper()}",
        company_id=payment.company_id,
        customer_id=payment.customer_id,
        payment_id=payment.id,
        amount=credit_inr,
        payment_date=today_iso,
        payment_method=payment.payment_method,
        transaction_ref=razorpay_payment_id,
        verification_status="Verified",
        is_demo=False,
        gateway_order_id=order.razorpay_order_id,
        gateway_payment_id=razorpay_payment_id,
        notes=f"Verified via {source_label} ({order.mode} mode)",
    )
    db.add(tx)

    cust_name = payment.customer.name if payment.customer else "Customer"
    record_notification(
        db,
        company_id=payment.company_id,
        customer_id=payment.customer_id,
        audience="customer",
        category="Payment",
        title=f"Online Payment Successful ({receipt_no})",
        message=(
            f"Your Razorpay payment of INR {credit_inr:,.2f} for '{payment.description}' "
            f"is confirmed (Ref: {razorpay_payment_id})."
        ),
        entity_type="payment",
        entity_id=payment.id,
    )
    record_notification(
        db,
        company_id=payment.company_id,
        customer_id=payment.customer_id,
        audience="company_admin",
        category="Payment",
        title=f"Razorpay Payment Received ({payment.id})",
        message=(
            f"{cust_name} completed a verified Razorpay payment of INR {credit_inr:,.2f} "
            f"(Ref: {razorpay_payment_id})."
        ),
        entity_type="payment",
        entity_id=payment.id,
    )
    return True


def verify_customer_razorpay_payment(
    db: Session,
    principal: AuthPrincipal,
    payment_id: str,
    payload: RazorpayCheckoutVerifyRequest,
) -> PaymentOut:
    """Verify Razorpay signature AND server-side captured payment status before crediting."""
    payment = _load_owned_payment_with_company(db, principal, payment_id)

    order = db.scalar(
        select(RazorpayOrder).where(
            RazorpayOrder.razorpay_order_id == payload.razorpay_order_id
        )
    )
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Razorpay order not found.",
        )
    assert_customer_ownership(principal, order.company_id, order.customer_id)
    if order.payment_id != payment.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Razorpay order does not match this payment record.",
        )

    settings_row = db.scalar(
        select(CompanyPaymentSettings).where(
            CompanyPaymentSettings.company_id == payment.company_id
        )
    )
    creds = payment_gateway.resolve_company_credentials(
        settings_row, mode_override=order.mode, require_enabled=False
    )

    if not payment_gateway.verify_checkout_signature(
        creds.key_secret,
        payload.razorpay_order_id,
        payload.razorpay_payment_id,
        payload.razorpay_signature,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid Razorpay payment signature.",
        )

    # Do NOT rely on frontend callback alone: fetch authoritative status & amount from Razorpay API
    rp_payment = payment_gateway.fetch_remote_payment(
        creds, payload.razorpay_payment_id
    )
    if str(rp_payment.get("id") or "") != payload.razorpay_payment_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Razorpay payment ID mismatch.",
        )
    if str(rp_payment.get("order_id") or "") != payload.razorpay_order_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Razorpay payment does not belong to the expected order.",
        )

    rp_notes = rp_payment.get("notes") or {}
    if isinstance(rp_notes, dict):
        if rp_notes.get("company_id") and rp_notes.get("company_id") != payment.company_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Payment company reference mismatch.",
            )
        if rp_notes.get("customer_id") and rp_notes.get("customer_id") != payment.customer_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Payment customer reference mismatch.",
            )
        if rp_notes.get("payment_id") and rp_notes.get("payment_id") != payment.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Internal payment reference mismatch.",
            )

    rp_status = str(rp_payment.get("status") or "").lower()
    if rp_status != "captured":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Razorpay payment is not captured yet (status: {rp_status or 'unknown'}).",
        )

    try:
        _apply_verified_razorpay_capture(
            db,
            order=order,
            payment=payment,
            razorpay_payment_id=payload.razorpay_payment_id,
            captured_amount_paise=int(rp_payment.get("amount", 0)),
            currency=str(rp_payment.get("currency") or ""),
            gateway_method=str(rp_payment.get("method") or ""),
            source_label="Razorpay Checkout Verification",
        )
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError:
        db.rollback()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to record verified Razorpay payment.",
        ) from exc

    refreshed = _load_owned_payment_with_company(db, principal, payment.id)
    return serialize_payment(refreshed)


def process_razorpay_webhook(
    db: Session,
    *,
    raw_body: bytes,
    signature: str,
    event_id: Optional[str] = None,
    company_id_hint: Optional[str] = None,
) -> RazorpayWebhookAckOut:
    """Verify company webhook signature and handle payment events idempotently."""
    if not signature or not signature.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-Razorpay-Signature header.",
        )

    try:
        body_json = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid Razorpay webhook JSON payload.",
        ) from exc

    event_type = str(body_json.get("event") or "").strip()
    payload_obj: Dict[str, Any] = body_json.get("payload") or {}
    payment_entity: Dict[str, Any] = (payload_obj.get("payment") or {}).get("entity") or {}
    order_entity: Dict[str, Any] = (payload_obj.get("order") or {}).get("entity") or {}

    rp_order_id = str(
        payment_entity.get("order_id") or order_entity.get("id") or ""
    ).strip()
    rp_payment_id = str(payment_entity.get("id") or "").strip()

    order: Optional[RazorpayOrder] = None
    if rp_order_id:
        order = db.scalar(
            select(RazorpayOrder).where(RazorpayOrder.razorpay_order_id == rp_order_id)
        )

    target_company_id = company_id_hint or (order.company_id if order else None)
    if order is not None and company_id_hint and order.company_id != company_id_hint:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Webhook order does not belong to the target solar company.",
        )
    if not target_company_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Matching company order for Razorpay webhook was not found.",
        )

    settings_row = db.scalar(
        select(CompanyPaymentSettings).where(
            CompanyPaymentSettings.company_id == target_company_id
        )
    )
    mode = order.mode if order else None
    creds = payment_gateway.resolve_company_credentials(
        settings_row, mode_override=mode, require_enabled=False
    )
    if not payment_gateway.verify_webhook_signature(
        creds.webhook_secret, raw_body, signature
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Razorpay webhook signature.",
        )

    event_key = (event_id or "").strip() or (
        f"{event_type}:{rp_payment_id}:{rp_order_id}"
    )
    existing_event = db.scalar(
        select(RazorpayWebhookEvent).where(RazorpayWebhookEvent.event_key == event_key)
    )
    if existing_event is not None:
        return RazorpayWebhookAckOut(
            status="duplicate_ignored",
            event=event_type,
            payment_id=order.payment_id if order else None,
            razorpay_order_id=rp_order_id or None,
        )

    payment: Optional[Payment] = None
    if order is not None:
        payment = db.scalar(
            select(Payment)
            .options(joinedload(Payment.customer), joinedload(Payment.transactions))
            .where(Payment.id == order.payment_id)
        )

    if event_type in {"payment.captured", "order.paid"}:
        if order is None or payment is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order or internal payment record not found for captured webhook.",
            )
        if not rp_payment_id and event_type == "order.paid":
            rp_payment_id = f"order_paid_{rp_order_id}"

        captured_paise = int(
            payment_entity.get("amount") or order_entity.get("amount_paid") or 0
        )
        currency = str(
            payment_entity.get("currency") or order_entity.get("currency") or ""
        )
        _apply_verified_razorpay_capture(
            db,
            order=order,
            payment=payment,
            razorpay_payment_id=rp_payment_id,
            captured_amount_paise=captured_paise,
            currency=currency,
            gateway_method=str(payment_entity.get("method") or ""),
            source_label=f"Razorpay Webhook ({event_type})",
        )
        ack_status = "processed"
    elif event_type == "payment.failed":
        if order is not None and payment is not None:
            if order.status != "paid":
                order.status = "failed"
            if float(payment.paid_amount) <= 0:
                payment.status = "Failed"
            fail_reason = str(
                payment_entity.get("error_description")
                or payment_entity.get("error_reason")
                or "Gateway payment failed."
            )
            tx = PaymentTransaction(
                id=f"TXN-{uuid.uuid4().hex[:10].upper()}",
                company_id=payment.company_id,
                customer_id=payment.customer_id,
                payment_id=payment.id,
                amount=round(
                    int(payment_entity.get("amount") or order.amount_paise) / 100.0, 2
                ),
                payment_date=date.today().isoformat(),
                payment_method=f"Razorpay ({payment_entity.get('method') or 'Online'})",
                transaction_ref=rp_payment_id or rp_order_id,
                verification_status="Failed",
                is_demo=False,
                gateway_order_id=order.razorpay_order_id,
                gateway_payment_id=rp_payment_id,
                notes=fail_reason,
            )
            db.add(tx)
            record_notification(
                db,
                company_id=payment.company_id,
                customer_id=payment.customer_id,
                audience="customer",
                category="Payment",
                title=f"Online Payment Failed ({payment.id})",
                message=f"Payment attempt failed: {fail_reason}",
                entity_type="payment",
                entity_id=payment.id,
            )
        ack_status = "processed"
    else:
        ack_status = "ignored"

    webhook_row = RazorpayWebhookEvent(
        id=f"WHK-{uuid.uuid4().hex[:10].upper()}",
        company_id=target_company_id,
        event_key=event_key,
        event_type=event_type,
        razorpay_order_id=rp_order_id,
        razorpay_payment_id=rp_payment_id,
        processed=True,
        payload_summary={
            "event": event_type,
            "order_id": rp_order_id,
            "payment_id": rp_payment_id,
            "status": ack_status,
        },
    )
    try:
        db.add(webhook_row)
        db.commit()
    except IntegrityError:
        db.rollback()
        return RazorpayWebhookAckOut(
            status="duplicate_ignored",
            event=event_type,
            payment_id=order.payment_id if order else None,
            razorpay_order_id=rp_order_id or None,
        )
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist Razorpay webhook event.",
        ) from exc

    return RazorpayWebhookAckOut(
        status=ack_status,
        event=event_type,
        payment_id=payment.id if payment else None,
        razorpay_order_id=rp_order_id or None,
    )
