import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.database.connection import get_engine
from app.main import app
from app.models.company import Company
from app.models.payment import Notification
from app.services.notification_service import record_notification


def _unique_email(prefix: str) -> str:
    return f"{prefix}.{uuid.uuid4().hex[:10]}@suntrack-test.in"


@pytest.fixture
def sync_env():
    created_company_ids: list[str] = []

    with TestClient(app) as client:
        reg_a = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "SunSync Solar Pvt Ltd",
                "owner_name": "Rajesh Kulkarni",
                "email": _unique_email("sync_a"),
                "phone_number": "+91 98220 77101",
                "password": "SolarPassword#1",
                "business_address": "10 Baner Road, Pune",
                "location": "Pune",
            },
        )
        assert reg_a.status_code == 201
        comp_a = reg_a.json()
        created_company_ids.append(comp_a["company_id"])

        reg_b = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "OtherGrid Solar",
                "owner_name": "Priya Menon",
                "email": _unique_email("sync_b"),
                "phone_number": "+91 98220 77102",
                "password": "SolarPassword#2",
                "business_address": "20 Marine Drive, Mumbai",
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
                conn.execute(delete(Company).where(Company.id.in_(created_company_ids)))


def test_site_visit_notifications_customer_portal_sync_and_dedup(sync_env):
    client = sync_env["client"]
    comp_a = sync_env["comp_a"]
    engine = sync_env["engine"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}

    emp_a = client.post(
        "/api/company/employees",
        headers=headers_a,
        json={
            "name": "Engineer Alpha",
            "email": _unique_email("eng_alpha"),
            "contact": "9823010101",
            "role": "Lead Site Engineer",
        },
    ).json()

    enq1 = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Swapnil More",
            "customer_contact": "9823011111",
            "customer_email": _unique_email("swapnil"),
            "site_location": "Pune",
            "site_address": "14 Kothrud, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "5.0",
        },
    ).json()
    enq2 = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Other Customer",
            "customer_contact": "9823022222",
            "customer_email": _unique_email("other_cust"),
            "site_location": "Pune",
            "site_address": "22 Wakad, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "3.0",
        },
    ).json()

    c1_jwt = client.post(
        "/api/auth/customer/access", json={"access_token": enq1["access_token"]}
    ).json()["access_token"]
    c2_jwt = client.post(
        "/api/auth/customer/access", json={"access_token": enq2["access_token"]}
    ).json()["access_token"]
    c1_headers = {"Authorization": f"Bearer {c1_jwt}"}
    c2_headers = {"Authorization": f"Bearer {c2_jwt}"}

    # 1. Schedule visit -> notification + Customer Portal sync
    visit1_res = client.post(
        "/api/company/site-visits",
        headers=headers_a,
        json={
            "customer_id": enq1["customer_id"],
            "enquiry_id": enq1["reference_id"],
            "assigned_employee_id": emp_a["id"],
            "visit_date": "2026-12-25",
            "visit_time": "10:30 AM",
            "location": "Kothrud, Pune",
            "address": "14 Kothrud, Pune",
            "notes": "Bring compass and meter",
        },
    )
    assert visit1_res.status_code == 201
    visit1 = visit1_res.json()
    assert visit1["company_name"] == "SunSync Solar Pvt Ltd"

    c1_visits = client.get("/api/customer/site-visits", headers=c1_headers).json()
    assert len(c1_visits) == 1
    assert c1_visits[0]["id"] == visit1["id"]
    assert c1_visits[0]["company_name"] == "SunSync Solar Pvt Ltd"
    assert c1_visits[0]["assigned_employee_name"] == "Engineer Alpha"
    assert c1_visits[0]["status"] == "Scheduled"
    assert c1_visits[0]["notes"] == "Bring compass and meter"

    # Customer 2 sees zero visits & gets 403 on Customer 1's visit
    assert client.get("/api/customer/site-visits", headers=c2_headers).json() == []
    assert client.get(f"/api/customer/site-visits/{visit1['id']}", headers=c2_headers).status_code == 403

    notifs = client.get("/api/customer/notifications", headers=c1_headers).json()
    assert len(notifs) == 1
    assert notifs[0]["title"] == "Site Visit Scheduled"
    assert "SunSync Solar Pvt Ltd" in notifs[0]["message"]
    assert "Kothrud, Pune" in notifs[0]["message"]
    assert notifs[0]["entity_type"] == "site_visit"
    assert notifs[0]["entity_id"] == visit1["id"]
    assert notifs[0]["is_read"] is False
    assert (
        client.get("/api/customer/notifications/unread-count", headers=c1_headers).json()["unread_count"]
        == 1
    )

    # Duplicate unread notification prevented in backend notification service
    with Session(engine) as db:
        record_notification(
            db,
            company_id=comp_a["company_id"],
            customer_id=enq1["customer_id"],
            audience="customer",
            category="Site Visit",
            title=notifs[0]["title"],
            message=notifs[0]["message"],
            entity_type="site_visit",
            entity_id=visit1["id"],
        )
        db.commit()
        count_after_dup = db.scalar(
            select(func.count(Notification.id)).where(
                Notification.company_id == comp_a["company_id"],
                Notification.customer_id == enq1["customer_id"],
                Notification.entity_id == visit1["id"],
                Notification.title == "Site Visit Scheduled",
            )
        )
        assert count_after_dup == 1

    # 2. Reschedule -> customer portal & notifications updated
    client.patch(
        f"/api/company/site-visits/{visit1['id']}/reschedule",
        headers=headers_a,
        json={"visit_date": "2026-12-26", "visit_time": "03:00 PM", "location": "Baner, Pune"},
    )
    c1_after_resched = client.get("/api/customer/site-visits", headers=c1_headers).json()
    assert c1_after_resched[0]["status"] == "Rescheduled"
    assert c1_after_resched[0]["visit_date"] == "2026-12-26"
    assert c1_after_resched[0]["location"] == "Baner, Pune"

    # 3. Complete -> customer portal & notifications updated
    client.patch(
        f"/api/company/site-visits/{visit1['id']}/complete",
        headers=headers_a,
        json={"outcome_notes": "Shadow-free roof"},
    )
    c1_after_comp = client.get("/api/customer/site-visits", headers=c1_headers).json()
    assert c1_after_comp[0]["status"] == "Completed"
    assert c1_after_comp[0]["outcome_notes"] == "Shadow-free roof"

    # 4. Schedule second visit & Cancel -> customer portal & notifications updated
    visit2 = client.post(
        "/api/company/site-visits",
        headers=headers_a,
        json={
            "customer_id": enq1["customer_id"],
            "visit_date": "2026-12-28",
            "visit_time": "11:00 AM",
            "location": "Kothrud, Pune",
        },
    ).json()
    client.patch(
        f"/api/company/site-visits/{visit2['id']}/cancel",
        headers=headers_a,
        json={"cancellation_reason": "Heavy rain forecast"},
    )

    c1_visits_all = client.get("/api/customer/site-visits", headers=c1_headers).json()
    assert {v["status"] for v in c1_visits_all} == {"Completed", "Cancelled"}

    notifs_all = client.get("/api/customer/notifications", headers=c1_headers).json()
    titles = {n["title"] for n in notifs_all}
    assert {
        "Site Visit Scheduled",
        "Site Visit Rescheduled",
        "Site Visit Completed",
        "Site Visit Cancelled",
    }.issubset(titles)

    # Mark one read and verify unread count decrements; mark all read clears to 0
    unread_before = client.get("/api/customer/notifications/unread-count", headers=c1_headers).json()["unread_count"]
    assert unread_before == len(notifs_all)

    client.patch(
        f"/api/customer/notifications/{notifs_all[0]['id']}/read",
        headers=c1_headers,
    )
    unread_mid = client.get("/api/customer/notifications/unread-count", headers=c1_headers).json()["unread_count"]
    assert unread_mid == unread_before - 1

    # Customer 2 cannot read or mark Customer 1's notifications
    assert client.get("/api/customer/notifications", headers=c2_headers).json() == []
    assert (
        client.patch(
            f"/api/customer/notifications/{notifs_all[1]['id']}/read",
            headers=c2_headers,
        ).status_code
        == 403
    )

    client.patch("/api/customer/notifications/read-all", headers=c1_headers)
    assert (
        client.get("/api/customer/notifications/unread-count", headers=c1_headers).json()["unread_count"]
        == 0
    )


