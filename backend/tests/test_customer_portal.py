import shutil
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.database.connection import get_engine
from app.main import app
from app.models.company import Company
from app.services.storage_service import storage_service

VALID_PNG = (
    b"\x89PNG\r\n\x1a\n"
    b"\x00\x00\x00\rIHDR"
    b"\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00"
    b"\x1f\x15\xc4\x89"
    b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4"
    b"\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _unique_email(prefix: str) -> str:
    return f"{prefix}.{uuid.uuid4().hex[:10]}@suntrack-test.in"


@pytest.fixture
def portal_env():
    created_company_ids: list[str] = []

    with TestClient(app) as client:
        reg_a = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "SunPortal Solar",
                "owner_name": "Ajay Deshmukh",
                "email": _unique_email("cp_a"),
                "phone_number": "+91 98220 94101",
                "password": "SolarPassword#1",
                "business_address": "10 Koregaon Park, Pune",
                "location": "Pune",
            },
        )
        assert reg_a.status_code == 201
        comp_a = reg_a.json()
        created_company_ids.append(comp_a["company_id"])

        engine = get_engine()
        assert engine is not None
        try:
            yield {"client": client, "comp_a": comp_a}
        finally:
            with engine.begin() as conn:
                conn.execute(
                    delete(Company).where(Company.id.in_(created_company_ids))
                )
            for cid in created_company_ids:
                for cat in ("enquiries", "project_updates", "payment_proofs"):
                    sub = storage_service.base_dir / cat / cid
                    if sub.exists():
                        shutil.rmtree(sub, ignore_errors=True)


