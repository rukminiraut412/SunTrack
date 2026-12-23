import shutil
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.core.security import UserRole, create_access_token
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
def settings_env():
    created_company_ids: list[str] = []

    with TestClient(app) as client:
        email_a = _unique_email("set_a")
        reg_a = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "SunSettings EPC",
                "owner_name": "Suhas Kulkarni",
                "email": email_a,
                "phone_number": "+91 98220 93101",
                "password": "SolarPassword#1",
                "business_address": "10 Baner, Pune",
                "location": "Pune",
            },
        )
        assert reg_a.status_code == 201
        comp_a = reg_a.json()
        comp_a["admin_email"] = email_a
        created_company_ids.append(comp_a["company_id"])

        engine = get_engine()
        assert engine is not None
        try:
            yield {"client": client, "comp_a": comp_a}
        finally:
            with engine.begin() as conn:
                conn.execute(
                    delete(Company).where(Company.id.in_(created_company_ids))
                )
            for cid in created_company_ids:
                sub = storage_service.base_dir / "company_logos" / cid
                if sub.exists():
                    shutil.rmtree(sub, ignore_errors=True)


def test_company_settings_profile_logo_payment_and_password_change(settings_env):
    client = settings_env["client"]
    comp_a = settings_env["comp_a"]
    headers = {"Authorization": f"Bearer {comp_a['access_token']}"}

    overview = client.get("/api/company/settings", headers=headers)
    assert overview.status_code == 200
    body = overview.json()
    assert "password_hash" not in body["user"]
    assert body["profile"]["name"] == "SunSettings EPC"

    # Update profile & services
    upd_prof = client.patch(
        "/api/company/settings/profile",
        headers=headers,
        json={
            "about": "Premier Pune rooftop solar EPC contractor.",
            "services": ["Residential", "Commercial", "Maintenance"],
            "installation_types": ["On-Grid Solar", "Hybrid Solar"],
        },
    )
    assert upd_prof.status_code == 200
    assert upd_prof.json()["services"] == ["Residential", "Commercial", "Maintenance"]

    # Upload logo
    logo_res = client.post(
        "/api/company/settings/logo",
        headers=headers,
        files={"logo": ("brand.png", VALID_PNG, "image/png")},
    )
    assert logo_res.status_code == 200
    logo_url = logo_res.json()["logo_url"]
    assert logo_url.startswith("/api/uploads/company_logos/")
    assert client.get(logo_url).status_code == 200

    # Update payment settings
    pay_set = client.put(
        "/api/company/settings/payment",
        headers=headers,
        json={
            "upi_id": "sunsettings@hdfcbank",
            "account_holder_name": "SunSettings EPC Pvt Ltd",
            "bank_name": "HDFC Bank",
            "account_number": "50200011223344",
            "ifsc_code": "hdfc0001234",
            "instructions": "Include invoice number in remarks.",
        },
    )
    assert pay_set.status_code == 200
    assert pay_set.json()["ifsc_code"] == "HDFC0001234"

    # Wrong current password rejected
    bad_pw = client.post(
        "/api/company/settings/change-password",
        headers=headers,
        json={
            "current_password": "WrongPassword",
            "new_password": "NewSolarPassword#99",
            "confirm_password": "NewSolarPassword#99",
        },
    )
    assert bad_pw.status_code == 400

    # Valid password change succeeds and authenticates with new password
    ok_pw = client.post(
        "/api/company/settings/change-password",
        headers=headers,
        json={
            "current_password": "SolarPassword#1",
            "new_password": "NewSolarPassword#99",
            "confirm_password": "NewSolarPassword#99",
        },
    )
    assert ok_pw.status_code == 200

    relogin = client.post(
        "/api/auth/company/login",
        json={"email": comp_a["admin_email"], "password": "NewSolarPassword#99"},
    )
    assert relogin.status_code == 200

    # Customer JWT rejected from company settings
    cust_jwt = create_access_token(
        subject="cust-x",
        role=UserRole.CUSTOMER,
        company_id=comp_a["company_id"],
        customer_id="cust-x",
    )
    assert (
        client.get(
            "/api/company/settings",
            headers={"Authorization": f"Bearer {cust_jwt}"},
        ).status_code
        == 403
    )
