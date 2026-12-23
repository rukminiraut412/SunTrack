import shutil
import uuid

import pytest
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select, update

from app.core.config import get_settings
from app.core.rate_limit import rate_limiter
from app.database.connection import get_engine
from app.main import app, create_app
from app.models.company import Company
from app.models.operations import Enquiry, Project, Quotation
from app.models.payment import MediaAsset, Notification, Payment, PaymentTransaction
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
def hardening_env():
    created_company_ids: list[str] = []

    with TestClient(app) as client:
        reg_a = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "Hardening Alpha Solar",
                "owner_name": "Rajeev Kulkarni",
                "email": _unique_email("hard_a"),
                "phone_number": "+91 98220 88101",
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
                "company_name": "Hardening Beta Solar",
                "owner_name": "Meera Nair",
                "email": _unique_email("hard_b"),
                "phone_number": "+91 98220 88102",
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
            yield {
                "client": client,
                "comp_a": comp_a,
                "comp_b": comp_b,
                "engine": engine,
                "password_a": "SolarPassword#1",
            }
        finally:
            with engine.begin() as conn:
                conn.execute(delete(Company).where(Company.id.in_(created_company_ids)))
            for cid in created_company_ids:
                for cat in ("enquiries", "project_updates", "payment_proofs", "company_logos"):
                    sub = storage_service.base_dir / cat / cid
                    if sub.exists():
                        shutil.rmtree(sub, ignore_errors=True)


def test_customer_auth_rejects_enquiry_and_customer_ids_preserves_access_token(
    hardening_env,
):
    client = hardening_env["client"]
    comp_a = hardening_env["comp_a"]

    cust_email = _unique_email("cust_onboard")
    enq_res = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Rohan Sawant",
            "customer_contact": "+91 98230 77441",
            "customer_email": cust_email,
            "site_location": "Pune",
            "site_address": "15 Kothrud, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "5.0",
        },
    )
    assert enq_res.status_code == 201
    enq = enq_res.json()

    # ENQ-... and cust-... must NEVER authenticate
    for bad_code in (
        enq["enquiry_id"],
        enq["enquiry_id"].lower(),
        enq["customer_id"],
        enq["customer_id"].upper(),
    ):
        assert (
            client.post(
                "/api/auth/customer/login",
                json={"identifier": cust_email, "access_code": bad_code},
            ).status_code
            == 401
        )
        assert (
            client.post(
                "/api/auth/customer/access",
                json={"access_token": bad_code},
            ).status_code
            == 401
        )

    # High-entropy access_token continues to work for onboarding & login
    acc = client.post(
        "/api/auth/customer/access",
        json={"access_token": enq["access_token"]},
    )
    assert acc.status_code == 200
    assert acc.json()["customer_id"] == enq["customer_id"]

    by_phone = client.post(
        "/api/auth/customer/login",
        json={"identifier": "9823077441", "access_code": enq["access_token"]},
    )
    assert by_phone.status_code == 200
    assert by_phone.json()["customer_id"] == enq["customer_id"]


