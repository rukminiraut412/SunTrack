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
def employee_env():
    created_company_ids: list[str] = []

    with TestClient(app) as client:
        reg_a = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "SunForce Crew Pvt Ltd",
                "owner_name": "Karan Mehta",
                "email": _unique_email("emp_a"),
                "phone_number": "+91 98220 55101",
                "password": "SolarPassword#1",
                "business_address": "33 Aundh, Pune, Maharashtra",
                "location": "Pune",
            },
        )
        assert reg_a.status_code == 201
        comp_a = reg_a.json()
        created_company_ids.append(comp_a["company_id"])

        reg_b = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "NovaGrid Solar",
                "owner_name": "Neha Joshi",
                "email": _unique_email("emp_b"),
                "phone_number": "+91 98220 55102",
                "password": "SolarPassword#2",
                "business_address": "45 Bandra, Mumbai, Maharashtra",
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


def test_employee_crud_deactivation_and_enquiry_assignment(employee_env):
    client = employee_env["client"]
    comp_a = employee_env["comp_a"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}

    emp_email = _unique_email("vikram")
    res = client.post(
        "/api/company/employees",
        headers=headers_a,
        json={
            "name": "Vikram Shinde",
            "email": emp_email,
            "contact": "+91 98230 88776",
            "role": "Lead Site Engineer",
        },
    )
    assert res.status_code == 201
    emp = res.json()
    assert emp["status"] == "Active"

    # Duplicate email in same company rejected
    dup = client.post(
        "/api/company/employees",
        headers=headers_a,
        json={
            "name": "Duplicate Vikram",
            "email": emp_email.upper(),
            "contact": "9823088777",
            "role": "Site Supervisor",
        },
    )
    assert dup.status_code == 409

    # Create enquiry and assign employee
    enq = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Sunita More",
            "customer_contact": "9823012121",
            "customer_email": _unique_email("sunita"),
            "site_location": "Pune",
            "site_address": "18 Sinhagad Road, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "5.0",
        },
    )
    assert enq.status_code == 201
    enq_id = enq.json()["reference_id"]

    assign_res = client.patch(
        f"/api/company/enquiries/{enq_id}/assign-employee",
        headers=headers_a,
        json={"employee_id": emp["id"]},
    )
    assert assign_res.status_code == 200
    assert assign_res.json()["assigned_employee_id"] == emp["id"]

    # Detail shows assigned enquiry
    detail = client.get(f"/api/company/employees/{emp['id']}", headers=headers_a)
    assert detail.status_code == 200
    assert detail.json()["assigned_enquiry_count"] == 1
    assert detail.json()["assigned_enquiries"][0]["id"] == enq_id

    # Update role
    upd = client.patch(
        f"/api/company/employees/{emp['id']}",
        headers=headers_a,
        json={"role": "Senior Project Engineer"},
    )
    assert upd.status_code == 200
    assert upd.json()["role"] == "Senior Project Engineer"

    # Deactivate employee & verify inactive employee cannot be newly assigned
    deact = client.patch(
        f"/api/company/employees/{emp['id']}/deactivate",
        headers=headers_a,
    )
    assert deact.status_code == 200
    assert deact.json()["status"] == "Inactive"

    inactive_assign = client.patch(
        f"/api/company/enquiries/{enq_id}/assign-employee",
        headers=headers_a,
        json={"employee_id": emp["id"]},
    )
    assert inactive_assign.status_code == 400

    # Reactivate works
    act = client.patch(
        f"/api/company/employees/{emp['id']}/activate",
        headers=headers_a,
    )
    assert act.status_code == 200
    assert act.json()["status"] == "Active"


def test_employee_company_isolation(employee_env):
    client = employee_env["client"]
    comp_a = employee_env["comp_a"]
    comp_b = employee_env["comp_b"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {comp_b['access_token']}"}

    emp_a = client.post(
        "/api/company/employees",
        headers=headers_a,
        json={
            "name": "Comp A Tech",
            "email": _unique_email("techa"),
            "contact": "9811122233",
            "role": "Solar Installation Technician",
        },
    ).json()

    enq_b = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_b["company_id"],
            "customer_name": "Comp B Lead",
            "customer_contact": "9811133344",
            "customer_email": _unique_email("leadb"),
            "site_location": "Mumbai",
            "site_address": "88 Dadar, Mumbai",
            "solar_requirement": "Commercial",
            "system_capacity": "15",
        },
    ).json()

    # Company B cannot view, edit, deactivate, or assign Company A's employee
    assert emp_a["id"] not in {e["id"] for e in client.get("/api/company/employees", headers=headers_b).json()}
    assert client.get(f"/api/company/employees/{emp_a['id']}", headers=headers_b).status_code == 403
    assert client.patch(f"/api/company/employees/{emp_a['id']}", headers=headers_b, json={"name": "Hack"}).status_code == 403
    assert client.patch(f"/api/company/employees/{emp_a['id']}/deactivate", headers=headers_b).status_code == 403
    assert (
        client.patch(
            f"/api/company/enquiries/{enq_b['reference_id']}/assign-employee",
            headers=headers_b,
            json={"employee_id": emp_a["id"]},
        ).status_code
        == 403
    )

    cust_jwt = create_access_token(
        subject="cust-fake",
        role=UserRole.CUSTOMER,
        company_id=comp_a["company_id"],
        customer_id="cust-fake",
    )
    assert client.get("/api/company/employees", headers={"Authorization": f"Bearer {cust_jwt}"}).status_code == 403
