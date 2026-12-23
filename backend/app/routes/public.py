"""Public unauthenticated routes for browsing solar companies and submitting enquiries."""

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.rate_limit import rate_limit
from app.database.connection import get_db
from app.schemas.public import (
    PublicCompanyCardOut,
    PublicCompanyDetailOut,
    PublicEnquiryCreatePayload,
    PublicEnquiryCreateResponse,
)
from app.services.public_service import (
    create_public_enquiry,
    get_public_company_by_id,
    list_public_companies,
)

router = APIRouter(prefix="/api/public", tags=["Public Website"])


@router.get("/companies", response_model=List[PublicCompanyCardOut])
def get_public_companies(
    search: Optional[str] = Query(default=None, max_length=120),
    location: Optional[str] = Query(default=None, max_length=120),
    service: Optional[str] = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
) -> List[PublicCompanyCardOut]:
    """List active solar companies with public profile summaries."""
    return list_public_companies(db, search=search, location=location, service=service)


@router.get("/companies/{company_id}", response_model=PublicCompanyDetailOut)
def get_public_company(
    company_id: str,
    db: Session = Depends(get_db),
) -> PublicCompanyDetailOut:
    """Retrieve public profile details for an active solar company."""
    return get_public_company_by_id(db, company_id)


@router.post(
    "/enquiries",
    response_model=PublicEnquiryCreateResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("public_enquiry", "rate_limit_public_enquiry_max"))],
)
async def submit_public_enquiry(
    company_id: str = Form(...),
    customer_name: str = Form(...),
    customer_contact: str = Form(...),
    customer_email: str = Form(...),
    site_location: str = Form(...),
    site_address: str = Form(...),
    solar_requirement: str = Form("Residential"),
    system_capacity: float = Form(...),
    monthly_bill: Optional[str] = Form(default=None),
    notes: str = Form(default=""),
    photos: List[UploadFile] = File(default=[]),
    db: Session = Depends(get_db),
) -> PublicEnquiryCreateResponse:
    """Submit a solar installation enquiry for a chosen company."""
    parsed_monthly_bill: Optional[float] = None
    if monthly_bill is not None and monthly_bill.strip() != "":
        try:
            parsed_monthly_bill = float(monthly_bill)
        except ValueError as exc:
            raise RequestValidationError(
                [
                    {
                        "type": "float_parsing",
                        "loc": ("body", "monthly_bill"),
                        "msg": "Monthly electricity bill must be a valid number.",
                        "input": monthly_bill,
                    }
                ]
            ) from exc

    try:
        payload = PublicEnquiryCreatePayload(
            company_id=company_id,
            customer_name=customer_name,
            customer_contact=customer_contact,
            customer_email=customer_email,
            site_location=site_location,
            site_address=site_address,
            solar_requirement=solar_requirement,
            system_capacity=system_capacity,
            monthly_bill=parsed_monthly_bill,
            notes=notes,
        )
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc

    return await create_public_enquiry(db, payload, photos=photos)
