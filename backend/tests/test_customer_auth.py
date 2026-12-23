from datetime import timedelta
import uuid

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.core.security import (
    UserRole,
    assert_customer_ownership,
    create_access_token,
    decode_access_token,
)
from app.database.connection import get_engine
from app.main import app
from app.models.company import Company
from app.models.customer import Customer
from app.models.operations import Enquiry


def _unique_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def _unique_email(prefix: str) -> str:
    return f"{prefix}.{uuid.uuid4().hex[:10]}@suntrack-test.in"


@pytest.fixture
def customer_env():
    created_company_ids: list[str] = []

    with TestClient(app) as test_client:
        reg1 = test_client.post(
            "/api/auth/company/register",
            json={
                "company_name": "SunRise Test Solar",
                "owner_name": "Rajesh Deshmukh",
                "email": _unique_email("comp1"),
                "phone_number": "+91 98220 11101",
                "password": "SolarPassword#1",
                "business_address": "10 Baner Road, Pune, Maharashtra",
            },
        )
        assert reg1.status_code == 201
        comp1 = reg1.json()
        created_company_ids.append(comp1["company_id"])

        reg2 = test_client.post(
            "/api/auth/company/register",
            json={
                "company_name": "Green Test Solar",
                "owner_name": "Ananya Deshpande",
                "email": _unique_email("comp2"),
                "phone_number": "+91 99201 22202",
                "password": "SolarPassword#2",
                "business_address": "20 Lower Parel, Mumbai, Maharashtra",
            },
        )
        assert reg2.status_code == 201
        comp2 = reg2.json()
        created_company_ids.append(comp2["company_id"])

        cust_a_id = _unique_id("CUSTA")
        cust_b_id = _unique_id("CUSTB")
        cust_c_id = _unique_id("CUSTC")
        enq_a_id = _unique_id("ENQA")

        cust_a_token = f"st-comp1-{uuid.uuid4().hex[:8]}"
        cust_b_token = f"st-comp1-{uuid.uuid4().hex[:8]}"
        cust_c_token = f"st-comp2-{uuid.uuid4().hex[:8]}"

        cust_a_email = _unique_email("custa")
        cust_b_email = _unique_email("custb")
        cust_c_email = _unique_email("custc")

        engine = get_engine()
        assert engine is not None
        with engine.begin() as conn:
            conn.execute(
                Customer.__table__.insert(),
                [
                    {
                        "id": cust_a_id,
                        "company_id": comp1["company_id"],
                        "access_token": cust_a_token,
                        "name": "Amit Kulkarni",
                        "contact": "+91 98231 11402",
                        "email": cust_a_email,
                        "address": "14 Kothrud, Pune",
                        "location": "Kothrud, Pune",
                        "created_date": "2026-12-19",
                    },
                    {
                        "id": cust_b_id,
                        "company_id": comp1["company_id"],
                        "access_token": cust_b_token,
                        "name": "Sneha Gokhale",
                        "contact": "+91 97654 32910",
                        "email": cust_b_email,
                        "address": "B-204 Wakad, Pune",
                        "location": "Wakad, Pune",
                        "created_date": "2026-12-19",
                    },
                    {
                        "id": cust_c_id,
                        "company_id": comp2["company_id"],
                        "access_token": cust_c_token,
                        "name": "Karthik Nair",
                        "contact": "+91 98204 22319",
                        "email": cust_c_email,
                        "address": "19 Bandra West, Mumbai",
                        "location": "Bandra West, Mumbai",
                        "created_date": "2026-12-19",
                    },
                ],
            )
            conn.execute(
                Enquiry.__table__.insert(),
                [
                    {
                        "id": enq_a_id,
                        "company_id": comp1["company_id"],
                        "customer_id": cust_a_id,
                        "solar_requirement": "Residential",
                        "system_capacity": 5.0,
                        "site_location": "Kothrud, Pune",
                        "site_address": "14 Kothrud, Pune",
                        "monthly_bill": 5200.0,
                        "enquiry_date": "2026-12-19",
                        "status": "New",
                        "notes": "Phase 3 test enquiry",
                        "photos": [],
                        "site_visit": None,
                        "source": "Public Portal",
                    }
                ],
            )

        yield {
            "client": test_client,
            "comp1": comp1,
            "comp2": comp2,
            "cust_a": {
                "id": cust_a_id,
                "email": cust_a_email,
                "contact": "+91 98231 11402",
                "access_token": cust_a_token,
                "enquiry_id": enq_a_id,
                "company_id": comp1["company_id"],
            },
            "cust_b": {
                "id": cust_b_id,
                "email": cust_b_email,
                "access_token": cust_b_token,
                "company_id": comp1["company_id"],
            },
            "cust_c": {
                "id": cust_c_id,
                "email": cust_c_email,
                "access_token": cust_c_token,
                "company_id": comp2["company_id"],
            },
        }

    # Delete only test-created companies (cascade removes test customers/enquiries)
    if created_company_ids:
        engine = get_engine()
        if engine is not None:
            with engine.begin() as conn:
                conn.execute(
                    delete(Company).where(Company.id.in_(created_company_ids))
                )


