import shutil
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update

from app.core.security import UserRole, create_access_token
from app.database.connection import get_engine
from app.main import app
from app.models.company import Company
from app.models.customer import Customer
from app.models.operations import Enquiry
from app.services.storage_service import storage_service

# Minimal valid 1x1 PNG binary payload (passes magic-byte + header checks)
VALID_PNG_BYTES = (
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
def phase5_env():
    created_company_ids: list[str] = []

    with TestClient(app) as client:
        reg_a = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "SunRise Test EPC",
                "owner_name": "Vikram Joshi",
                "email": _unique_email("comp_a"),
                "phone_number": "+91 98220 33101",
                "password": "SolarPassword#1",
                "business_address": "12 Baner High Street, Pune, Maharashtra",
                "location": "Pune",
                "services": ["Residential", "Commercial"],
            },
        )
        assert reg_a.status_code == 201
        comp_a = reg_a.json()
        created_company_ids.append(comp_a["company_id"])

        reg_b = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "GreenWave Test Solar",
                "owner_name": "Sneha Kulkarni",
                "email": _unique_email("comp_b"),
                "phone_number": "+91 98220 33102",
                "password": "SolarPassword#2",
                "business_address": "44 Worli Sea Face, Mumbai, Maharashtra",
                "location": "Mumbai",
                "services": ["Commercial", "Industrial"],
            },
        )
        assert reg_b.status_code == 201
        comp_b = reg_b.json()
        created_company_ids.append(comp_b["company_id"])

        reg_inactive = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "Inactive Dormant Solar",
                "owner_name": "Dormant Owner",
                "email": _unique_email("comp_inactive"),
                "phone_number": "+91 98220 33103",
                "password": "SolarPassword#3",
                "business_address": "99 Old Road, Nashik, Maharashtra",
                "location": "Nashik",
            },
        )
        assert reg_inactive.status_code == 201
        comp_inactive = reg_inactive.json()
        created_company_ids.append(comp_inactive["company_id"])

        engine = get_engine()
        assert engine is not None
        with engine.begin() as conn:
            conn.execute(
                update(Company)
                .where(Company.id == comp_inactive["company_id"])
                .values(is_active=False)
            )

        try:
            yield {
                "client": client,
                "comp_a": comp_a,
                "comp_b": comp_b,
                "comp_inactive": comp_inactive,
            }
        finally:
            with engine.begin() as conn:
                conn.execute(
                    delete(Company).where(Company.id.in_(created_company_ids))
                )
            for cid in created_company_ids:
                upload_subdir = storage_service.base_dir / "enquiries" / cid
                if upload_subdir.exists():
                    shutil.rmtree(upload_subdir, ignore_errors=True)


def test_public_companies_list_detail_and_inactive_exclusion(phase5_env):
    client = phase5_env["client"]
    comp_a = phase5_env["comp_a"]
    comp_b = phase5_env["comp_b"]
    comp_inactive = phase5_env["comp_inactive"]

    res_list = client.get("/api/public/companies")
    assert res_list.status_code == 200
    items = res_list.json()
    ids = {item["id"] for item in items}

    assert comp_a["company_id"] in ids
    assert comp_b["company_id"] in ids
    assert comp_inactive["company_id"] not in ids

    for item in items:
        assert "password_hash" not in item
        assert "admin_users" not in item

    res_search = client.get(
        "/api/public/companies",
        params={"location": "Mumbai", "service": "Industrial"},
    )
    assert res_search.status_code == 200
    filtered_ids = {item["id"] for item in res_search.json()}
    assert comp_b["company_id"] in filtered_ids
    assert comp_a["company_id"] not in filtered_ids

    res_detail = client.get(f"/api/public/companies/{comp_a['company_id']}")
    assert res_detail.status_code == 200
    detail = res_detail.json()
    assert detail["id"] == comp_a["company_id"]
    assert detail["name"] == "SunRise Test EPC"
    assert "password_hash" not in detail

    res_unknown = client.get("/api/public/companies/comp-does-not-exist")
    assert res_unknown.status_code == 404

    res_inactive = client.get(f"/api/public/companies/{comp_inactive['company_id']}")
    assert res_inactive.status_code == 404