def test_full_end_to_end_enquiry_to_project_to_payment_and_customer_portal_isolation(portal_env):
    client = portal_env["client"]
    comp_a = portal_env["comp_a"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}

    # Configure company payment settings
    client.put(
        "/api/company/settings/payment",
        headers=headers_a,
        json={
            "upi_id": "sunportal@icici",
            "account_holder_name": "SunPortal Solar Pvt Ltd",
            "bank_name": "ICICI Bank",
            "account_number": "000501122334",
            "ifsc_code": "ICIC0000005",
            "instructions": "Transfer via NEFT/UPI",
        },
    )

    # Add an employee
    emp = client.post(
        "/api/company/employees",
        headers=headers_a,
        json={
            "name": "Rohan Joshi",
            "email": _unique_email("rohan_emp"),
            "contact": "9823012901",
            "role": "Lead Site Engineer",
        },
    ).json()

    # Customer 1 submits public enquiry
    enq1 = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "E2E Customer One",
            "customer_contact": "9811155001",
            "customer_email": _unique_email("e2e1"),
            "site_location": "Pune",
            "site_address": "101 Baner Road, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "5.0",
        },
    ).json()

    # Customer 2 submits separate public enquiry under the same company
    enq2 = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "E2E Customer Two",
            "customer_contact": "9811155002",
            "customer_email": _unique_email("e2e2"),
            "site_location": "Pune",
            "site_address": "202 Kothrud, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "3.0",
        },
    ).json()

    c1_jwt = client.post(
        "/api/auth/customer/access", json={"access_token": enq1["access_token"]}
    ).json()["access_token"]
    c2_jwt = client.post(
        "/api/auth/customer/access", json={"access_token": enq2["access_token"]}
    ).json()["access_token"]
    c1_headers = {"Authorization": f"Bearer {c1_jwt}"}
    c2_headers = {"Authorization": f"Bearer {c2_jwt}"}

    # 1. Site visit scheduled & completed
    visit1 = client.post(
        "/api/company/site-visits",
        headers=headers_a,
        json={
            "enquiry_id": enq1["reference_id"],
            "assigned_employee_id": emp["id"],
            "visit_date": "2026-12-22",
            "visit_time": "10:00 AM",
        },
    ).json()
    client.patch(
        f"/api/company/site-visits/{visit1['id']}/complete",
        headers=headers_a,
        json={"outcome_notes": "Site approved for 5kW rooftop"},
    )

    # 2. Quotation created, sent, and accepted by Customer 1
    quote1 = client.post(
        "/api/company/quotations",
        headers=headers_a,
        json={
            "customer_id": enq1["customer_id"],
            "enquiry_id": enq1["reference_id"],
            "system_capacity": 5.0,
            "panel_brand": "Adani",
            "panel_count": 10,
            "panel_wattage": 540,
            "inverter_brand": "Growatt",
            "inverter_capacity": 5.0,
            "structure_cost": 250000,
        },
    ).json()
    client.post(f"/api/company/quotations/{quote1['id']}/send", headers=headers_a)
    client.post(
        f"/api/customer/quotations/{quote1['id']}/respond",
        headers=c1_headers,
        json={"decision": "Accept"},
    )

    # 3. Project created from accepted quotation + update posted
    prj1 = client.post(
        "/api/company/projects",
        headers=headers_a,
        json={
            "quotation_id": quote1["id"],
            "name": "E2E 5kW Rooftop",
            "start_date": "2026-12-23",
            "expected_completion": "2027-01-15",
            "assigned_employee_ids": [emp["id"]],
        },
    ).json()
    client.post(
        f"/api/company/projects/{prj1['id']}/updates",
        headers=headers_a,
        data={"title": "Material Dispatched", "description": "Panels & inverter shipped"},
        files=[("attachments", ("dispatch.png", VALID_PNG, "image/png"))],
    )

    # 4. Payment requested -> Customer 1 submits manual proof -> Admin approves -> Receipt issued
    pay1 = client.post(
        "/api/company/payments",
        headers=headers_a,
        json={
            "customer_id": enq1["customer_id"],
            "project_id": prj1["id"],
            "quotation_id": quote1["id"],
            "description": "Booking & Installation Advance",
            "installment_type": "Booking",
            "amount": 150000,
            "due_date": "2026-12-28",
        },
    ).json()
    client.post(
        f"/api/customer/payments/{pay1['id']}/submit-proof",
        headers=c1_headers,
        data={
            "paid_amount": "150000",
            "payment_method": "UPI",
            "transaction_ref": "UP150000REF",
        },
    )
    client.patch(
        f"/api/company/payments/{pay1['id']}/approve",
        headers=headers_a,
        json={},
    )

    # 5. Customer 1 inspects complete Customer Portal endpoints
    ov = client.get("/api/customer/overview", headers=c1_headers)
    assert ov.status_code == 200
    ov_data = ov.json()
    assert "access_token" not in ov_data["customer"]
    assert ov_data["enquiry_count"] == 1
    assert ov_data["site_visit_count"] == 1
    assert ov_data["quotation_count"] == 1
    assert ov_data["project_count"] == 1
    assert ov_data["latest_quotation_status"] == "Accepted"
    assert ov_data["payment_summary"]["total_paid"] == 150000.0

    prof = client.get("/api/customer/profile", headers=c1_headers)
    assert prof.status_code == 200
    assert "access_token" not in prof.json()["customer"]
    assert prof.json()["company"]["name"] == "SunPortal Solar"

    assert len(client.get("/api/customer/enquiries", headers=c1_headers).json()) == 1
    assert len(client.get("/api/customer/site-visits", headers=c1_headers).json()) == 1
    assert len(client.get("/api/customer/projects", headers=c1_headers).json()) == 1
    assert client.get(f"/api/customer/projects/{prj1['id']}", headers=c1_headers).status_code == 200
    assert client.get("/api/customer/payment-instructions", headers=c1_headers).json()["upi_id"] == "sunportal@icici"
    assert client.get(f"/api/customer/payments/{pay1['id']}/receipt", headers=c1_headers).json()["paid_amount"] == 150000.0

    # Customer contact message notifies company admin
    msg_res = client.post(
        "/api/customer/contact-message",
        headers=c1_headers,
        json={"subject": "Gate Pass Needed", "message": "Please share engineer phone number."},
    )
    assert msg_res.status_code == 200
    adm_notifs = client.get("/api/company/notifications", headers=headers_a).json()
    assert any("Gate Pass Needed" in n["title"] for n in adm_notifs)

    # 6. Strict cross-customer isolation: Customer 2 CANNOT read ANY of Customer 1's records
    assert client.get(f"/api/customer/enquiries/{enq1['reference_id']}", headers=c2_headers).status_code == 403
    assert client.get(f"/api/customer/site-visits/{visit1['id']}", headers=c2_headers).status_code == 403
    assert client.get(f"/api/customer/quotations/{quote1['id']}", headers=c2_headers).status_code == 403
    assert client.get(f"/api/customer/projects/{prj1['id']}", headers=c2_headers).status_code == 403
    assert client.get(f"/api/customer/projects/{prj1['id']}/updates", headers=c2_headers).status_code == 403
    assert client.get(f"/api/customer/payments/{pay1['id']}", headers=c2_headers).status_code == 403
    assert client.get(f"/api/customer/payments/{pay1['id']}/receipt", headers=c2_headers).status_code == 403

    # Company Admin JWT rejected on customer portal endpoints (403)
    admin_on_portal = client.get("/api/customer/overview", headers=headers_a)
    assert admin_on_portal.status_code == 403
