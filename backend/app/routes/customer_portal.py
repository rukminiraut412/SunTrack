"""Customer Portal APIs (expanded incrementally across Modules 4, 6, 7, 8, and 10)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.security import AuthPrincipal, require_customer
from app.database.connection import get_db
from app.schemas.customer_portal import (
    CustomerContactMessageRequest,
    CustomerEnquiryOut,
    CustomerPortalOverviewOut,
    CustomerPortalProfileResponse,
)
from app.schemas.notification import NotificationOut, NotificationUnreadCountOut
from app.schemas.payment import (
    CustomerManualPaymentPayload,
    CustomerPaymentSummaryOut,
    PaymentGatewayStatusOut,
    PaymentOut,
    PaymentReceiptOut,
    RazorpayCheckoutVerifyRequest,
    RazorpayOrderOut,
)
from app.schemas.project import ProjectOut
from app.schemas.project_update import ProjectUpdateOut
from app.schemas.quotation import QuotationCustomerResponseRequest, QuotationOut
from app.schemas.settings import CompanyPaymentSettingsOut
from app.schemas.site_visit import SiteVisitOut
from app.services.customer_portal_service import (
    get_customer_enquiry_detail,
    get_customer_payment_instructions,
    get_customer_portal_overview,
    get_customer_portal_profile,
    get_customer_project_detail,
    get_customer_site_visit_detail,
    list_customer_enquiries,
    list_customer_projects,
    list_customer_site_visits,
    send_customer_contact_message,
)
from app.services.notification_service import (
    get_customer_unread_count,
    list_customer_notifications,
    mark_all_customer_notifications_read,
    mark_customer_notification_read,
)
from app.services.payment_service import (
    build_payment_receipt,
    get_customer_payment_detail,
    get_customer_payment_summary,
    list_customer_payments,
    submit_customer_manual_payment,
)
from app.services.project_update_service import list_customer_project_updates
from app.services.quotation_service import (
    get_customer_quotation_detail,
    list_customer_quotations,
    respond_to_customer_quotation,
)
from app.services.razorpay_service import (
    create_customer_razorpay_order,
    get_company_gateway_status,
    verify_customer_razorpay_payment,
)

router = APIRouter(prefix="/api/customer", tags=["Customer Portal"])


@router.get("/overview", response_model=CustomerPortalOverviewOut)
def get_my_overview(
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> CustomerPortalOverviewOut:
    """Return customer dashboard overview scoped strictly to the authenticated customer."""
    return get_customer_portal_overview(db, principal=principal)


@router.get("/profile", response_model=CustomerPortalProfileResponse)
def get_my_profile(
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> CustomerPortalProfileResponse:
    """Return customer profile and selected solar company contact details."""
    return get_customer_portal_profile(db, principal=principal)


@router.post("/contact-message")
def post_contact_company(
    payload: CustomerContactMessageRequest,
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Send a contact message to the selected solar company admin."""
    return send_customer_contact_message(db, principal=principal, payload=payload)


