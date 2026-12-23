import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.database.connection import get_engine
from app.main import app
from app.models.company import Company


def _unique_email(prefix: str) -> str:
    return f"{prefix}.{uuid.uuid4().hex[:10]}@suntrack-test.in"


@pytest.fixture
def quotation_env():
    created_company_ids: list[str] = []

    with TestClient(app) as client:
        reg_a = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "SunQuote Solar",
                "owner_name": "Prashant Deshmukh",
                "email": _unique_email("q_a"),
                "phone_number": "+91 98220 77101",
                "password": "SolarPassword#1",
                "business_address": "10 FC Road, Pune",
                "location": "Pune",
            },
        )
        assert reg_a.status_code == 201
        comp_a = reg_a.json()
        created_company_ids.append(comp_a["company_id"])

        reg_b = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "SolarBid Energy",
                "owner_name": "Ritu Sharma",
                "email": _unique_email("q_b"),
                "phone_number": "+91 98220 77102",
                "password": "SolarPassword#2",
                "business_address": "22 Powai, Mumbai",
                "location": "Mumbai",
            },
        )
        assert reg_b.status_code == 201
        comp_b = reg_b.json()
        created_company_ids.append(comp_b["company_id"])

        engine = get_engine()
        assert engine is not None
        try:
            yield {"client": client, "comp_a": comp_a, "comp_b": comp_b}
        finally:
            with engine.begin() as conn:
                conn.execute(
                    delete(Company).where(Company.id.in_(created_company_ids))
                )


