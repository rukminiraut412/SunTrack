import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.database.connection import get_engine
from app.main import app
from app.models.company import Company
from app.models.payment import Notification


def _unique_email(prefix: str) -> str:
    return f"{prefix}.{uuid.uuid4().hex[:10]}@suntrack-test.in"


@pytest.fixture
def site_visit_env():
    created_company_ids: list[str] = []

    with TestClient(app) as client:
        reg_a = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "SunSurvey Solar",
                "owner_name": "Ramesh Kulkarni",
                "email": _unique_email("sv_a"),
                "phone_number": "+91 98220 66101",
                "password": "SolarPassword#1",
                "business_address": "10 Koregaon Park, Pune",
                "location": "Pune",
            },
        )
        assert reg_a.status_code == 201
        comp_a = reg_a.json()
        created_company_ids.append(comp_a["company_id"])

        reg_b = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "Horizon Solar",
                "owner_name": "Pooja Verma",
                "email": _unique_email("sv_b"),
                "phone_number": "+91 98220 66102",
                "password": "SolarPassword#2",
                "business_address": "20 Juhu, Mumbai",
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


def test_site_visit_lifecycle_history_and_notifications(site_visit_env):
    client = site_visit_env["client"]
    comp_a = site_visit_env["comp_a"]
    engine = site_visit_env["engine"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}

    emp = client.post(
        "/api/company/employees",
        headers=headers_a,
        json={
            "name": "Suresh Patil",
            "email": _unique_email("suresh"),
            "contact": "9823055001",
            "role": "Lead Site Engineer",
        },
    ).json()

    enq = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Anil Gokhale",
            "customer_contact": "9823044001",
            "customer_email": _unique_email("anil"),
            "site_location": "Pune",
            "site_address": "42 Prabhat Road, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "5.0",
        },
    ).json()

    # Schedule site visit
    sched = client.post(
        "/api/company/site-visits",
        headers=headers_a,
        json={
            "enquiry_id": enq["reference_id"],
            "assigned_employee_id": emp["id"],
            "visit_date": "2026-12-22",
            "visit_time": "10:30 AM",
            "notes": "Bring drone & shading analyzer",
        },
    )
    assert sched.status_code == 201
    visit = sched.json()
    assert visit["status"] == "Scheduled"
    assert visit["customer_id"] == enq["customer_id"]
    assert visit["assigned_employee_name"] == "Suresh Patil"
    assert len(visit["history"]) == 1

    # Reschedule visit
    resched = client.patch(
        f"/api/company/site-visits/{visit['id']}/reschedule",
        headers=headers_a,
        json={"visit_date": "2026-12-23", "visit_time": "03:00 PM"},
    )
    assert resched.status_code == 200
    assert resched.json()["status"] == "Rescheduled"
    assert len(resched.json()["history"]) == 2

    # Mark completed
    comp = client.patch(
        f"/api/company/site-visits/{visit['id']}/complete",
        headers=headers_a,
        json={"outcome_notes": "Shadow-free RCC terrace verified"},
    )
    assert comp.status_code == 200
    assert comp.json()["status"] == "Completed"
    assert comp.json()["completed_at"] is not None
    assert len(comp.json()["history"]) == 3

    # Cannot cancel or reschedule a completed visit
    assert (
        client.patch(
            f"/api/company/site-visits/{visit['id']}/cancel",
            headers=headers_a,
            json={"cancellation_reason": "Too late"},
        ).status_code
        == 400
    )

    # Verify cancellation flow on a second visit
    sched2 = client.post(
        "/api/company/site-visits",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "visit_date": "2026-12-26",
            "visit_time": "11:00 AM",
        },
    ).json()
    canc = client.patch(
        f"/api/company/site-visits/{sched2['id']}/cancel",
        headers=headers_a,
        json={"cancellation_reason": "Customer requested post-holiday visit"},
    )
    assert canc.status_code == 200
    assert canc.json()["status"] == "Cancelled"

    # Notifications recorded for customer
    with engine.begin() as conn:
        notifs = conn.execute(
            select(Notification.category, Notification.title).where(
                Notification.company_id == comp_a["company_id"],
                Notification.customer_id == enq["customer_id"],
            )
        ).all()
    assert len(notifs) >= 4


