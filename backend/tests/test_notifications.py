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
def notif_env():
    created_company_ids: list[str] = []

    with TestClient(app) as client:
        reg_a = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "SunNotif Solar",
                "owner_name": "Kiran Rao",
                "email": _unique_email("ntf_a"),
                "phone_number": "+91 98220 92101",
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
                "company_name": "OtherNotif Solar",
                "owner_name": "Maya Nair",
                "email": _unique_email("ntf_b"),
                "phone_number": "+91 98220 92102",
                "password": "SolarPassword#2",
                "business_address": "22 Dadar, Mumbai",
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


def test_admin_and_customer_notifications_categories_read_state_and_isolation(notif_env):
    client = notif_env["client"]
    comp_a = notif_env["comp_a"]
    comp_b = notif_env["comp_b"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {comp_b['access_token']}"}

    # Public enquiry creates an Enquiry notification for Company A admin
    enq = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Notif Customer One",
            "customer_contact": "9811144101",
            "customer_email": _unique_email("nc1"),
            "site_location": "Pune",
            "site_address": "101 Baner, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "4",
        },
    ).json()

    enq2 = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Notif Customer Two",
            "customer_contact": "9811144102",
            "customer_email": _unique_email("nc2"),
            "site_location": "Pune",
            "site_address": "102 Wakad, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "5",
        },
    ).json()

    # Company A admin sees Enquiry notification
    adm_notifs = client.get("/api/company/notifications", headers=headers_a).json()
    assert len(adm_notifs) >= 2
    assert any(n["category"] == "Enquiry" for n in adm_notifs)
    assert client.get("/api/company/notifications/unread-count", headers=headers_a).json()["unread_count"] >= 2

    # Mark one read, then mark all read
    first_adm_id = adm_notifs[0]["id"]
    read_one = client.patch(
        f"/api/company/notifications/{first_adm_id}/read",
        headers=headers_a,
    )
    assert read_one.status_code == 200
    assert read_one.json()["is_read"] is True

    # Cross-company admin cannot read/mark Company A notifications
    assert client.get("/api/company/notifications", headers=headers_b).json() == []
    assert (
        client.patch(
            f"/api/company/notifications/{first_adm_id}/read",
            headers=headers_b,
        ).status_code
        == 403
    )

    client.patch("/api/company/notifications/read-all", headers=headers_a)
    assert (
        client.get("/api/company/notifications/unread-count", headers=headers_a).json()["unread_count"]
        == 0
    )

    # Admin status update + custom announcement emit Customer 1 notifications
    client.patch(
        f"/api/company/enquiries/{enq['reference_id']}/status",
        headers=headers_a,
        json={"status": "Contacted"},
    )
    ann = client.post(
        "/api/company/notifications/announce",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "category": "Announcement",
            "title": "Subsidy Window Open",
            "message": "PM Surya Ghar portal registration starts this week.",
        },
    )
    assert ann.status_code == 201

    cust1_jwt = client.post(
        "/api/auth/customer/access",
        json={"access_token": enq["access_token"]},
    ).json()["access_token"]
    cust1_headers = {"Authorization": f"Bearer {cust1_jwt}"}

    cust1_list = client.get("/api/customer/notifications", headers=cust1_headers).json()
    assert len(cust1_list) == 2
    assert {n["category"] for n in cust1_list} == {"Enquiry", "Announcement"}

    # Customer 2 in same company sees zero of Customer 1's notifications & gets 403 on direct mark-read
    cust2_jwt = client.post(
        "/api/auth/customer/access",
        json={"access_token": enq2["access_token"]},
    ).json()["access_token"]
    cust2_headers = {"Authorization": f"Bearer {cust2_jwt}"}
    assert client.get("/api/customer/notifications", headers=cust2_headers).json() == []
    assert (
        client.patch(
            f"/api/customer/notifications/{cust1_list[0]['id']}/read",
            headers=cust2_headers,
        ).status_code
        == 403
    )

    # Customer 1 marks all read
    client.patch("/api/customer/notifications/read-all", headers=cust1_headers)
    assert (
        client.get("/api/customer/notifications/unread-count", headers=cust1_headers).json()["unread_count"]
        == 0
    )