def test_independent_engineer_assignments_between_site_visits_and_projects(sync_env):
    client = sync_env["client"]
    comp_a = sync_env["comp_a"]
    comp_b = sync_env["comp_b"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {comp_b['access_token']}"}

    def add_emp(headers, name, email_prefix, role):
        res = client.post(
            "/api/company/employees",
            headers=headers,
            json={
                "name": name,
                "email": _unique_email(email_prefix),
                "contact": "9823099001",
                "role": role,
            },
        )
        assert res.status_code == 201
        return res.json()

    emp_a = add_emp(headers_a, "Engineer A Survey", "enga", "Lead Site Engineer")
    emp_b = add_emp(headers_a, "Engineer B Install", "engb", "Project Engineer")
    emp_c = add_emp(headers_a, "Engineer C Survey2", "engc", "Site Surveyor")
    emp_d = add_emp(headers_a, "Engineer D Install2", "engd", "Solar Installation Technician")
    emp_inactive = add_emp(headers_a, "Inactive Emp", "eng_inact", "Project Engineer")
    client.patch(f"/api/company/employees/{emp_inactive['id']}/deactivate", headers=headers_a)
    emp_other_company = add_emp(headers_b, "Tenant B Eng", "eng_b_co", "Project Engineer")

    enq = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Kiran Deshpande",
            "customer_contact": "9823055443",
            "customer_email": _unique_email("kiran_d"),
            "site_location": "Pune",
            "site_address": "77 FC Road, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "6.0",
        },
    ).json()
    c_jwt = client.post(
        "/api/auth/customer/access", json={"access_token": enq["access_token"]}
    ).json()["access_token"]
    c_headers = {"Authorization": f"Bearer {c_jwt}"}

    # 1. Assign Engineer A to the site visit
    visit = client.post(
        "/api/company/site-visits",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "enquiry_id": enq["reference_id"],
            "assigned_employee_id": emp_a["id"],
            "visit_date": "2026-12-23",
            "visit_time": "09:30 AM",
            "location": "FC Road, Pune",
        },
    ).json()
    assert visit["assigned_employee_id"] == emp_a["id"]
    assert visit["assigned_employee_name"] == "Engineer A Survey"

    # Accept quotation and create related project WITHOUT auto-copying Engineer A
    quote = client.post(
        "/api/company/quotations",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "enquiry_id": enq["reference_id"],
            "system_capacity": 6.0,
            "panel_brand": "Waaree",
            "panel_count": 12,
            "panel_wattage": 500,
            "inverter_brand": "Growatt",
            "inverter_capacity": 6.0,
            "structure_cost": 280000,
        },
    ).json()
    client.post(f"/api/company/quotations/{quote['id']}/send", headers=headers_a)
    client.post(
        f"/api/customer/quotations/{quote['id']}/respond",
        headers=c_headers,
        json={"decision": "Accept"},
    )

    # 2. Assign Engineer B to the project via assigned_employee_id
    prj_res = client.post(
        "/api/company/projects",
        headers=headers_a,
        json={
            "quotation_id": quote["id"],
            "name": "Deshpande 6kW Plant",
            "start_date": "2026-12-25",
            "expected_completion": "2027-01-25",
            "assigned_employee_id": emp_b["id"],
        },
    )
    assert prj_res.status_code == 201
    prj = prj_res.json()
    assert prj["assigned_employee_id"] == emp_b["id"]
    assert prj["assigned_employee_name"] == "Engineer B Install"

    # 3. Change site visit engineer to Engineer C -> Project stays Engineer B!
    re_sv = client.patch(
        f"/api/company/site-visits/{visit['id']}/assign-employee",
        headers=headers_a,
        json={"employee_id": emp_c["id"]},
    )
    assert re_sv.status_code == 200
    assert re_sv.json()["assigned_employee_id"] == emp_c["id"]
    assert re_sv.json()["assigned_employee_name"] == "Engineer C Survey2"

    prj_check = client.get(f"/api/company/projects/{prj['id']}", headers=headers_a).json()
    assert prj_check["assigned_employee_id"] == emp_b["id"]
    assert prj_check["assigned_employee_name"] == "Engineer B Install"

    # 4. Change project engineer to Engineer D -> Site visit stays Engineer C!
    re_prj = client.patch(
        f"/api/company/projects/{prj['id']}/assign-employee",
        headers=headers_a,
        json={"employee_id": emp_d["id"]},
    )
    assert re_prj.status_code == 200
    assert re_prj.json()["assigned_employee_id"] == emp_d["id"]
    assert re_prj.json()["assigned_employee_name"] == "Engineer D Install2"

    visit_check = client.get(f"/api/company/site-visits/{visit['id']}", headers=headers_a).json()
    assert visit_check["assigned_employee_id"] == emp_c["id"]
    assert visit_check["assigned_employee_name"] == "Engineer C Survey2"

    # 5. Customer portal reflects BOTH independent engineers accurately
    cust_visits = client.get("/api/customer/site-visits", headers=c_headers).json()
    cust_projects = client.get("/api/customer/projects", headers=c_headers).json()
    assert cust_visits[0]["assigned_employee_name"] == "Engineer C Survey2"
    assert cust_projects[0]["assigned_employee_name"] == "Engineer D Install2"

    # 6. Validation: reject inactive employee (400) & cross-company employee (403), and forbid customer modifications (403)
    assert (
        client.patch(
            f"/api/company/site-visits/{visit['id']}/assign-employee",
            headers=headers_a,
            json={"employee_id": emp_inactive["id"]},
        ).status_code
        == 400
    )
    assert (
        client.patch(
            f"/api/company/projects/{prj['id']}/assign-employee",
            headers=headers_a,
            json={"employee_id": emp_inactive["id"]},
        ).status_code
        == 400
    )
    assert (
        client.patch(
            f"/api/company/site-visits/{visit['id']}/assign-employee",
            headers=headers_a,
            json={"employee_id": emp_other_company["id"]},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/company/projects/{prj['id']}/assign-employee",
            headers=headers_a,
            json={"employee_id": emp_other_company["id"]},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/company/site-visits/{visit['id']}/assign-employee",
            headers=c_headers,
            json={"employee_id": emp_a["id"]},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/company/projects/{prj['id']}/assign-employee",
            headers=c_headers,
            json={"employee_id": emp_b["id"]},
        ).status_code
        == 403
    )

    # Non-existent / invalid employee IDs return clear 404 errors on both visit & project
    assert (
        client.post(
            "/api/company/site-visits",
            headers=headers_a,
            json={
                "customer_id": enq["customer_id"],
                "assigned_employee_id": "emp-does-not-exist",
                "visit_date": "2026-12-29",
                "visit_time": "10:00 AM",
            },
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/company/projects",
            headers=headers_a,
            json={
                "customer_id": enq["customer_id"],
                "name": "Invalid Emp Project",
                "system_capacity": 4.0,
                "start_date": "2026-12-29",
                "expected_completion": "2027-01-29",
                "assigned_employee_id": "emp-does-not-exist",
            },
        ).status_code
        == 404
    )

    # Multi-assigned project crew is preserved when updating primary engineer
    multi = client.patch(
        f"/api/company/projects/{prj['id']}/assign-employees",
        headers=headers_a,
        json={"employee_ids": [emp_b["id"], emp_d["id"]]},
    )
    assert multi.status_code == 200
    assert multi.json()["assigned_employee_ids"] == [emp_b["id"], emp_d["id"]]

    swap_primary = client.patch(
        f"/api/company/projects/{prj['id']}/assign-employee",
        headers=headers_a,
        json={"employee_id": emp_a["id"]},
    )
    assert swap_primary.status_code == 200
    assert swap_primary.json()["assigned_employee_id"] == emp_a["id"]
    assert swap_primary.json()["assigned_employee_name"] == "Engineer A Survey"
    assert swap_primary.json()["assigned_employee_ids"] == [emp_a["id"], emp_d["id"]]

    # Reassigning engineer via reschedule preserves project assignment independently
    resched_sv = client.patch(
        f"/api/company/site-visits/{visit['id']}/reschedule",
        headers=headers_a,
        json={
            "visit_date": "2026-12-29",
            "visit_time": "04:00 PM",
            "assigned_employee_id": emp_b["id"],
        },
    )
    assert resched_sv.status_code == 200
    assert resched_sv.json()["assigned_employee_id"] == emp_b["id"]
    assert resched_sv.json()["assigned_employee_name"] == "Engineer B Install"
    prj_still = client.get(f"/api/company/projects/{prj['id']}", headers=headers_a).json()
    assert prj_still["assigned_employee_id"] == emp_a["id"]
