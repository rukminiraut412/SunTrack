"""Razorpay webhook ingestion routes with signature and idempotency verification."""

from typing import Optional

from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.payment import RazorpayWebhookAckOut
from app.services.razorpay_service import process_razorpay_webhook

router = APIRouter(prefix="/api/webhooks", tags=["Webhooks"])


@router.post("/razorpay", response_model=RazorpayWebhookAckOut)
async def razorpay_global_webhook(
    request: Request,
    x_razorpay_signature: Optional[str] = Header(default=None),
    x_razorpay_event_id: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> RazorpayWebhookAckOut:
    """Process Razorpay webhook verified against the order's recipient company secret."""
    raw_body = await request.body()
    return process_razorpay_webhook(
        db,
        raw_body=raw_body,
        signature=x_razorpay_signature or "",
        event_id=x_razorpay_event_id,
    )


@router.post("/razorpay/{company_id}", response_model=RazorpayWebhookAckOut)
async def razorpay_company_webhook(
    company_id: str,
    request: Request,
    x_razorpay_signature: Optional[str] = Header(default=None),
    x_razorpay_event_id: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> RazorpayWebhookAckOut:
    """Process Razorpay webhook scoped explicitly to one solar company."""
    raw_body = await request.body()
    return process_razorpay_webhook(
        db,
        raw_body=raw_body,
        signature=x_razorpay_signature or "",
        event_id=x_razorpay_event_id,
        company_id_hint=company_id,
    )
