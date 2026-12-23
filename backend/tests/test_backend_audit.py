import shutil
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.connection import get_engine
from app.main import app
from app.models.company import Company
from app.models.operations import Project
from app.models.payment import PaymentTransaction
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
def audit_env():
    created_company_ids: list[str] = []

    with TestClient(app) as client:
        reg_a = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "Audit Alpha Solar",
                "owner_name": "Audit Owner A",
                "email": _unique_email("audit_a"),
                "phone_number": "+91 98220 95101",
                "password": "SolarPassword#1",
                "business_address": "10 Baner, Pune",
                "location": "Pune",
            },
        )
        assert reg_a.status_code == 201
        comp_a = reg_a.json()
        created_company_ids.append(comp_a["company_id"])

        reg_b = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "Audit Beta Solar",
                "owner_name": "Audit Owner B",
                "email": _unique_email("audit_b"),
                "phone_number": "+91 98220 95102",
                "password": "SolarPassword#2",
                "business_address": "20 Dadar, Mumbai",
                "location": "Mumbai",
            },
        )
        assert reg_b.status_code == 201
        comp_b = reg_b.json()
        created_company_ids.append(comp_b["company_id"])

        engine = get_engine()
        assert engine is not None
        try:
            yield {"client": client, "comp_a": comp_a, "comp_b": comp_b, "engine": engine}
        finally:
            with engine.begin() as conn:
                conn.execute(
                    delete(Company).where(Company.id.in_(created_company_ids))
                )
            for cid in created_company_ids:
                for cat in ("enquiries", "project_updates", "payment_proofs", "company_logos"):
                    sub = storage_service.base_dir / cat / cid
                    if sub.exists():
                        shutil.rmtree(sub, ignore_errors=True)


def test_private_uploads_cross_company_and_cross_customer_blocked(audit_env):
    client = audit_env["client"]
    comp_a = audit_env["comp_a"]
    comp_b = audit_env["comp_b"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {comp_b['access_token']}"}

    # Public company logo stays accessible without authentication
    logo_res = client.post(
        "/api/company/settings/logo",
        headers=headers_a,
        files={"logo": ("logo.png", VALID_PNG, "image/png")},
    )
    assert logo_res.status_code == 200
    logo_url = logo_res.json()["logo_url"]
    assert client.get(logo_url).status_code == 200

    # Two separate customers in Company A
    enq1 = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "File Cust One",
            "customer_contact": "9811160001",
            "customer_email": _unique_email("fc1"),
            "site_location": "Pune",
            "site_address": "10 Baner, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "4",
        },
        files=[("photos", ("site1.png", VALID_PNG, "image/png"))],
    ).json()

    enq2 = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "File Cust Two",
            "customer_contact": "9811160002",
            "customer_email": _unique_email("fc2"),
            "site_location": "Pune",
            "site_address": "20 Kothrud, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "5",
        },
    ).json()

    c1_jwt = client.post("/api/auth/customer/access", json={"access_token": enq1["access_token"]}).json()["access_token"]
    c2_jwt = client.post("/api/auth/customer/access", json={"access_token": enq2["access_token"]}).json()["access_token"]
    c1_headers = {"Authorization": f"Bearer {c1_jwt}"}
    c2_headers = {"Authorization": f"Bearer {c2_jwt}"}

    photo_url = enq1["photos"][0]
    assert client.get(photo_url).status_code == 401
    assert client.get(photo_url, headers=headers_b).status_code == 403
    assert client.get(photo_url, headers=c2_headers).status_code == 403
    assert client.get(photo_url, headers=c1_headers).status_code == 200
    assert client.get(photo_url, headers=headers_a).status_code == 200
    assert client.get(photo_url, headers=headers_a).headers.get("cache-control") == "private, no-store"

    # Payment proof uploaded by Customer 1 cannot be downloaded by Customer 2 or Company B
    pay1 = client.post(
        "/api/company/payments",
        headers=headers_a,
        json={
            "customer_id": enq1["customer_id"],
            "description": "Booking",
            "amount": 25000,
            "due_date": "2026-12-30",
        },
    ).json()
    proof = client.post(
        f"/api/customer/payments/{pay1['id']}/submit-proof",
        headers=c1_headers,
        data={"paid_amount": "25000", "payment_method": "UPI", "transaction_ref": "UTR1"},
        files=[("proof", ("proof.png", VALID_PNG, "image/png"))],
    ).json()
    proof_url = proof["proof_image_url"]
    assert client.get(proof_url).status_code == 401
    assert client.get(proof_url, headers=headers_b).status_code == 403
    assert client.get(proof_url, headers=c2_headers).status_code == 403
    assert client.get(proof_url, headers=c1_headers).status_code == 200
    assert client.get(proof_url, headers=headers_a).status_code == 200

    # Cross-company invalid category -> 403; own-company invalid category or traversal -> 404
    assert client.get("/api/uploads/secret_cat/x/test.png", headers=headers_a).status_code == 403
    assert client.get(f"/api/uploads/secret_cat/{comp_a['company_id']}/test.png", headers=headers_a).status_code == 404
    assert client.get(f"/api/uploads/enquiries/{comp_a['company_id']}/../../etc/passwd", headers=headers_a).status_code == 404


