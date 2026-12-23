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

VALID_PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"


def _unique_email(prefix: str) -> str:
    return f"{prefix}.{uuid.uuid4().hex[:10]}@suntrack-test.in"


@pytest.fixture
def payment_env():
    created_company_ids: list[str] = []

    with TestClient(app) as client:
        reg_a = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "SunPay Solar",
                "owner_name": "Vinayak Deshmukh",
                "email": _unique_email("pay_a"),
                "phone_number": "+91 98220 91101",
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
                "company_name": "GridPay Solar",
                "owner_name": "Megha Nair",
                "email": _unique_email("pay_b"),
                "phone_number": "+91 98220 91102",
                "password": "SolarPassword#2",
                "business_address": "22 Marine Drive, Mumbai",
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
            for cid in created_company_ids:
                sub = storage_service.base_dir / "payment_proofs" / cid
                if sub.exists():
                    shutil.rmtree(sub, ignore_errors=True)


def test_payment_lifecycle_partial_manual_proof_refund_receipt_and_gateway(payment_env):
    client = payment_env["client"]
    comp_a = payment_env["comp_a"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}

    enq = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Aditya More",
            "customer_contact": "9823077001",
            "customer_email": _unique_email("aditya"),
            "site_location": "Pune",
            "site_address": "44 Sinhagad Road, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "5.0",
        },
    ).json()

    cust_jwt = client.post(
        "/api/auth/customer/access",
        json={"access_token": enq["access_token"]},
    ).json()["access_token"]
    cust_headers = {"Authorization": f"Bearer {cust_jwt}"}

    quote = client.post(
        "/api/company/quotations",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "system_capacity": 5.0,
            "panel_brand": "Waaree",
            "panel_count": 10,
            "panel_wattage": 500,
            "inverter_brand": "Growatt",
            "inverter_capacity": 5.0,
            "structure_cost": 100000,
        },
    ).json()
    client.post(f"/api/company/quotations/{quote['id']}/send", headers=headers_a)
    client.post(
        f"/api/customer/quotations/{quote['id']}/respond",
        headers=cust_headers,
        json={"decision": "Accept"},
    )

    prj = client.post(
        "/api/company/projects",
        headers=headers_a,
        json={
            "quotation_id": quote["id"],
            "name": "Aditya 5kW Project",
            "start_date": "2026-12-20",
            "expected_completion": "2027-01-15",
        },
    ).json()

    # Over-quotation payment request rejected
    over_req = client.post(
        "/api/company/payments",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "project_id": prj["id"],
            "quotation_id": quote["id"],
            "description": "Too Big Request",
            "installment_type": "Booking",
            "amount": 120000,
            "due_date": "2026-12-30",
        },
    )
    assert over_req.status_code == 400

    # Valid payment request (100000)
    pay_res = client.post(
        "/api/company/payments",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "project_id": prj["id"],
            "quotation_id": quote["id"],
            "description": "Full Solar Milestone",
            "installment_type": "Booking",
            "amount": 100000,
            "due_date": "2026-12-30",
            "instructions": "Pay via UPI",
        },
    )
    assert pay_res.status_code == 201
    pay = pay_res.json()

    # Before approval, received must remain 0
    assert client.get("/api/company/payments/overview", headers=headers_a).json()["total_amount_received"] == 0.0

    # Customer submits partial manual payment proof (40000)
    proof_res = client.post(
        f"/api/customer/payments/{pay['id']}/submit-proof",
        headers=cust_headers,
        data={
            "paid_amount": "40000",
            "payment_method": "UPI",
            "transaction_ref": "UTR40000TEST",
            "payment_date": "2026-12-20",
            "notes": "First booking tranche",
        },
        files=[("proof", ("receipt.png", VALID_PNG, "image/png"))],
    )
    assert proof_res.status_code == 200
    assert proof_res.json()["status"] == "Verification Pending"
    assert client.get(proof_res.json()["proof_image_url"]).status_code == 401
    assert client.get(proof_res.json()["proof_image_url"], headers=cust_headers).status_code == 200
    assert client.get(proof_res.json()["proof_image_url"], headers=headers_a).status_code == 200

    # Before admin approval, total_amount_received is STILL 0
    assert client.get("/api/company/payments/overview", headers=headers_a).json()["total_amount_received"] == 0.0

    # Admin approves 40000 -> Partially Paid + receipt generated
    app1 = client.patch(
        f"/api/company/payments/{pay['id']}/approve",
        headers=headers_a,
        json={"approved_amount": 40000, "internal_notes": "Verified in bank statement"},
    )
    assert app1.status_code == 200
    assert app1.json()["status"] == "Partially Paid"
    assert app1.json()["paid_amount"] == 40000.0
    assert app1.json()["remaining_amount"] == 60000.0
    assert app1.json()["receipt_number"].startswith("RCPT-")

    assert client.get("/api/company/payments/overview", headers=headers_a).json()["total_amount_received"] == 40000.0

    # Admin settles remaining 60000 -> Paid
    app2 = client.patch(
        f"/api/company/payments/{pay['id']}/approve",
        headers=headers_a,
        json={"approved_amount": 60000, "payment_method": "Bank Transfer", "transaction_ref": "NEFT60000"},
    )
    assert app2.status_code == 200
    assert app2.json()["status"] == "Paid"
    assert app2.json()["remaining_amount"] == 0.0

    # Receipt accessible by both admin & owning customer
    rcpt = client.get(f"/api/customer/payments/{pay['id']}/receipt", headers=cust_headers)
    assert rcpt.status_code == 200
    assert rcpt.json()["paid_amount"] == 100000.0

    # Refund partial 10000
    ref_res = client.patch(
        f"/api/company/payments/{pay['id']}/refund",
        headers=headers_a,
        json={"refund_amount": 10000, "refund_reason": "Material adjustment"},
    )
    assert ref_res.status_code == 200
    assert ref_res.json()["refunded_amount"] == 10000.0

    ov = client.get("/api/company/payments/overview", headers=headers_a).json()
    assert ov["total_amount_received"] == 90000.0
    assert ov["refunded_amount"] == 10000.0

    # Gateway explicitly reports unconfigured & never invents real-money success
    gw_status = client.get("/api/company/payments/gateway/status", headers=headers_a).json()
    assert gw_status["configured"] is False
    gw_order = client.post(f"/api/customer/payments/{pay['id']}/gateway-order", headers=cust_headers)
    assert gw_order.status_code == 501


