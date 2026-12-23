import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.core.security import UserRole, create_access_token
from app.database.connection import get_engine
from app.main import app
from app.models.company import Company


def _unique_email(prefix: str) -> str:
    return f"{prefix}.{uuid.uuid4().hex[:10]}@suntrack-test.in"


@pytest.fixture
def customer_mgmt_env():
    created_company_ids: list[str] = []

    with TestClient(app) as client:
        reg_a = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "Alpha Solar Pvt Ltd",
                "owner_name": "Amit Sharma",
                "email": _unique_email("alpha"),
                "phone_number": "+91 98220 44101",
                "password": "SolarPassword#1",
                "business_address": "11 Baner Road, Pune, Maharashtra",
                "location": "Pune",
            },
        )
        assert reg_a.status_code == 201
        comp_a = reg_a.json()
        created_company_ids.append(comp_a["company_id"])

        reg_b = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "Beta Energy Solutions",
                "owner_name": "Priya Nair",
                "email": _unique_email("beta"),
                "phone_number": "+91 98220 44102",
                "password": "SolarPassword#2",
                "business_address": "22 Andheri East, Mumbai, Maharashtra",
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


def test_customer_crud_search_filter_and_enquiry_history(customer_mgmt_env):
    client = customer_mgmt_env["client"]
    comp_a = customer_mgmt_env["comp_a"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}

    cust_email = _unique_email("rahul")
    create_res = client.post(
        "/api/company/customers",
        headers=headers_a,
        json={
            "name": "Rahul Patil",
            "contact": "+91 98230 10001",
            "email": cust_email,
            "address": "Plot 10, Kothrud, Pune",
            "location": "Pune",
        },
    )
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["company_id"] == comp_a["company_id"]
    assert "access_token" not in created

    # Duplicate email/phone within same company rejected with 409
    dup_email = client.post(
        "/api/company/customers",
        headers=headers_a,
        json={
            "name": "Duplicate Rahul",
            "contact": "9823099999",
            "email": cust_email.upper(),
            "address": "Other address Pune",
            "location": "Pune",
        },
    )
    assert dup_email.status_code == 409

    # Create second customer in Nashik to test search & location filtering
    nashik_res = client.post(
        "/api/company/customers",
        headers=headers_a,
        json={
            "name": "Sneha Deshmukh",
            "contact": "+91 98230 10002",
            "email": _unique_email("sneha"),
            "address": "15 College Road, Nashik",
            "location": "Nashik",
        },
    )
    assert nashik_res.status_code == 201

    list_all = client.get("/api/company/customers", headers=headers_a)
    assert list_all.status_code == 200
    assert len(list_all.json()) == 2
    for row in list_all.json():
        assert "access_token" not in row

    list_nashik = client.get(
        "/api/company/customers",
        headers=headers_a,
        params={"location": "Nashik", "search": "Sneha"},
    )
    assert list_nashik.status_code == 200
    assert len(list_nashik.json()) == 1
    assert list_nashik.json()[0]["name"] == "Sneha Deshmukh"

    # Public enquiry for Rahul deduplicates and links to Rahul's enquiry history
    enq_res = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Rahul Patil",
            "customer_contact": "9823010001",
            "customer_email": cust_email,
            "site_location": "Pune",
            "site_address": "Plot 10, Kothrud, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "5.0",
        },
    )
    assert enq_res.status_code == 201
    assert enq_res.json()["customer_id"] == created["id"]

    detail_res = client.get(
        f"/api/company/customers/{created['id']}",
        headers=headers_a,
    )
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert "access_token" not in detail
    assert detail["enquiry_count"] == 1
    assert len(detail["enquiries"]) == 1
    assert detail["enquiries"][0]["id"] == enq_res.json()["reference_id"]

    hist_res = client.get(
        f"/api/company/customers/{created['id']}/enquiries",
        headers=headers_a,
    )
    assert hist_res.status_code == 200
    assert len(hist_res.json()) == 1

    # Update customer profile
    upd_res = client.patch(
        f"/api/company/customers/{created['id']}",
        headers=headers_a,
        json={"location": "Baner, Pune", "name": "Rahul V. Patil"},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["name"] == "Rahul V. Patil"
    assert upd_res.json()["location"] == "Baner, Pune"

    # Soft-deactivate customer via DELETE (preserves records & drops from active list)
    del_res = client.delete(
        f"/api/company/customers/{created['id']}",
        headers=headers_a,
    )
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "Inactive"

    active_ids = {c["id"] for c in client.get("/api/company/customers", headers=headers_a).json()}
    assert created["id"] not in active_ids

    all_ids = {
        c["id"]
        for c in client.get(
            "/api/company/customers",
            headers=headers_a,
            params={"include_inactive": True},
        ).json()
    }
    assert created["id"] in all_ids

    detail_after_deact = client.get(
        f"/api/company/customers/{created['id']}",
        headers=headers_a,
    )
    assert detail_after_deact.status_code == 200
    assert detail_after_deact.json()["is_active"] is False
    assert detail_after_deact.json()["enquiry_count"] == 1


def test_customer_company_isolation_and_role_checks(customer_mgmt_env):
    client = customer_mgmt_env["client"]
    comp_a = customer_mgmt_env["comp_a"]
    comp_b = customer_mgmt_env["comp_b"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {comp_b['access_token']}"}

    shared_email = _unique_email("shared")
    cust_a = client.post(
        "/api/company/customers",
        headers=headers_a,
        json={
            "name": "Comp A Customer",
            "contact": "9811111222",
            "email": shared_email,
            "address": "11 Pune Road, Pune",
            "location": "Pune",
        },
    )
    assert cust_a.status_code == 201
    cust_a_id = cust_a.json()["id"]

    # Same email is allowed in Company B (isolated tenants)
    cust_b = client.post(
        "/api/company/customers",
        headers=headers_b,
        json={
            "name": "Comp B Customer",
            "contact": "9811111222",
            "email": shared_email,
            "address": "22 Mumbai Road, Mumbai",
            "location": "Mumbai",
        },
    )
    assert cust_b.status_code == 201

    # Company B cannot list, view, update, or delete Company A's customer
    list_b = client.get("/api/company/customers", headers=headers_b)
    assert cust_a_id not in {c["id"] for c in list_b.json()}

    assert client.get(f"/api/company/customers/{cust_a_id}", headers=headers_b).status_code == 403
    assert (
        client.get(f"/api/company/customers/{cust_a_id}/enquiries", headers=headers_b).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/company/customers/{cust_a_id}",
            headers=headers_b,
            json={"name": "Hijacked"},
        ).status_code
        == 403
    )
    assert (
        client.delete(f"/api/company/customers/{cust_a_id}", headers=headers_b).status_code
        == 403
    )

    # Customer JWT rejected from admin customer endpoints
    cust_jwt = create_access_token(
        subject=cust_a_id,
        role=UserRole.CUSTOMER,
        company_id=comp_a["company_id"],
        customer_id=cust_a_id,
    )
    assert (
        client.get(
            "/api/company/customers",
            headers={"Authorization": f"Bearer {cust_jwt}"},
        ).status_code
        == 403
    )