def test_partial_payment_overview_consistency_and_status_guards(audit_env):
    client = audit_env["client"]
    comp_a = audit_env["comp_a"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}

    enq = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Partial Overview Cust",
            "customer_contact": "9811160011",
            "customer_email": _unique_email("pov"),
            "site_location": "Pune",
            "site_address": "30 Aundh, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "5",
        },
    ).json()
    c_jwt = client.post("/api/auth/customer/access", json={"access_token": enq["access_token"]}).json()["access_token"]
    c_headers = {"Authorization": f"Bearer {c_jwt}"}

    pay = client.post(
        "/api/company/payments",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "description": "Two Tranche Milestone",
            "amount": 100000,
            "due_date": "2026-12-30",
        },
    ).json()

    # Approve first tranche 40000
    client.patch(
        f"/api/company/payments/{pay['id']}/approve",
        headers=headers_a,
        json={"approved_amount": 40000, "payment_method": "Cash"},
    )
    assert client.get("/api/company/payments/overview", headers=headers_a).json()["total_amount_received"] == 40000.0

    # Customer submits second tranche proof 60000 -> status becomes Verification Pending
    client.post(
        f"/api/customer/payments/{pay['id']}/submit-proof",
        headers=c_headers,
        data={"paid_amount": "60000", "payment_method": "UPI", "transaction_ref": "UTR2"},
    )
    # Previously approved 40000 MUST still count toward total_amount_received!
    ov = client.get("/api/company/payments/overview", headers=headers_a).json()
    assert ov["total_amount_received"] == 40000.0
    assert ov["verification_pending_amount"] == 60000.0

    # Cannot mark a partially paid installment as Failed or Pending
    assert (
        client.patch(
            f"/api/company/payments/{pay['id']}/status",
            headers=headers_a,
            json={"status": "Failed"},
        ).status_code
        == 400
    )

    # Admin rejects second tranche -> reverts cleanly to Partially Paid with 40000 intact
    rej = client.patch(
        f"/api/company/payments/{pay['id']}/reject",
        headers=headers_a,
        json={"rejection_reason": "Wrong UTR reference"},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "Partially Paid"
    assert rej.json()["paid_amount"] == 40000.0


def test_payment_proof_rollback_cleans_up_file_and_db_constraints(audit_env, monkeypatch):
    client = audit_env["client"]
    comp_a = audit_env["comp_a"]
    engine = audit_env["engine"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}

    enq = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "DB Constraint User",
            "customer_contact": "9811160022",
            "customer_email": _unique_email("dbc"),
            "site_location": "Pune",
            "site_address": "40 Wakad, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "5",
        },
    ).json()
    c_jwt = client.post("/api/auth/customer/access", json={"access_token": enq["access_token"]}).json()["access_token"]
    c_headers = {"Authorization": f"Bearer {c_jwt}"}

    # Verify DB-level unique partial index uq_projects_quotation_id directly
    quote = client.post(
        "/api/company/quotations",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "system_capacity": 5.0,
            "panel_brand": "Adani",
            "panel_count": 10,
            "panel_wattage": 500,
            "inverter_brand": "Growatt",
            "inverter_capacity": 5.0,
            "structure_cost": 180000,
        },
    ).json()
    client.post(f"/api/company/quotations/{quote['id']}/send", headers=headers_a)
    client.post(f"/api/customer/quotations/{quote['id']}/respond", headers=c_headers, json={"decision": "Accept"})

    prj1 = client.post(
        "/api/company/projects",
        headers=headers_a,
        json={
            "quotation_id": quote["id"],
            "name": "DB Constraint Solar",
            "start_date": "2026-12-20",
            "expected_completion": "2027-01-15",
            "status": "Completed",
        },
    ).json()
    assert prj1["progress_percentage"] == 100
    assert prj1["actual_completion_date"] is not None

    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(
                Project.__table__.insert().values(
                    id=f"PRJ-{uuid.uuid4().hex[:8]}",
                    company_id=comp_a["company_id"],
                    customer_id=enq["customer_id"],
                    quotation_id=quote["id"],
                    name="Raw Duplicate",
                    system_capacity=5.0,
                    start_date="2026-12-20",
                    expected_completion="2027-01-15",
                    description="",
                    status="Pending",
                    milestones=[],
                    progress_updates=[],
                    assigned_employee_ids=[],
                )
            )

    # Verify payment proof rollback deletes file from disk
    pay = client.post(
        "/api/company/payments",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "description": "Rollback Proof Test",
            "amount": 50000,
            "due_date": "2026-12-30",
        },
    ).json()

    original_commit = Session.commit

    def fail_commit(self):
        raise RuntimeError("Simulated payment commit failure")

    monkeypatch.setattr(Session, "commit", fail_commit)
    with pytest.raises(RuntimeError, match="Simulated payment commit failure"):
        client.post(
            f"/api/customer/payments/{pay['id']}/submit-proof",
            headers=c_headers,
            data={"paid_amount": "10000", "payment_method": "UPI", "transaction_ref": "ROLLBACK"},
            files=[("proof", ("rb.png", VALID_PNG, "image/png"))],
        )
    monkeypatch.setattr(Session, "commit", original_commit)

    proof_dir = storage_service.base_dir / "payment_proofs" / comp_a["company_id"]
    leftover = list(proof_dir.glob("*")) if proof_dir.exists() else []
    assert leftover == []
    with engine.begin() as conn:
        tx_rows = conn.execute(
            PaymentTransaction.__table__.select().where(
                PaymentTransaction.payment_id == pay["id"]
            )
        ).all()
    assert tx_rows == []