def test_payment_company_and_customer_isolation(payment_env):
    client = payment_env["client"]
    comp_a = payment_env["comp_a"]
    comp_b = payment_env["comp_b"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {comp_b['access_token']}"}

    enq_a = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Pay Cust A",
            "customer_contact": "9811199901",
            "customer_email": _unique_email("pa"),
            "site_location": "Pune",
            "site_address": "10 Baner, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "3",
        },
    ).json()

    enq_b = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_b["company_id"],
            "customer_name": "Pay Cust B",
            "customer_contact": "9811199902",
            "customer_email": _unique_email("pb"),
            "site_location": "Mumbai",
            "site_address": "20 Juhu, Mumbai",
            "solar_requirement": "Residential",
            "system_capacity": "4",
        },
    ).json()

    pay_a = client.post(
        "/api/company/payments",
        headers=headers_a,
        json={
            "customer_id": enq_a["customer_id"],
            "description": "Tenant A Booking",
            "amount": 25000,
            "due_date": "2026-12-30",
        },
    ).json()

    # Company B cannot access or verify Company A's payment
    assert pay_a["id"] not in {p["id"] for p in client.get("/api/company/payments", headers=headers_b).json()}
    assert client.get(f"/api/company/payments/{pay_a['id']}", headers=headers_b).status_code == 403
    assert client.patch(f"/api/company/payments/{pay_a['id']}/approve", headers=headers_b, json={}).status_code == 403

    # Customer B cannot access or submit proof on Customer A's payment
    cust_b_jwt = client.post(
        "/api/auth/customer/access",
        json={"access_token": enq_b["access_token"]},
    ).json()["access_token"]
    cust_b_headers = {"Authorization": f"Bearer {cust_b_jwt}"}
    assert client.get(f"/api/customer/payments/{pay_a['id']}", headers=cust_b_headers).status_code == 403
    assert (
        client.post(
            f"/api/customer/payments/{pay_a['id']}/submit-proof",
            headers=cust_b_headers,
            data={"paid_amount": "5000", "payment_method": "Cash"},
        ).status_code
        == 403
    )