def test_quotation_calculations_versioning_send_and_customer_accept_reject(quotation_env):
    client = quotation_env["client"]
    comp_a = quotation_env["comp_a"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}

    enq = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Deepak Verma",
            "customer_contact": "9823066001",
            "customer_email": _unique_email("deepak"),
            "site_location": "Pune",
            "site_address": "55 Wakad, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "5.0",
        },
    ).json()

    cust_jwt = client.post(
        "/api/auth/customer/access",
        json={"access_token": enq["access_token"]},
    ).json()["access_token"]
    cust_headers = {"Authorization": f"Bearer {cust_jwt}"}

    # Create quotation with line items + structure + tax + discount
    q_create = client.post(
        "/api/company/quotations",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "enquiry_id": enq["reference_id"],
            "system_capacity": 5.0,
            "panel_brand": "Waaree Mono PERC",
            "panel_count": 10,
            "panel_wattage": 540,
            "inverter_brand": "Growatt On-Grid",
            "inverter_capacity": 5.0,
            "line_items": [
                {
                    "item_type": "Product",
                    "name": "Solar Panels 540W",
                    "quantity": 10,
                    "unit_price": 15000,
                },
                {
                    "item_type": "Service",
                    "name": "Net Metering Documentation",
                    "quantity": 1,
                    "unit_price": 10000,
                },
            ],
            "structure_cost": 30000,
            "additional_charges": 10000,
            "tax_rate": 10,
            "discount": 5000,
        },
    )
    assert q_create.status_code == 201
    q = q_create.json()
    # items=160000 + structure=30000 + additional=10000 => subtotal=200000
    # tax 10%=20000; gross=220000; discount=5000 => total=215000
    assert q["quotation_number"].startswith("QTN-")
    assert q["version"] == 1
    assert q["subtotal"] == 200000.0
    assert q["tax_amount"] == 20000.0
    assert q["total_cost"] == 215000.0
    assert q["status"] == "Draft"

    # Draft quotations must NOT be visible to the customer yet
    assert client.get("/api/customer/quotations", headers=cust_headers).json() == []
    assert (
        client.get(f"/api/customer/quotations/{q['id']}", headers=cust_headers).status_code
        == 404
    )

    # Update quotation -> v2 revision recorded
    q_edit = client.patch(
        f"/api/company/quotations/{q['id']}",
        headers=headers_a,
        json={"discount": 10000, "change_note": "Added loyalty discount"},
    )
    assert q_edit.status_code == 200
    assert q_edit.json()["version"] == 2
    assert q_edit.json()["total_cost"] == 210000.0

    versions = client.get(f"/api/company/quotations/{q['id']}/versions", headers=headers_a).json()
    assert len(versions) == 2
    assert versions[0]["version_number"] == 2
    assert versions[1]["version_number"] == 1

    # Send quotation to customer
    q_send = client.post(f"/api/company/quotations/{q['id']}/send", headers=headers_a)
    assert q_send.status_code == 200
    assert q_send.json()["status"] == "Sent"

    # Customer can now view and reject, then admin revises & re-sends, then customer accepts
    cust_list = client.get("/api/customer/quotations", headers=cust_headers).json()
    assert len(cust_list) == 1

    rej = client.post(
        f"/api/customer/quotations/{q['id']}/respond",
        headers=cust_headers,
        json={"decision": "Reject", "note": "Need lower total"},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "Rejected"

    # Revise rejected -> resets Draft -> resend -> accept
    rev3 = client.patch(
        f"/api/company/quotations/{q['id']}",
        headers=headers_a,
        json={"discount": 15000, "change_note": "Further price reduction"},
    )
    assert rev3.status_code == 200
    assert rev3.json()["version"] == 3
    assert rev3.json()["status"] == "Draft"

    client.post(f"/api/company/quotations/{q['id']}/send", headers=headers_a)
    acc = client.post(
        f"/api/customer/quotations/{q['id']}/respond",
        headers=cust_headers,
        json={"decision": "Accept", "note": "Approved, proceed with project"},
    )
    assert acc.status_code == 200
    assert acc.json()["status"] == "Accepted"

    # Accepted quotation cannot be edited or re-responded to
    assert (
        client.patch(
            f"/api/company/quotations/{q['id']}",
            headers=headers_a,
            json={"discount": 0},
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/customer/quotations/{q['id']}/respond",
            headers=cust_headers,
            json={"decision": "Reject"},
        ).status_code
        == 400
    )

    # Linked enquiry automatically converted
    enq_detail = client.get(
        f"/api/company/enquiries/{enq['reference_id']}",
        headers=headers_a,
    )
    assert enq_detail.json()["status"] == "Converted"


def test_quotation_isolation_between_companies_and_customers(quotation_env):
    client = quotation_env["client"]
    comp_a = quotation_env["comp_a"]
    comp_b = quotation_env["comp_b"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {comp_b['access_token']}"}

    enq_a = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Cust A",
            "customer_contact": "9811166601",
            "customer_email": _unique_email("ca"),
            "site_location": "Pune",
            "site_address": "10 Baner, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "4",
        },
    ).json()

    enq_b = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_b["company_id"],
            "customer_name": "Cust B",
            "customer_contact": "9811166602",
            "customer_email": _unique_email("cb"),
            "site_location": "Mumbai",
            "site_address": "20 Dadar, Mumbai",
            "solar_requirement": "Commercial",
            "system_capacity": "10",
        },
    ).json()

    q_a = client.post(
        "/api/company/quotations",
        headers=headers_a,
        json={
            "customer_id": enq_a["customer_id"],
            "system_capacity": 4,
            "panel_brand": "Adani",
            "panel_count": 8,
            "panel_wattage": 500,
            "inverter_brand": "Sungrow",
            "inverter_capacity": 4,
            "structure_cost": 150000,
        },
    ).json()
    client.post(f"/api/company/quotations/{q_a['id']}/send", headers=headers_a)

    # Company B cannot access or mutate Company A's quotation
    assert q_a["id"] not in {x["id"] for x in client.get("/api/company/quotations", headers=headers_b).json()}
    assert client.get(f"/api/company/quotations/{q_a['id']}", headers=headers_b).status_code == 403
    assert client.patch(f"/api/company/quotations/{q_a['id']}", headers=headers_b, json={"discount": 1}).status_code == 403
    assert client.post(f"/api/company/quotations/{q_a['id']}/send", headers=headers_b).status_code == 403

    # Customer B cannot view or respond to Customer A's quotation
    cust_b_jwt = client.post(
        "/api/auth/customer/access",
        json={"access_token": enq_b["access_token"]},
    ).json()["access_token"]
    cust_b_headers = {"Authorization": f"Bearer {cust_b_jwt}"}
    assert client.get(f"/api/customer/quotations/{q_a['id']}", headers=cust_b_headers).status_code == 403
    assert (
        client.post(
            f"/api/customer/quotations/{q_a['id']}/respond",
            headers=cust_b_headers,
            json={"decision": "Accept"},
        ).status_code
        == 403
    )