def test_every_protected_company_and_customer_route_enforces_auth_and_role(audit_env):
    client = audit_env["client"]
    comp_a = audit_env["comp_a"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}

    enq = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Auth Sweep User",
            "customer_contact": "9811160033",
            "customer_email": _unique_email("sweep"),
            "site_location": "Pune",
            "site_address": "50 Baner, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "3",
        },
    ).json()
    c_jwt = client.post("/api/auth/customer/access", json={"access_token": enq["access_token"]}).json()["access_token"]
    c_headers = {"Authorization": f"Bearer {c_jwt}"}

    spec = client.get("/openapi.json").json()
    sample_params = {
        "customer_id": enq["customer_id"],
        "employee_id": "emp-nonexistent",
        "enquiry_id": enq["reference_id"],
        "visit_id": "sv-nonexistent",
        "quotation_id": "qt-nonexistent",
        "project_id": "prj-nonexistent",
        "milestone_id": "ms-1",
        "payment_id": "pay-nonexistent",
        "notification_id": "ntf-nonexistent",
    }

    for path_tmpl, methods_dict in spec["paths"].items():
        if not (path_tmpl.startswith("/api/company/") or path_tmpl.startswith("/api/customer/")):
            continue
        concrete_path = path_tmpl
        for key, val in sample_params.items():
            concrete_path = concrete_path.replace(f"{{{key}}}", val)

        for method in methods_dict.keys():
            m = method.upper()
            # 1. Missing JWT must return 401
            unauth_resp = client.request(m, concrete_path)
            assert unauth_resp.status_code == 401, f"Expected 401 for unauthenticated {m} {path_tmpl}, got {unauth_resp.status_code}"

            # 2. Wrong role JWT must return 403
            wrong_headers = c_headers if path_tmpl.startswith("/api/company/") else headers_a
            wrong_resp = client.request(m, concrete_path, headers=wrong_headers)
            assert wrong_resp.status_code == 403, f"Expected 403 for wrong-role {m} {path_tmpl}, got {wrong_resp.status_code}"