def test_manual_payment_methods_rejection_accounting_and_audit_guards(payment_env):
    client = payment_env["client"]
    comp_a = payment_env["comp_a"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}

    # Configure company manual payment instructions
    cfg_res = client.put(
        "/api/company/settings/payment",
        headers=headers_a,
        json={
            "upi_id": "sunpay@icici",
            "account_holder_name": "SunPay Solar Pvt Ltd",
            "bank_name": "ICICI Bank",
            "account_number": "123456789012",
            "ifsc_code": "ICIC0000100",
            "payment_instructions": "Share UTR or cash receipt after transfer.",
        },
    )
    assert cfg_res.status_code == 200

    enq = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Kavita Joshi",
            "customer_contact": "9823088001",
            "customer_email": _unique_email("kavita"),
            "site_location": "Pune",
            "site_address": "18 Kothrud, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "4.0",
        },
    ).json()

    cust_jwt = client.post(
        "/api/auth/customer/access",
        json={"access_token": enq["access_token"]},
    ).json()["access_token"]
    cust_headers = {"Authorization": f"Bearer {cust_jwt}"}

    # Verify customer can view company manual payment instructions
    inst_res = client.get("/api/customer/payment-instructions", headers=cust_headers)
    assert inst_res.status_code == 200
    assert inst_res.json()["upi_id"] == "sunpay@icici"

    quote1 = client.post(
        "/api/company/quotations",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "system_capacity": 4.0,
            "panel_brand": "Waaree",
            "panel_count": 8,
            "panel_wattage": 500,
            "inverter_brand": "Growatt",
            "inverter_capacity": 4.0,
            "structure_cost": 80000,
        },
    ).json()
    quote2 = client.post(
        "/api/company/quotations",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "system_capacity": 2.0,
            "panel_brand": "Adani",
            "panel_count": 4,
            "panel_wattage": 500,
            "inverter_brand": "Luminous",
            "inverter_capacity": 2.0,
            "structure_cost": 40000,
        },
    ).json()
    client.post(f"/api/company/quotations/{quote1['id']}/send", headers=headers_a)
    client.post(
        f"/api/customer/quotations/{quote1['id']}/respond",
        headers=cust_headers,
        json={"decision": "Accept"},
    )

    prj = client.post(
        "/api/company/projects",
        headers=headers_a,
        json={
            "quotation_id": quote1["id"],
            "name": "Kavita 4kW Solar",
            "start_date": "2026-12-20",
            "expected_completion": "2027-01-20",
        },
    ).json()

    # Mismatched project + quotation rejected
    bad_link = client.post(
        "/api/company/payments",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "project_id": prj["id"],
            "quotation_id": quote2["id"],
            "description": "Mismatched link",
            "amount": 20000,
            "due_date": "2026-12-30",
        },
    )
    assert bad_link.status_code == 400

    # Invalid ISO due_date rejected
    bad_date = client.post(
        "/api/company/payments",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "project_id": prj["id"],
            "quotation_id": quote1["id"],
            "description": "Bad Date",
            "amount": 20000,
            "due_date": "not-a-date",
        },
    )
    assert bad_date.status_code == 422

    # Create full-quotation installment (80000)
    pay = client.post(
        "/api/company/payments",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "project_id": prj["id"],
            "quotation_id": quote1["id"],
            "description": "Project Milestone Payment",
            "installment_type": "Booking",
            "amount": 80000,
            "due_date": "2026-12-30",
        },
    ).json()

    # Customer lists and views payments linked to quotation and project
    my_list = client.get("/api/customer/payments", headers=cust_headers)
    assert my_list.status_code == 200
    assert my_list.json()[0]["project_id"] == prj["id"]
    assert my_list.json()[0]["quotation_id"] == quote1["id"]

    # Unsubmitted 'Pending' payment cannot be rejected
    assert (
        client.patch(
            f"/api/company/payments/{pay['id']}/reject",
            headers=headers_a,
            json={"rejection_reason": "No submission yet"},
        ).status_code
        == 400
    )

    # 1) Customer submits UPI PDF proof
    sub_upi = client.post(
        f"/api/customer/payments/{pay['id']}/submit-proof",
        headers=cust_headers,
        data={
            "paid_amount": "50000",
            "payment_method": "UPI",
            "transaction_ref": "UPI-PDF-001",
            "payment_date": "   ",
        },
        files=[("proof", ("upi_receipt.pdf", VALID_PDF, "application/pdf"))],
    )
    assert sub_upi.status_code == 200
    assert sub_upi.json()["status"] == "Verification Pending"
    assert sub_upi.json()["payment_date"]  # defaulted cleanly from whitespace

    # Duplicate submission while Verification Pending is blocked
    dup_sub = client.post(
        f"/api/customer/payments/{pay['id']}/submit-proof",
        headers=cust_headers,
        data={"paid_amount": "20000", "payment_method": "Cash"},
    )
    assert dup_sub.status_code == 400

    # Admin rejects UPI submission -> status becomes Rejected & customer receives Payment notification
    rej = client.patch(
        f"/api/company/payments/{pay['id']}/reject",
        headers=headers_a,
        json={"rejection_reason": "Blurry UTR in PDF"},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "Rejected"

    # Company overview and customer summary keep counting the active unpaid Rejected installment
    ov_rej = client.get("/api/company/payments/overview", headers=headers_a).json()
    assert ov_rej["pending_amount"] == 80000.0
    cust_sum_rej = client.get("/api/customer/payments/summary", headers=cust_headers).json()
    assert cust_sum_rej["total_requested_amount"] == 80000.0
    assert cust_sum_rej["next_payment_due_date"] == "2026-12-30"
    assert cust_sum_rej["next_payment_amount"] == 80000.0
    assert cust_sum_rej["overall_status"] == "Rejected"

    # Admin cannot over-allocate quotation balance while Rejected installment remains active
    over_alloc = client.post(
        "/api/company/payments",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "quotation_id": quote1["id"],
            "description": "Duplicate Overrun",
            "amount": 10000,
            "due_date": "2026-12-31",
        },
    )
    assert over_alloc.status_code == 400

    # 2) Customer resubmits via Bank Transfer with PNG proof, admin approves lower partial verified amount (35000)
    sub_bank = client.post(
        f"/api/customer/payments/{pay['id']}/submit-proof",
        headers=cust_headers,
        data={
            "paid_amount": "50000",
            "payment_method": "Bank Transfer",
            "transaction_ref": "NEFT-35000",
            "payment_date": "2026-12-20",
        },
        files=[("proof", ("neft_slip.png", VALID_PNG, "image/png"))],
    )
    assert sub_bank.status_code == 200
    bank_proof_url = sub_bank.json()["proof_image_url"]
    assert bank_proof_url

    app_partial = client.patch(
        f"/api/company/payments/{pay['id']}/approve",
        headers=headers_a,
        json={"approved_amount": 35000, "internal_notes": "Short credit verified"},
    )
    assert app_partial.status_code == 200
    app_data = app_partial.json()
    assert app_data["status"] == "Partially Paid"
    assert app_data["paid_amount"] == 35000.0
    assert app_data["remaining_amount"] == 45000.0
    verified_txs = [tx for tx in app_data["transactions"] if tx["verification_status"] == "Verified"]
    assert len(verified_txs) == 1
    assert verified_txs[0]["amount"] == 35000.0

    # 3) Customer submits remaining 45000 via Cash without proof file -> clears stale proof on payment while preserving TX proof download
    sub_cash = client.post(
        f"/api/customer/payments/{pay['id']}/submit-proof",
        headers=cust_headers,
        data={
            "paid_amount": "45000",
            "payment_method": "Cash",
            "notes": "Paid cash at site",
        },
    )
    assert sub_cash.status_code == 200
    assert sub_cash.json()["proof_image_url"] == ""
    # Prior NEFT PNG proof remains downloadable by owning customer & admin
    assert client.get(bank_proof_url, headers=cust_headers).status_code == 200
    assert client.get(bank_proof_url, headers=headers_a).status_code == 200

    app_final = client.patch(
        f"/api/company/payments/{pay['id']}/approve",
        headers=headers_a,
        json={},
    )
    assert app_final.status_code == 200
    assert app_final.json()["status"] == "Paid"
    assert app_final.json()["paid_amount"] == 80000.0
    assert app_final.json()["remaining_amount"] == 0.0

    # Verify customer received approval & rejection notifications tied to the payment
    notifs = client.get("/api/customer/notifications?category=Payment", headers=cust_headers).json()
    titles = [n["title"] for n in notifs]
    assert any("Payment Proof Rejected" in t for t in titles)
    assert any("Payment Approved" in t for t in titles)
    assert all(n["entity_type"] == "payment" and n["entity_id"] == pay["id"] for n in notifs)

    # Full refund then verify Refunded payment cannot be rejected
    full_ref = client.patch(
        f"/api/company/payments/{pay['id']}/refund",
        headers=headers_a,
        json={"refund_amount": 80000, "refund_reason": "Order cancelled"},
    )
    assert full_ref.status_code == 200
    assert full_ref.json()["status"] == "Refunded"
    assert (
        client.patch(
            f"/api/company/payments/{pay['id']}/reject",
            headers=headers_a,
            json={"rejection_reason": "Should fail"},
        ).status_code
        == 400
    )