def test_customer_safe_deactivation_preserves_financials_and_files(hardening_env):
    client = hardening_env["client"]
    comp_a = hardening_env["comp_a"]
    comp_b = hardening_env["comp_b"]
    engine = hardening_env["engine"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {comp_b['access_token']}"}

    cust_email = _unique_email("safe_del")
    enq = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Neha Gokhale",
            "customer_contact": "9823077552",
            "customer_email": cust_email,
            "site_location": "Pune",
            "site_address": "88 Baner, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "5.0",
        },
        files=[("photos", ("site.png", VALID_PNG, "image/png"))],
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
            "name": "Neha Solar Project",
            "start_date": "2026-12-20",
            "expected_completion": "2027-01-20",
        },
    ).json()
    pay = client.post(
        "/api/company/payments",
        headers=headers_a,
        json={
            "customer_id": enq["customer_id"],
            "project_id": prj["id"],
            "quotation_id": quote["id"],
            "description": "Booking Advance",
            "amount": 50000,
            "due_date": "2026-12-30",
        },
    ).json()
    proof = client.post(
        f"/api/customer/payments/{pay['id']}/submit-proof",
        headers=cust_headers,
        data={"paid_amount": "50000", "payment_method": "UPI", "transaction_ref": "UTR50K"},
        files=[("proof", ("proof.png", VALID_PNG, "image/png"))],
    ).json()
    client.patch(f"/api/company/payments/{pay['id']}/approve", headers=headers_a, json={})

    # Company B still cannot deactivate Company A's customer
    assert (
        client.patch(
            f"/api/company/customers/{enq['customer_id']}/deactivate",
            headers=headers_b,
        ).status_code
        == 403
    )

    # Admin deletes/deactivates customer via DELETE
    del_res = client.delete(
        f"/api/company/customers/{enq['customer_id']}",
        headers=headers_a,
    )
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "Inactive"

    # Active list hides deactivated customer; include_inactive=true shows it
    assert enq["customer_id"] not in {
        c["id"] for c in client.get("/api/company/customers", headers=headers_a).json()
    }
    assert enq["customer_id"] in {
        c["id"]
        for c in client.get(
            "/api/company/customers",
            headers=headers_a,
            params={"include_inactive": True},
        ).json()
    }

    # All linked financial, project, quotation, notification & file records remain intact
    with engine.connect() as conn:
        cid = enq["customer_id"]
        assert conn.execute(select(func.count(Enquiry.id)).where(Enquiry.customer_id == cid)).scalar() == 1
        assert conn.execute(select(func.count(Quotation.id)).where(Quotation.customer_id == cid)).scalar() == 1
        assert conn.execute(select(func.count(Project.id)).where(Project.customer_id == cid)).scalar() == 1
        assert conn.execute(select(func.count(Payment.id)).where(Payment.customer_id == cid)).scalar() == 1
        assert conn.execute(select(func.count(PaymentTransaction.id)).where(PaymentTransaction.customer_id == cid)).scalar() == 1
        assert conn.execute(select(func.count(Notification.id)).where(Notification.customer_id == cid)).scalar() >= 1
        assert conn.execute(select(func.count(MediaAsset.id)).where(MediaAsset.company_id == comp_a["company_id"])).scalar() == 2

    # Admin can still access proof file and company financial overview keeps 50000 received
    assert client.get(proof["proof_image_url"], headers=headers_a).status_code == 200
    assert (
        client.get("/api/company/payments/overview", headers=headers_a).json()[
            "total_amount_received"
        ]
        == 50000.0
    )

    # Deactivated customer is blocked from portal access/login/verify until reactivated
    assert (
        client.post(
            "/api/auth/customer/access",
            json={"access_token": enq["access_token"]},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/auth/customer/login",
            json={"identifier": cust_email, "access_code": enq["access_token"]},
        ).status_code
        == 403
    )
    assert client.get("/api/auth/customer/me", headers=cust_headers).status_code == 403
    assert client.get("/api/customer/overview", headers=cust_headers).status_code == 403

    # Reactivation restores customer portal access
    act_res = client.patch(
        f"/api/company/customers/{enq['customer_id']}/activate",
        headers=headers_a,
    )
    assert act_res.status_code == 200
    assert act_res.json()["is_active"] is True
    assert client.get("/api/auth/customer/me", headers=cust_headers).status_code == 200