def test_public_enquiry_submission_photo_upload_and_customer_access(phase5_env):
    client = phase5_env["client"]
    comp_a_id = phase5_env["comp_a"]["company_id"]
    customer_email = _unique_email("rohan")

    res = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a_id,
            "customer_name": "Rohan Deshmukh",
            "customer_contact": "+91 98230 55441",
            "customer_email": customer_email,
            "site_location": "Pune",
            "site_address": "Flat 402, Kothrud Terrace, Pune 411038",
            "solar_requirement": "Residential",
            "system_capacity": "5.5",
            "monthly_bill": "4800",
            "notes": "South-facing concrete roof",
        },
        files=[("photos", ("terrace.png", VALID_PNG_BYTES, "image/png"))],
    )
    assert res.status_code == 201
    body = res.json()
    assert body["reference_id"].startswith("ENQ-")
    assert body["company_id"] == comp_a_id
    assert body["status"] == "New"
    assert body["access_token"].startswith("st-")
    assert len(body["photos"]) == 1

    assert client.get(body["photos"][0]).status_code == 401
    comp_a_headers = {"Authorization": f"Bearer {phase5_env['comp_a']['access_token']}"}
    comp_b_headers = {"Authorization": f"Bearer {phase5_env['comp_b']['access_token']}"}
    assert client.get(body["photos"][0], headers=comp_b_headers).status_code == 403
    photo_res = client.get(body["photos"][0], headers=comp_a_headers)
    assert photo_res.status_code == 200
    assert photo_res.headers.get("x-content-type-options") == "nosniff"
    assert photo_res.content == VALID_PNG_BYTES

    # Customer must be able to authenticate directly with the generated access_token
    access_res = client.post(
        "/api/auth/customer/access",
        json={"access_token": body["access_token"]},
    )
    assert access_res.status_code == 200
    auth_payload = access_res.json()
    assert auth_payload["role"] == "customer"
    assert auth_payload["company_id"] == comp_a_id
    assert auth_payload["customer_id"] == body["customer_id"]


def test_public_enquiry_validation_invalid_company_and_file_security(phase5_env):
    client = phase5_env["client"]
    comp_a_id = phase5_env["comp_a"]["company_id"]
    comp_inactive_id = phase5_env["comp_inactive"]["company_id"]

    # Missing required fields
    res_missing = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a_id,
            "customer_name": "A",
        },
    )
    assert res_missing.status_code == 422

    # Unknown company
    res_unknown = client.post(
        "/api/public/enquiries",
        data={
            "company_id": "comp-invalid-999",
            "customer_name": "Meera Nair",
            "customer_contact": "9823011223",
            "customer_email": _unique_email("meera"),
            "site_location": "Pune",
            "site_address": "123 Solar Lane, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "3",
        },
    )
    assert res_unknown.status_code == 404

    # Inactive company
    res_inactive = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_inactive_id,
            "customer_name": "Meera Nair",
            "customer_contact": "9823011223",
            "customer_email": _unique_email("meera2"),
            "site_location": "Nashik",
            "site_address": "123 Solar Lane, Nashik",
            "solar_requirement": "Residential",
            "system_capacity": "3",
        },
    )
    assert res_inactive.status_code == 404

    # Reject disguised executable / invalid magic bytes
    res_bad_file = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a_id,
            "customer_name": "Security Test",
            "customer_contact": "9823011224",
            "customer_email": _unique_email("sec"),
            "site_location": "Pune",
            "site_address": "123 Security Street, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "4",
        },
        files=[("photos", ("payload.png", b"MZ\x90\x00not_actually_a_png_binary", "image/png"))],
    )
    assert res_bad_file.status_code == 400


def test_duplicate_customer_deduplication_and_unique_ids(phase5_env):
    client = phase5_env["client"]
    comp_a_id = phase5_env["comp_a"]["company_id"]
    comp_b_id = phase5_env["comp_b"]["company_id"]

    shared_email = _unique_email("dedup")
    res1 = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a_id,
            "customer_name": "Kavita Rao",
            "customer_contact": "+91 98230 99887",
            "customer_email": shared_email,
            "site_location": "Pune",
            "site_address": "Plot 9, Aundh, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "4",
        },
    )
    assert res1.status_code == 201
    first = res1.json()

    # Second submission for the same company with same phone (even uppercase email) reuses customer
    res2 = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a_id,
            "customer_name": "Kavita Rao",
            "customer_contact": "9823099887",
            "customer_email": shared_email.upper(),
            "site_location": "Pune",
            "site_address": "Plot 9, Aundh, Pune",
            "solar_requirement": "Commercial",
            "system_capacity": "10",
        },
    )
    assert res2.status_code == 201
    second = res2.json()
    assert second["customer_id"] == first["customer_id"]
    assert second["reference_id"] != first["reference_id"]

    # Submission for Company B with same email creates an isolated customer & token under Company B
    res_other = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_b_id,
            "customer_name": "Kavita Rao",
            "customer_contact": "+91 98230 99887",
            "customer_email": shared_email,
            "site_location": "Mumbai",
            "site_address": "Plot 12, Dadar, Mumbai",
            "solar_requirement": "Commercial",
            "system_capacity": "12",
        },
    )
    assert res_other.status_code == 201
    third = res_other.json()
    assert third["customer_id"] != first["customer_id"]
    assert third["access_token"] != first["access_token"]
    assert third["reference_id"] != first["reference_id"]


