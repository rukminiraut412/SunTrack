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
def project_env():
    created_company_ids: list[str] = []

    with TestClient(app) as client:
        reg_a = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "SolarBuild EPC",
                "owner_name": "Nikhil Patwardhan",
                "email": _unique_email("prj_a"),
                "phone_number": "+91 98220 88101",
                "password": "SolarPassword#1",
                "business_address": "15 Karve Road, Pune",
                "location": "Pune",
            },
        )
        assert reg_a.status_code == 201
        comp_a = reg_a.json()
        created_company_ids.append(comp_a["company_id"])

        reg_b = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "PeakPower Solar",
                "owner_name": "Anjali Rao",
                "email": _unique_email("prj_b"),
                "phone_number": "+91 98220 88102",
                "password": "SolarPassword#2",
                "business_address": "30 Lower Parel, Mumbai",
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


def test_project_from_accepted_quotation_duplicate_guard_and_progress(project_env):
    client = project_env["client"]
    comp_a = project_env["comp_a"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}

    emp = client.post(
        "/api/company/employees",
        headers=headers_a,
        json={
            "name": "Omkar Joshi",
            "email": _unique_email("omkar"),
            "contact": "9823011901",
            "role": "Project Engineer",
        },
    ).json()

    enq = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Prakash Gokhale",
            "customer_contact": "9823011902",
            "customer_email": _unique_email("prakash"),
            "site_location": "Pune",
            "site_address": "99 Bavdhan, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "6.0",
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
            "enquiry_id": enq["reference_id"],
            "system_capacity": 6.0,
            "panel_brand": "Tata Power Solar Mono",
            "panel_count": 12,
            "panel_wattage": 500,
            "inverter_brand": "Growatt On-Grid",
            "inverter_capacity": 6.0,
            "structure_cost": 260000,
        },
    ).json()

    # Cannot create project from Draft/unaccepted quotation
    unaccepted = client.post(
        "/api/company/projects",
        headers=headers_a,
        json={
            "quotation_id": quote["id"],
            "name": "Gokhale Residence 6kW",
            "start_date": "2026-12-20",
            "expected_completion": "2027-01-15",
        },
    )
    assert unaccepted.status_code == 400

    # Send & Accept quotation
    client.post(f"/api/company/quotations/{quote['id']}/send", headers=headers_a)
    client.post(
        f"/api/customer/quotations/{quote['id']}/respond",
        headers=cust_headers,
        json={"decision": "Accept"},
    )

    # Create project from accepted quotation
    create_res = client.post(
        "/api/company/projects",
        headers=headers_a,
        json={
            "quotation_id": quote["id"],
            "name": "Gokhale Residence 6kW",
            "start_date": "2026-12-20",
            "expected_completion": "2027-01-15",
            "description": "6kW grid-tied rooftop plant",
            "assigned_employee_ids": [emp["id"]],
        },
    )
    assert create_res.status_code == 201
    prj = create_res.json()
    assert prj["quotation_id"] == quote["id"]
    assert prj["system_capacity"] == 6.0
    assert prj["status"] == "Pending"
    assert prj["progress_percentage"] == 0
    assert emp["id"] in prj["assigned_employee_ids"]

    # Employee assigned_projects synced
    emp_after = client.get(f"/api/company/employees/{emp['id']}", headers=headers_a).json()
    assert prj["id"] in emp_after["assigned_projects"]

    # Duplicate project from same quotation prevented (409)
    dup_res = client.post(
        "/api/company/projects",
        headers=headers_a,
        json={
            "quotation_id": quote["id"],
            "name": "Duplicate Gokhale Project",
            "start_date": "2026-12-21",
            "expected_completion": "2027-01-20",
        },
    )
    assert dup_res.status_code == 409

    # Toggle milestone updates progress & status automatically
    ms_id = prj["milestones"][0]["id"]
    toggled = client.patch(
        f"/api/company/projects/{prj['id']}/milestones/{ms_id}",
        headers=headers_a,
    )
    assert toggled.status_code == 200
    assert toggled.json()["progress_percentage"] > 0
    assert toggled.json()["status"] == "In Progress"

    # Complete project
    comp = client.patch(
        f"/api/company/projects/{prj['id']}/status",
        headers=headers_a,
        json={"status": "Completed"},
    )
    assert comp.status_code == 200
    assert comp.json()["status"] == "Completed"
    assert comp.json()["progress_percentage"] == 100
    assert comp.json()["actual_completion_date"] is not None


def test_project_company_isolation(project_env):
    client = project_env["client"]
    comp_a = project_env["comp_a"]
    comp_b = project_env["comp_b"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {comp_b['access_token']}"}

    enq_a = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Iso Customer",
            "customer_contact": "9811177701",
            "customer_email": _unique_email("isoc"),
            "site_location": "Pune",
            "site_address": "10 Koregaon Park, Pune",
            "solar_requirement": "Commercial",
            "system_capacity": "12",
        },
    ).json()

    prj_a = client.post(
        "/api/company/projects",
        headers=headers_a,
        json={
            "customer_id": enq_a["customer_id"],
            "name": "Isolated Commercial 12kW",
            "system_capacity": 12.0,
            "start_date": "2026-12-22",
            "expected_completion": "2027-02-01",
        },
    ).json()

    assert prj_a["id"] not in {p["id"] for p in client.get("/api/company/projects", headers=headers_b).json()}
    assert client.get(f"/api/company/projects/{prj_a['id']}", headers=headers_b).status_code == 403
    assert client.patch(f"/api/company/projects/{prj_a['id']}/status", headers=headers_b, json={"status": "Completed"}).status_code == 403
