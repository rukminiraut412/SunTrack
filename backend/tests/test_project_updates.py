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
def updates_env():
    created_company_ids: list[str] = []

    with TestClient(app) as client:
        reg_a = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "SunUpdates EPC",
                "owner_name": "Sagar Kale",
                "email": _unique_email("up_a"),
                "phone_number": "+91 98220 90101",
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
                "company_name": "OtherEPC Solar",
                "owner_name": "Meena Shah",
                "email": _unique_email("up_b"),
                "phone_number": "+91 98220 90102",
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
            yield {"client": client, "comp_a": comp_a, "comp_b": comp_b}
        finally:
            with engine.begin() as conn:
                conn.execute(
                    delete(Company).where(Company.id.in_(created_company_ids))
                )
            for cid in created_company_ids:
                sub = storage_service.base_dir / "project_updates" / cid
                if sub.exists():
                    shutil.rmtree(sub, ignore_errors=True)


def test_project_updates_attachments_history_and_cross_customer_isolation(updates_env):
    client = updates_env["client"]
    comp_a = updates_env["comp_a"]
    comp_b = updates_env["comp_b"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {comp_b['access_token']}"}

    enq_a1 = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Customer One",
            "customer_contact": "9811188801",
            "customer_email": _unique_email("c1"),
            "site_location": "Pune",
            "site_address": "101 Kothrud, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "5",
        },
    ).json()

    enq_a2 = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Customer Two",
            "customer_contact": "9811188802",
            "customer_email": _unique_email("c2"),
            "site_location": "Pune",
            "site_address": "202 Wakad, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "3",
        },
    ).json()

    prj = client.post(
        "/api/company/projects",
        headers=headers_a,
        json={
            "customer_id": enq_a1["customer_id"],
            "name": "C1 5kW Rooftop",
            "system_capacity": 5.0,
            "start_date": "2026-12-20",
            "expected_completion": "2027-01-10",
        },
    ).json()

    # Admin posts project update with PNG attachment
    upd = client.post(
        f"/api/company/projects/{prj['id']}/updates",
        headers=headers_a,
        data={
            "title": "Mounting Structure Installed",
            "description": "Galvanized elevated structure bolted and waterproofed.",
            "update_date": "2026-12-22",
        },
        files=[("attachments", ("mounting.png", VALID_PNG, "image/png"))],
    )
    assert upd.status_code == 201
    upd_body = upd.json()
    assert upd_body["title"] == "Mounting Structure Installed"
    assert len(upd_body["attachments"]) == 1
    assert client.get(upd_body["attachments"][0]).status_code == 401
    assert client.get(upd_body["attachments"][0], headers=headers_a).status_code == 200
    assert client.get(upd_body["attachments"][0], headers=headers_b).status_code == 403

    # Owning Customer 1 sees update history
    cust1_jwt = client.post(
        "/api/auth/customer/access",
        json={"access_token": enq_a1["access_token"]},
    ).json()["access_token"]
    cust1_updates = client.get(
        f"/api/customer/projects/{prj['id']}/updates",
        headers={"Authorization": f"Bearer {cust1_jwt}"},
    )
    assert cust1_updates.status_code == 200
    assert len(cust1_updates.json()) == 1

    # Customer 2 in the SAME company cannot read Customer 1's project updates (403)
    cust2_jwt = client.post(
        "/api/auth/customer/access",
        json={"access_token": enq_a2["access_token"]},
    ).json()["access_token"]
    assert (
        client.get(
            f"/api/customer/projects/{prj['id']}/updates",
            headers={"Authorization": f"Bearer {cust2_jwt}"},
        ).status_code
        == 403
    )

    # Company B cannot view or post updates on Company A's project (403)
    assert (
        client.get(f"/api/company/projects/{prj['id']}/updates", headers=headers_b).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/company/projects/{prj['id']}/updates",
            headers=headers_b,
            data={"title": "Unauthorized"},
        ).status_code
        == 403
    )