def test_customer_access_token_authentication_and_profile(customer_env):
    test_client = customer_env["client"]
    cust_a = customer_env["cust_a"]

    resp = test_client.post(
        "/api/auth/customer/access",
        json={"access_token": cust_a["access_token"]},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert body["token_type"] == "bearer"
    assert body["role"] == "customer"
    assert body["company_id"] == cust_a["company_id"]
    assert body["customer_id"] == cust_a["id"]
    assert body["customer"]["id"] == cust_a["id"]
    assert body["company"]["id"] == cust_a["company_id"]
    assert "access_token" not in body["customer"]

    principal = decode_access_token(body["access_token"])
    assert principal.role == UserRole.CUSTOMER
    assert principal.company_id == cust_a["company_id"]
    assert principal.customer_id == cust_a["id"]
    assert principal.subject == cust_a["id"]


def test_customer_credential_login_modes(customer_env):
    test_client = customer_env["client"]
    cust_a = customer_env["cust_a"]

    # Login via email + access_token
    by_email = test_client.post(
        "/api/auth/customer/login",
        json={
            "identifier": cust_a["email"].upper(),
            "access_code": cust_a["access_token"],
        },
    )
    assert by_email.status_code == 200
    assert by_email.json()["customer_id"] == cust_a["id"]

    # Login via 10-digit mobile + secure access_token
    by_phone_token = test_client.post(
        "/api/auth/customer/login",
        json={
            "identifier": "9823111402",
            "access_code": cust_a["access_token"],
        },
    )
    assert by_phone_token.status_code == 200
    assert by_phone_token.json()["customer_id"] == cust_a["id"]
    assert by_phone_token.json()["company_id"] == cust_a["company_id"]

    # Public enquiry reference ID and customer ID are rejected as login credentials
    by_phone_enq = test_client.post(
        "/api/auth/customer/login",
        json={
            "identifier": "9823111402",
            "access_code": cust_a["enquiry_id"],
        },
    )
    assert by_phone_enq.status_code == 401

    by_cust_id = test_client.post(
        "/api/auth/customer/login",
        json={
            "identifier": cust_a["email"],
            "access_code": cust_a["id"],
        },
    )
    assert by_cust_id.status_code == 401


def test_customer_invalid_credentials_and_validation(customer_env):
    test_client = customer_env["client"]
    cust_a = customer_env["cust_a"]
    cust_b = customer_env["cust_b"]

    # Invalid unique access token
    bad_tok = test_client.post(
        "/api/auth/customer/access",
        json={"access_token": "st-nonexistent-token-999"},
    )
    assert bad_tok.status_code == 401

    # Blank token -> 422
    blank_tok = test_client.post(
        "/api/auth/customer/access",
        json={"access_token": "   "},
    )
    assert blank_tok.status_code == 422

    # Valid email with another customer's access code -> 401
    wrong_code = test_client.post(
        "/api/auth/customer/login",
        json={
            "identifier": cust_a["email"],
            "access_code": cust_b["access_token"],
        },
    )
    assert wrong_code.status_code == 401

    # Unknown email -> 401
    unknown_id = test_client.post(
        "/api/auth/customer/login",
        json={
            "identifier": "nobody@example.in",
            "access_code": cust_a["access_token"],
        },
    )
    assert unknown_id.status_code == 401

    # Missing access_code -> 422
    missing_code = test_client.post(
        "/api/auth/customer/login",
        json={"identifier": cust_a["email"]},
    )
    assert missing_code.status_code == 422


def test_customer_me_and_verify_tokens(customer_env):
    test_client = customer_env["client"]
    cust_a = customer_env["cust_a"]

    auth = test_client.post(
        "/api/auth/customer/access",
        json={"access_token": cust_a["access_token"]},
    ).json()
    jwt_token = auth["access_token"]

    # Valid /customer/me and /customer/verify
    me_resp = test_client.get(
        "/api/auth/customer/me",
        headers={"Authorization": f"Bearer {jwt_token}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["customer"]["id"] == cust_a["id"]
    assert me_resp.json()["company"]["id"] == cust_a["company_id"]

    verify_resp = test_client.get(
        "/api/auth/customer/verify",
        headers={"Authorization": f"Bearer {jwt_token}"},
    )
    assert verify_resp.status_code == 200
    assert verify_resp.json()["authenticated"] is True
    assert verify_resp.json()["customer_id"] == cust_a["id"]

    # Missing token -> 401
    assert test_client.get("/api/auth/customer/me").status_code == 401
    assert test_client.get("/api/auth/customer/verify").status_code == 401

    # Tampered token -> 401
    assert (
        test_client.get(
            "/api/auth/customer/me",
            headers={"Authorization": f"Bearer {jwt_token}tamper"},
        ).status_code
        == 401
    )

    # Expired token -> 401
    expired_jwt = create_access_token(
        subject=cust_a["id"],
        role=UserRole.CUSTOMER,
        company_id=cust_a["company_id"],
        customer_id=cust_a["id"],
        email=cust_a["email"],
        expires_delta=timedelta(seconds=-10),
    )
    assert (
        test_client.get(
            "/api/auth/customer/me",
            headers={"Authorization": f"Bearer {expired_jwt}"},
        ).status_code
        == 401
    )
    assert (
        test_client.get(
            "/api/auth/customer/verify",
            headers={"Authorization": f"Bearer {expired_jwt}"},
        ).status_code
        == 401
    )


def test_customer_isolation_and_role_boundaries(customer_env):
    test_client = customer_env["client"]
    comp1 = customer_env["comp1"]
    cust_a = customer_env["cust_a"]
    cust_b = customer_env["cust_b"]
    cust_c = customer_env["cust_c"]

    auth_a = test_client.post(
        "/api/auth/customer/access",
        json={"access_token": cust_a["access_token"]},
    ).json()
    jwt_a = auth_a["access_token"]

    # Customer cannot access Company Admin endpoint
    admin_me = test_client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {jwt_a}"},
    )
    assert admin_me.status_code == 403

    # Company Admin cannot access Customer endpoints
    cust_me_with_admin = test_client.get(
        "/api/auth/customer/me",
        headers={"Authorization": f"Bearer {comp1['access_token']}"},
    )
    assert cust_me_with_admin.status_code == 403

    cust_verify_with_admin = test_client.get(
        "/api/auth/customer/verify",
        headers={"Authorization": f"Bearer {comp1['access_token']}"},
    )
    assert cust_verify_with_admin.status_code == 403

    # Forged cross-customer claim (subject=CUST-A claiming customer_id=CUST-B) -> 403
    forged_cross_cust = create_access_token(
        subject=cust_a["id"],
        role=UserRole.CUSTOMER,
        company_id=cust_a["company_id"],
        customer_id=cust_b["id"],
    )
    assert (
        test_client.get(
            "/api/auth/customer/me",
            headers={"Authorization": f"Bearer {forged_cross_cust}"},
        ).status_code
        == 403
    )

    # Direct ownership enforcement checks across customers and companies
    principal_a = decode_access_token(jwt_a)
    assert_customer_ownership(principal_a, cust_a["company_id"], cust_a["id"])

    with pytest.raises(HTTPException) as same_comp_other_cust:
        assert_customer_ownership(principal_a, cust_a["company_id"], cust_b["id"])
    assert same_comp_other_cust.value.status_code == 403

    with pytest.raises(HTTPException) as other_comp_other_cust:
        assert_customer_ownership(principal_a, cust_c["company_id"], cust_c["id"])
    assert other_comp_other_cust.value.status_code == 403