@router.get("/enquiries", response_model=List[CustomerEnquiryOut])
def get_my_enquiries(
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> List[CustomerEnquiryOut]:
    """List enquiries submitted by the authenticated customer."""
    return list_customer_enquiries(db, principal=principal)


@router.get("/enquiries/{enquiry_id}", response_model=CustomerEnquiryOut)
def get_my_enquiry_detail(
    enquiry_id: str,
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> CustomerEnquiryOut:
    """Retrieve details of a specific customer-owned enquiry."""
    return get_customer_enquiry_detail(
        db, principal=principal, enquiry_id=enquiry_id
    )


@router.get("/site-visits", response_model=List[SiteVisitOut])
def get_my_site_visits(
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> List[SiteVisitOut]:
    """List site visits belonging strictly to the authenticated customer."""
    return list_customer_site_visits(db, principal=principal)


@router.get("/site-visits/{visit_id}", response_model=SiteVisitOut)
def get_my_site_visit_detail(
    visit_id: str,
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> SiteVisitOut:
    """Retrieve a single customer-owned site visit."""
    return get_customer_site_visit_detail(db, principal=principal, visit_id=visit_id)


@router.get("/projects", response_model=List[ProjectOut])
def get_my_projects(
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> List[ProjectOut]:
    """List solar installation projects belonging to the authenticated customer."""
    return list_customer_projects(db, principal=principal)


@router.get("/projects/{project_id}", response_model=ProjectOut)
def get_my_project_detail(
    project_id: str,
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> ProjectOut:
    """Retrieve a single customer-owned installation project."""
    return get_customer_project_detail(db, principal=principal, project_id=project_id)


@router.get("/payment-instructions", response_model=CompanyPaymentSettingsOut)
def get_my_payment_instructions(
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> CompanyPaymentSettingsOut:
    """Retrieve the selected solar company's UPI and bank payment instructions."""
    return get_customer_payment_instructions(db, principal=principal)


@router.get("/quotations", response_model=List[QuotationOut])
def get_my_quotations(
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> List[QuotationOut]:
    """List quotations sent to the authenticated customer."""
    return list_customer_quotations(db, principal=principal)


@router.get("/quotations/{quotation_id}", response_model=QuotationOut)
def get_my_quotation_detail(
    quotation_id: str,
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> QuotationOut:
    """View a single quotation belonging to the authenticated customer."""
    return get_customer_quotation_detail(db, principal=principal, quotation_id=quotation_id)


@router.post("/quotations/{quotation_id}/respond", response_model=QuotationOut)
def post_respond_to_quotation(
    quotation_id: str,
    payload: QuotationCustomerResponseRequest,
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> QuotationOut:
    """Accept or reject a Sent quotation belonging to the authenticated customer."""
    return respond_to_customer_quotation(
        db, principal=principal, quotation_id=quotation_id, payload=payload
    )


@router.get("/projects/{project_id}/updates", response_model=List[ProjectUpdateOut])
def get_my_project_updates(
    project_id: str,
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> List[ProjectUpdateOut]:
    """List progress updates belonging to the authenticated customer's project."""
    return list_customer_project_updates(db, principal=principal, project_id=project_id)


@router.get("/payments/gateway/status", response_model=PaymentGatewayStatusOut)
def get_my_payment_gateway_status(
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> PaymentGatewayStatusOut:
    """Return recipient solar company's Razorpay availability (public key_id/mode only, never secrets)."""
    return get_company_gateway_status(db, principal=principal)


@router.get("/payments/summary", response_model=CustomerPaymentSummaryOut)
def get_my_payments_summary(
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> CustomerPaymentSummaryOut:
    """Return payment totals and next due date for the authenticated customer."""
    return get_customer_payment_summary(db, principal=principal)


@router.get("/payments", response_model=List[PaymentOut])
def get_my_payments(
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> List[PaymentOut]:
    """List installments and payment history belonging strictly to the customer."""
    return list_customer_payments(db, principal=principal)


@router.get("/payments/{payment_id}", response_model=PaymentOut)
def get_my_payment_detail(
    payment_id: str,
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> PaymentOut:
    """Retrieve a single payment record owned by the customer."""
    return get_customer_payment_detail(db, principal=principal, payment_id=payment_id)


@router.post("/payments/{payment_id}/submit-proof", response_model=PaymentOut)
async def post_submit_manual_payment(
    payment_id: str,
    paid_amount: float = Form(...),
    payment_method: str = Form(...),
    transaction_ref: str = Form(default=""),
    payment_date: Optional[str] = Form(default=None),
    notes: str = Form(default=""),
    proof: List[UploadFile] = File(default=[]),
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> PaymentOut:
    """Submit manual UPI/Bank/Cash payment details + optional proof file for admin verification."""
    try:
        payload = CustomerManualPaymentPayload(
            paid_amount=paid_amount,
            payment_method=payment_method,
            transaction_ref=transaction_ref,
            payment_date=payment_date,
            notes=notes,
        )
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc

    return await submit_customer_manual_payment(
        db,
        principal=principal,
        payment_id=payment_id,
        payload=payload,
        proof_files=proof,
    )


@router.post("/payments/{payment_id}/gateway-order", response_model=RazorpayOrderOut)
@router.post("/payments/{payment_id}/razorpay/order", response_model=RazorpayOrderOut)
def post_create_razorpay_order(
    payment_id: str,
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> RazorpayOrderOut:
    """Create a server-side Razorpay order using the recipient solar company's credentials."""
    return create_customer_razorpay_order(db, principal=principal, payment_id=payment_id)


@router.post("/payments/{payment_id}/razorpay/verify", response_model=PaymentOut)
def post_verify_razorpay_payment(
    payment_id: str,
    payload: RazorpayCheckoutVerifyRequest,
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> PaymentOut:
    """Verify Razorpay signature and captured status server-side before crediting payment."""
    return verify_customer_razorpay_payment(
        db,
        principal=principal,
        payment_id=payment_id,
        payload=payload,
    )


@router.get("/payments/{payment_id}/receipt", response_model=PaymentReceiptOut)
def get_my_payment_receipt(
    payment_id: str,
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> PaymentReceiptOut:
    """Retrieve printable receipt for a verified customer payment."""
    return build_payment_receipt(
        db, principal=principal, payment_id=payment_id, customer_mode=True
    )


@router.get("/notifications", response_model=List[NotificationOut])
def get_my_notifications(
    unread_only: bool = Query(default=False),
    category: Optional[str] = Query(default=None, max_length=64),
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> List[NotificationOut]:
    """List customer portal notifications belonging strictly to the customer."""
    return list_customer_notifications(
        db, principal=principal, unread_only=unread_only, category=category
    )


@router.get("/notifications/unread-count", response_model=NotificationUnreadCountOut)
def get_my_unread_count(
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> NotificationUnreadCountOut:
    """Count unread customer notifications."""
    return get_customer_unread_count(db, principal=principal)


@router.patch("/notifications/read-all")
def patch_my_notifications_read_all(
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> dict[str, int | str]:
    """Mark all notifications for the authenticated customer as read."""
    return mark_all_customer_notifications_read(db, principal=principal)


@router.patch("/notifications/{notification_id}/read", response_model=NotificationOut)
def patch_my_notification_read(
    notification_id: str,
    principal: AuthPrincipal = Depends(require_customer),
    db: Session = Depends(get_db),
) -> NotificationOut:
    """Mark one customer notification as read."""
    return mark_customer_notification_read(
        db, principal=principal, notification_id=notification_id
    )