def test_inactive_company_blocks_admin_and_customer_auth(hardening_env):
    client = hardening_env["client"]
    comp_a = hardening_env["comp_a"]
    engine = hardening_env["engine"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}

    cust_email = _unique_email("inact_comp_cust")
    enq = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Inactive Comp User",
            "customer_contact": "9823077663",
            "customer_email": cust_email,
            "site_location": "Pune",
            "site_address": "90 Baner, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "3.0",
        },
    ).json()
    cust_jwt = client.post(
        "/api/auth/customer/access",
        json={"access_token": enq["access_token"]},
    ).json()["access_token"]
    cust_headers = {"Authorization": f"Bearer {cust_jwt}"}

    # Deactivate Company A in DB
    with engine.begin() as conn:
        conn.execute(
            update(Company)
            .where(Company.id == comp_a["company_id"])
            .values(is_active=False)
        )

    # Admin login & /me blocked with 403; wrong password still 401 (no enumeration)
    assert (
        client.post(
            "/api/auth/company/login",
            json={
                "email": comp_a["user"]["email"],
                "password": hardening_env["password_a"],
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/auth/company/login",
            json={"email": comp_a["user"]["email"], "password": "WrongPassword!"},
        ).status_code
        == 401
    )
    assert client.get("/api/auth/me", headers=headers_a).status_code == 403

    # Customer access, login, /customer/me, /customer/verify, /overview blocked with 403
    assert (
        client.post(
            "/api/auth/customer/access",
            json={"access_token": enq["access_token"]},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/auth/customer/login",
            json={"identifier": cust_email, "access_code": enq["access_token"]},
        ).status_code
        == 403
    )
    assert client.get("/api/auth/customer/me", headers=cust_headers).status_code == 403
    assert client.get("/api/auth/customer/verify", headers=cust_headers).status_code == 403
    assert client.get("/api/customer/overview", headers=cust_headers).status_code == 403


def test_rate_limiting_enforced_with_429_on_auth_and_public_routes(
    hardening_env, monkeypatch
):
    client = hardening_env["client"]
    comp_a = hardening_env["comp_a"]

    enq = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Rate Limit User",
            "customer_contact": "9823077884",
            "customer_email": _unique_email("rl"),
            "site_location": "Pune",
            "site_address": "12 Baner, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "3.0",
        },
    ).json()

    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_WINDOW_SECONDS", "60")
    monkeypatch.setenv("RATE_LIMIT_COMPANY_LOGIN_MAX", "2")
    monkeypatch.setenv("RATE_LIMIT_CUSTOMER_LOGIN_MAX", "2")
    monkeypatch.setenv("RATE_LIMIT_CUSTOMER_ACCESS_MAX", "2")
    monkeypatch.setenv("RATE_LIMIT_PUBLIC_ENQUIRY_MAX", "2")
    monkeypatch.setenv("TRUST_PROXY_HEADERS", "false")
    get_settings.cache_clear()
    rate_limiter.reset()

    # 1. Company login rate limit
    for _ in range(2):
        assert (
            client.post(
                "/api/auth/company/login",
                json={"email": comp_a["user"]["email"], "password": "wrong"},
            ).status_code
            == 401
        )
    r429 = client.post(
        "/api/auth/company/login",
        json={"email": comp_a["user"]["email"], "password": "wrong"},
        # Spoofed X-Forwarded-For ignored because TRUST_PROXY_HEADERS=false
        headers={"X-Forwarded-For": "203.0.113.55"},
    )
    assert r429.status_code == 429
    assert int(r429.headers["Retry-After"]) >= 1

    # 2. Customer access token exchange rate limit
    for _ in range(2):
        assert (
            client.post(
                "/api/auth/customer/access",
                json={"access_token": enq["access_token"]},
            ).status_code
            == 200
        )
    assert (
        client.post(
            "/api/auth/customer/access",
            json={"access_token": enq["access_token"]},
        ).status_code
        == 429
    )

    # 3. Customer login rate limit
    for _ in range(2):
        assert (
            client.post(
                "/api/auth/customer/login",
                json={"identifier": "nobody@suntrack-test.in", "access_code": "bad-token"},
            ).status_code
            == 401
        )
    assert (
        client.post(
            "/api/auth/customer/login",
            json={"identifier": "nobody@suntrack-test.in", "access_code": "bad-token"},
        ).status_code
        == 429
    )

    # 4. Public enquiry submission rate limit (with TRUST_PROXY_HEADERS=true isolating per client IP)
    monkeypatch.setenv("TRUST_PROXY_HEADERS", "true")
    get_settings.cache_clear()
    rate_limiter.reset()
    for idx in range(2):
        res = client.post(
            "/api/public/enquiries",
            headers={"X-Forwarded-For": "198.51.100.10"},
            data={
                "company_id": comp_a["company_id"],
                "customer_name": f"Enq IP1 {idx}",
                "customer_contact": f"982307790{idx}",
                "customer_email": _unique_email(f"ip1_{idx}"),
                "site_location": "Pune",
                "site_address": "10 Baner, Pune",
                "solar_requirement": "Residential",
                "system_capacity": "3.0",
            },
        )
        assert res.status_code == 201
    blocked = client.post(
        "/api/public/enquiries",
        headers={"X-Forwarded-For": "198.51.100.10"},
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Enq IP1 Blocked",
            "customer_contact": "9823077999",
            "customer_email": _unique_email("ip1_blk"),
            "site_location": "Pune",
            "site_address": "10 Baner, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "3.0",
        },
    )
    assert blocked.status_code == 429

    # Different client IP behind trusted proxy has its own independent quota
    other_ip = client.post(
        "/api/public/enquiries",
        headers={"X-Forwarded-For": "198.51.100.20"},
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Enq IP2 Allowed",
            "customer_contact": "9823077988",
            "customer_email": _unique_email("ip2_ok"),
            "site_location": "Pune",
            "site_address": "10 Baner, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "3.0",
        },
    )
    assert other_ip.status_code == 201


def test_cors_explicit_methods_headers_and_origins(monkeypatch):
    # Default config keeps local Vite origins and never uses wildcard methods or headers
    cors_mw = next(m for m in app.user_middleware if m.cls is CORSMiddleware)
    assert "*" not in cors_mw.kwargs["allow_methods"]
    assert "*" not in cors_mw.kwargs["allow_headers"]
    assert "http://localhost:5173" in cors_mw.kwargs["allow_origins"]
    assert "http://127.0.0.1:5173" in cors_mw.kwargs["allow_origins"]

    # Production CORS_ORIGINS configurable cleanly via environment variable
    monkeypatch.setenv("CORS_ORIGINS", "https://app.suntrack.example,https://portal.suntrack.example")
    get_settings.cache_clear()
    prod_app = create_app()
    prod_cors = next(m for m in prod_app.user_middleware if m.cls is CORSMiddleware)
    assert prod_cors.kwargs["allow_origins"] == [
        "https://app.suntrack.example",
        "https://portal.suntrack.example",
    ]
    assert "*" not in prod_cors.kwargs["allow_methods"]
    assert "*" not in prod_cors.kwargs["allow_headers"]

    with TestClient(prod_app) as prod_client:
        allowed_preflight = prod_client.options(
            "/api/auth/company/login",
            headers={
                "Origin": "https://app.suntrack.example",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Authorization,Content-Type",
            },
        )
        assert allowed_preflight.status_code == 200
        assert (
            allowed_preflight.headers.get("access-control-allow-origin")
            == "https://app.suntrack.example"
        )
        assert "X-Custom-Disallowed" not in (
            allowed_preflight.headers.get("access-control-allow-headers") or ""
        )

        disallowed_origin = prod_client.options(
            "/api/auth/company/login",
            headers={
                "Origin": "https://evil.example",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert disallowed_origin.status_code == 400
        assert disallowed_origin.headers.get("access-control-allow-origin") is None