def test_site_visit_company_isolation(site_visit_env):
    client = site_visit_env["client"]
    comp_a = site_visit_env["comp_a"]
    comp_b = site_visit_env["comp_b"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {comp_b['access_token']}"}

    enq_a = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Tenant A Owner",
            "customer_contact": "9811155566",
            "customer_email": _unique_email("ta"),
            "site_location": "Pune",
            "site_address": "11 Baner, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "3",
        },
    ).json()

    visit_a = client.post(
        "/api/company/site-visits",
        headers=headers_a,
        json={
            "enquiry_id": enq_a["reference_id"],
            "visit_date": "2026-12-28",
            "visit_time": "09:30 AM",
        },
    ).json()

    assert visit_a["id"] not in {v["id"] for v in client.get("/api/company/site-visits", headers=headers_b).json()}
    assert client.get(f"/api/company/site-visits/{visit_a['id']}", headers=headers_b).status_code == 403
    assert (
        client.patch(
            f"/api/company/site-visits/{visit_a['id']}/reschedule",
            headers=headers_b,
            json={"visit_date": "2026-12-29", "visit_time": "10:00 AM"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/company/site-visits",
            headers=headers_b,
            json={
                "enquiry_id": enq_a["reference_id"],
                "visit_date": "2026-12-29",
                "visit_time": "10:00 AM",
            },
        ).status_code
        == 403
    )


def test_site_visit_validation_enquiry_sync_and_inactive_customer_guard(site_visit_env):
    client = site_visit_env["client"]
    comp_a = site_visit_env["comp_a"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}

    emp = client.post(
        "/api/company/employees",
        headers=headers_a,
        json={
            "name": "Meera Joshi",
            "email": _unique_email("meera"),
            "contact": "9823055111",
            "role": "Site Surveyor",
        },
    ).json()

    enq = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Prakash Kale",
            "customer_contact": "9823044999",
            "customer_email": _unique_email("prakash"),
            "site_location": "Nashik",
            "site_address": "7 College Road, Nashik",
            "solar_requirement": "Commercial",
            "system_capacity": "10.0",
        },
    ).json()

    # Invalid visit_date rejected with 422
    bad_date = client.post(
        "/api/company/site-visits",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "enquiry_id": enq["reference_id"],
            "visit_date": "22-12-2026",
            "visit_time": "11:00 AM",
            "location": "Nashik",
        },
    )
    assert bad_date.status_code == 422

    # Valid schedule with explicit customer_id, enquiry_id, null employee, location, address
    sched = client.post(
        "/api/company/site-visits",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "enquiry_id": enq["reference_id"],
            "assigned_employee_id": None,
            "visit_date": "2026-12-24",
            "visit_time": "11:00 AM",
            "location": "Nashik",
            "address": "7 College Road, Nashik",
            "notes": "Confirm inverter wall clearance",
        },
    )
    assert sched.status_code == 201
    visit = sched.json()
    assert visit["location"] == "Nashik"
    assert visit["assigned_employee_id"] is None

    # Linked enquiry summary reflects synced visit metadata
    enq_detail = client.get(f"/api/company/enquiries/{enq['reference_id']}", headers=headers_a).json()
    assert enq_detail["site_visit"]["visit_id"] == visit["id"]
    assert enq_detail["site_visit"]["visitDate"] == "2026-12-24"
    assert enq_detail["site_visit"]["location"] == "Nashik"
    assert enq_detail["site_visit"]["status"] == "Scheduled"

    # Reschedule with employee assignment updates both visit and enquiry summary
    resched = client.patch(
        f"/api/company/site-visits/{visit['id']}/reschedule",
        headers=headers_a,
        json={
            "visit_date": "2026-12-25",
            "visit_time": "02:30 PM",
            "assigned_employee_id": emp["id"],
            "location": "Nashik West",
        },
    )
    assert resched.status_code == 200
    assert resched.json()["assigned_employee_id"] == emp["id"]
    assert resched.json()["assigned_employee_name"] == "Meera Joshi"

    enq_after_resched = client.get(
        f"/api/company/enquiries/{enq['reference_id']}", headers=headers_a
    ).json()
    assert enq_after_resched["site_visit"]["assigned_employee_id"] == emp["id"]
    assert enq_after_resched["site_visit"]["engineer"] == "Meera Joshi"
    assert enq_after_resched["site_visit"]["status"] == "Rescheduled"

    # Deactivated customer cannot have new site visits scheduled
    client.patch(
        f"/api/company/customers/{enq['customer_id']}/deactivate",
        headers=headers_a,
    )
    blocked = client.post(
        "/api/company/site-visits",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "visit_date": "2026-12-29",
            "visit_time": "10:00 AM",
            "location": "Nashik",
        },
    )
    assert blocked.status_code == 400
