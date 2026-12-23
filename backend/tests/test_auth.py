from datetime import timedelta
import uuid

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.security import (
    UserRole,
    assert_company_ownership,
    create_access_token,
    decode_access_token,
    verify_password,
)
from app.database.connection import get_engine
from app.main import app
from app.models.company import Company, CompanyUser


@pytest.fixture
def client():
    created_company_ids: list[str] = []
    with TestClient(app) as test_client:
        yield test_client, created_company_ids

    # Clean up only rows created by this test run (preserve any pre-existing DB data)
    if created_company_ids:
        engine = get_engine()
        if engine is not None:
            with engine.begin() as conn:
                conn.execute(
                    delete(Company).where(Company.id.in_(created_company_ids))
                )


def _unique_email(prefix: str) -> str:
    return f"{prefix}.{uuid.uuid4().hex[:10]}@suntrack-test.in"


def _register_payload(email: str, company_name: str = "Aditya Solar Energy Pvt Ltd"):
    return {
        "company_name": company_name,
        "owner_name": "Suresh Verma",
        "email": email,
        "phone_number": "+91 98230 11223",
        "password": "SolarStrong#2026",
        "business_address": "102, Green Park Road, Baner, Pune, Maharashtra 411045",
    }


def test_health_and_readiness_preserved(client):
    test_client, _ = client
    root = test_client.get("/")
    assert root.status_code == 200
    assert root.json()["status"] == "running"

    health = test_client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["database"] == "connected"

    ready = test_client.get("/api/ready")
    assert ready.status_code == 200
    assert ready.json()["ready"] is True
    assert ready.json()["database"] == "connected"


def test_company_registration_success_and_no_plaintext_password(client):
    test_client, created_ids = client
    email = _unique_email("reg")
    payload = _register_payload(email)

    resp = test_client.post("/api/auth/company/register", json=payload)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    created_ids.append(body["company_id"])

    assert body["token_type"] == "bearer"
    assert body["role"] == "company_admin"
    assert body["company_id"].startswith("comp-")
    assert body["user"]["email"] == email
    assert body["company"]["name"] == payload["company_name"]
    assert "password_hash" not in body["user"]
    assert "password" not in body["user"]

    principal = decode_access_token(body["access_token"])
    assert principal.role == UserRole.COMPANY_ADMIN
    assert principal.company_id == body["company_id"]
    assert principal.subject == body["user"]["id"]

    # Confirm password is stored hashed in PostgreSQL, never plaintext
    engine = get_engine()
    assert engine is not None
    with engine.connect() as conn:
        stored_hash = conn.execute(
            select(CompanyUser.password_hash).where(CompanyUser.email == email)
        ).scalar_one()
    assert stored_hash != payload["password"]
    assert stored_hash.startswith("$2")
    assert verify_password(payload["password"], stored_hash)


def test_duplicate_email_registration_rejected(client):
    test_client, created_ids = client
    email = _unique_email("dup")
    payload = _register_payload(email)

    first = test_client.post("/api/auth/company/register", json=payload)
    assert first.status_code == 201
    created_ids.append(first.json()["company_id"])

    dup_same = test_client.post("/api/auth/company/register", json=payload)
    assert dup_same.status_code == 409

    dup_case = test_client.post(
        "/api/auth/company/register",
        json={**payload, "email": email.upper()},
    )
    assert dup_case.status_code == 409


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"company_name": "Solar Co"},  # missing required fields
        {
            "company_name": "Solar Co",
            "owner_name": "Owner",
            "email": "not-an-email",
            "phone_number": "+91 98230 11223",
            "password": "Password123",
            "business_address": "10 MG Road, Pune",
        },
        {
            "company_name": "   ",
            "owner_name": "Owner",
            "email": "valid@example.in",
            "phone_number": "+91 98230 11223",
            "password": "Password123",
            "business_address": "10 MG Road, Pune",
        },
        {
            "company_name": "Solar Co",
            "owner_name": "Owner",
            "email": "valid@example.in",
            "phone_number": "12345",
            "password": "Password123",
            "business_address": "10 MG Road, Pune",
        },
        {
            "company_name": "Solar Co",
            "owner_name": "Owner",
            "email": "valid@example.in",
            "phone_number": "+91 98230 11223",
            "password": "123",
            "business_address": "10 MG Road, Pune",
        },
    ],
)
def test_registration_validation_errors(client, bad_payload):
    test_client, _ = client
    resp = test_client.post("/api/auth/company/register", json=bad_payload)
    assert resp.status_code == 422