def test_public_enquiry_transaction_rollback_cleans_up_files_and_db(phase5_env, monkeypatch):
    client = phase5_env["client"]
    comp_a_id = phase5_env["comp_a"]["company_id"]
    email_before_fail = _unique_email("rollback")

    from sqlalchemy.orm import Session

    original_commit = Session.commit

    def broken_commit(self):
        raise RuntimeError("Simulated DB commit failure")

    monkeypatch.setattr(Session, "commit", broken_commit)
    with pytest.raises(RuntimeError, match="Simulated DB commit failure"):
        client.post(
            "/api/public/enquiries",
            data={
                "company_id": comp_a_id,
                "customer_name": "Rollback Test User",
                "customer_contact": "9823077665",
                "customer_email": email_before_fail,
                "site_location": "Pune",
                "site_address": "10 Rollback Street, Pune",
                "solar_requirement": "Residential",
                "system_capacity": "3.5",
            },
            files=[("photos", ("roof.png", VALID_PNG_BYTES, "image/png"))],
        )

    monkeypatch.setattr(Session, "commit", original_commit)

    engine = get_engine()
    assert engine is not None
    with engine.begin() as conn:
        cust_row = conn.execute(
            select(Customer.id).where(
                Customer.company_id == comp_a_id,
                Customer.email == email_before_fail,
            )
        ).first()
        enq_rows = conn.execute(
            select(Enquiry.id).where(Enquiry.site_address == "10 Rollback Street, Pune")
        ).all()

    assert cust_row is None
    assert enq_rows == []
    upload_subdir = storage_service.base_dir / "enquiries" / comp_a_id
    leftover_files = list(upload_subdir.glob("*")) if upload_subdir.exists() else []
    assert leftover_files == []


def test_company_admin_enquiry_isolation_and_status_updates(phase5_env):
    client = phase5_env["client"]
    comp_a = phase5_env["comp_a"]
    comp_b = phase5_env["comp_b"]

    sub_a = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Company A Lead",
            "customer_contact": "9811111111",
            "customer_email": _unique_email("lead_a"),
            "site_location": "Pune",
            "site_address": "15 Koregaon Park, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "6",
        },
    ).json()

    sub_b = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_b["company_id"],
            "customer_name": "Company B Lead",
            "customer_contact": "9822222222",
            "customer_email": _unique_email("lead_b"),
            "site_location": "Mumbai",
            "site_address": "22 Bandra West, Mumbai",
            "solar_requirement": "Commercial",
            "system_capacity": "25",
        },
    ).json()

    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {comp_b['access_token']}"}

    # Company A lists only its own enquiries
    list_a = client.get("/api/company/enquiries", headers=headers_a)
    assert list_a.status_code == 200
    a_ids = {item["id"] for item in list_a.json()}
    assert sub_a["reference_id"] in a_ids
    assert sub_b["reference_id"] not in a_ids
    for item in list_a.json():
        assert "access_token" not in (item.get("customer") or {})

    # Company A views own enquiry
    detail_a = client.get(
        f"/api/company/enquiries/{sub_a['reference_id']}",
        headers=headers_a,
    )
    assert detail_a.status_code == 200
    assert detail_a.json()["customer_name"] == "Company A Lead"

    # Company A cannot view Company B enquiry
    cross_view = client.get(
        f"/api/company/enquiries/{sub_b['reference_id']}",
        headers=headers_a,
    )
    assert cross_view.status_code == 403

    # Company A cannot update Company B enquiry status
    cross_patch = client.patch(
        f"/api/company/enquiries/{sub_b['reference_id']}/status",
        json={"status": "Contacted"},
        headers=headers_a,
    )
    assert cross_patch.status_code == 403

    # Company B verifies its enquiry status is still New
    detail_b = client.get(
        f"/api/company/enquiries/{sub_b['reference_id']}",
        headers=headers_b,
    )
    assert detail_b.status_code == 200
    assert detail_b.json()["status"] == "New"

    # Company A updates its own enquiry status
    patch_a = client.patch(
        f"/api/company/enquiries/{sub_a['reference_id']}/status",
        json={"status": "Contacted"},
        headers=headers_a,
    )
    assert patch_a.status_code == 200
    assert patch_a.json()["status"] == "Contacted"

    # Invalid status rejected
    bad_status = client.patch(
        f"/api/company/enquiries/{sub_a['reference_id']}/status",
        json={"status": "ArbitraryInvalidStatus"},
        headers=headers_a,
    )
    assert bad_status.status_code == 422

    # Invalid JWT rejected
    bad_jwt = client.get(
        "/api/company/enquiries",
        headers={"Authorization": "Bearer invalid.jwt.token"},
    )
    assert bad_jwt.status_code == 401

    # Customer JWT rejected from admin enquiry routes
    customer_jwt = create_access_token(
        subject=sub_a["customer_id"],
        role=UserRole.CUSTOMER,
        company_id=comp_a["company_id"],
        customer_id=sub_a["customer_id"],
    )
    cust_forbidden = client.get(
        "/api/company/enquiries",
        headers={"Authorization": f"Bearer {customer_jwt}"},
    )
    assert cust_forbidden.status_code == 403