def test_company_login_success_and_wrong_password(client):
    test_client, created_ids = client
    email = _unique_email("login")
    payload = _register_payload(email, "Kiran Solar Systems")

    reg = test_client.post("/api/auth/company/register", json=payload)
    assert reg.status_code == 201
    created_ids.append(reg.json()["company_id"])

    ok = test_client.post(
        "/api/auth/company/login",
        json={"email": email.upper(), "password": payload["password"]},
    )
    assert ok.status_code == 200
    login_body = ok.json()
    assert login_body["company_id"] == reg.json()["company_id"]
    assert login_body["role"] == "company_admin"
    assert "password_hash" not in login_body["user"]

    wrong_pw = test_client.post(
        "/api/auth/company/login",
        json={"email": email, "password": "WrongPassword!"},
    )
    assert wrong_pw.status_code == 401

    unknown_email = test_client.post(
        "/api/auth/company/login",
        json={"email": _unique_email("missing"), "password": payload["password"]},
    )
    assert unknown_email.status_code == 401


def test_me_endpoint_valid_invalid_expired_and_role_tokens(client):
    test_client, created_ids = client
    email = _unique_email("me")
    reg = test_client.post(
        "/api/auth/company/register",
        json=_register_payload(email, "Sahyadri Solar"),
    )
    assert reg.status_code == 201
    reg_body = reg.json()
    created_ids.append(reg_body["company_id"])

    # Valid JWT
    me_ok = test_client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {reg_body['access_token']}"},
    )
    assert me_ok.status_code == 200
    me_data = me_ok.json()
    assert me_data["company_id"] == reg_body["company_id"]
    assert me_data["user"]["email"] == email
    assert me_data["company"]["name"] == "Sahyadri Solar"
    assert "password_hash" not in me_data["user"]

    # Missing token
    assert test_client.get("/api/auth/me").status_code == 401

    # Invalid / tampered token
    bad = test_client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {reg_body['access_token']}tampered"},
    )
    assert bad.status_code == 401

    # Expired token
    expired_token = create_access_token(
        subject=reg_body["user"]["id"],
        role=UserRole.COMPANY_ADMIN,
        company_id=reg_body["company_id"],
        email=email,
        expires_delta=timedelta(seconds=-10),
    )
    expired = test_client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert expired.status_code == 401

    # Customer token rejected on Company Admin endpoint
    customer_token = create_access_token(
        subject="CUST-999",
        role=UserRole.CUSTOMER,
        company_id=reg_body["company_id"],
        customer_id="CUST-999",
    )
    cust_resp = test_client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {customer_token}"},
    )
    assert cust_resp.status_code == 403


def test_company_a_cannot_access_company_b_resources(client):
    test_client, created_ids = client

    reg_a = test_client.post(
        "/api/auth/company/register",
        json=_register_payload(_unique_email("compa"), "Company Alpha Solar"),
    ).json()
    created_ids.append(reg_a["company_id"])

    reg_b = test_client.post(
        "/api/auth/company/register",
        json=_register_payload(_unique_email("compb"), "Company Beta Solar"),
    ).json()
    created_ids.append(reg_b["company_id"])

    assert reg_a["company_id"] != reg_b["company_id"]

    # Company A /me returns strictly Company A, never Company B
    me_a = test_client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {reg_a['access_token']}"},
    )
    assert me_a.status_code == 200
    assert me_a.json()["company"]["id"] == reg_a["company_id"]
    assert me_a.json()["company"]["name"] == "Company Alpha Solar"

    # Mismatched company_id claim (Admin A claiming Company B's company_id) -> 403 Forbidden
    forged_cross_tenant = create_access_token(
        subject=reg_a["user"]["id"],
        role=UserRole.COMPANY_ADMIN,
        company_id=reg_b["company_id"],
        email=reg_a["user"]["email"],
    )
    cross_resp = test_client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {forged_cross_tenant}"},
    )
    assert cross_resp.status_code == 403

    # Direct ownership guard check
    principal_a = decode_access_token(reg_a["access_token"])
    with pytest.raises(HTTPException) as exc_info:
        assert_company_ownership(principal_a, reg_b["company_id"])
    assert exc_info.value.status_code == 403
