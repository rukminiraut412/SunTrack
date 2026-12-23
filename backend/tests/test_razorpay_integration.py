import hashlib
import hmac
import json
import uuid

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.config import get_settings
from app.database.connection import get_engine
from app.main import app
from app.models.company import Company, CompanyPaymentSettings
from app.services.payment_gateway import payment_gateway


def _unique_email(prefix: str) -> str:
    return f"{prefix}.{uuid.uuid4().hex[:10]}@suntrack-test.in"


def _sign_checkout(secret: str, order_id: str, payment_id: str) -> str:
    msg = f"{order_id}|{payment_id}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def _sign_webhook(secret: str, raw_body: bytes) -> str:
    return hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()


@pytest.fixture
def razorpay_env(monkeypatch):
    monkeypatch.setenv("RAZORPAY_ENCRYPTION_KEY", Fernet.generate_key().decode("utf-8"))
    get_settings.cache_clear()
    created_company_ids: list[str] = []

    with TestClient(app) as client:
        reg_a = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "Razor Alpha Solar",
                "owner_name": "Rajesh Alpha",
                "email": _unique_email("rzp_a"),
                "phone_number": "+91 98220 96101",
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
                "company_name": "Razor Beta Solar",
                "owner_name": "Priya Beta",
                "email": _unique_email("rzp_b"),
                "phone_number": "+91 98220 96102",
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
            yield {"client": client, "comp_a": comp_a, "comp_b": comp_b, "engine": engine}
        finally:
            get_settings.cache_clear()
            with engine.begin() as conn:
                conn.execute(delete(Company).where(Company.id.in_(created_company_ids)))


def test_company_razorpay_credentials_encryption_modes_and_masking(razorpay_env):
    client = razorpay_env["client"]
    comp_a = razorpay_env["comp_a"]
    comp_b = razorpay_env["comp_b"]
    engine = razorpay_env["engine"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {comp_b['access_token']}"}

    # Wrong mode prefix rejected
    bad_prefix = client.put(
        "/api/company/settings/razorpay",
        headers=headers_a,
        json={"test_key_id": "rzp_live_wrongprefix"},
    )
    assert bad_prefix.status_code == 400

    # Cannot enable live mode without live credentials
    bad_enable = client.put(
        "/api/company/settings/razorpay",
        headers=headers_a,
        json={"razorpay_mode": "live", "razorpay_enabled": True},
    )
    assert bad_enable.status_code == 400

    secret_val = "secret_alpha_test_987654321"
    webhook_val = "whsec_alpha_test_123456"
    save_res = client.put(
        "/api/company/settings/razorpay",
        headers=headers_a,
        json={
            "razorpay_enabled": True,
            "razorpay_mode": "test",
            "test_key_id": "rzp_test_ALPHA123456",
            "test_key_secret": secret_val,
            "test_webhook_secret": webhook_val,
        },
    )
    assert save_res.status_code == 200
    body = save_res.json()
    assert body["razorpay_enabled"] is True
    assert body["razorpay_mode"] == "test"
    assert body["test_key_id"] == "rzp_test_ALPHA123456"
    assert body["has_test_key_secret"] is True
    assert body["has_test_webhook_secret"] is True
    assert secret_val not in json.dumps(body)
    assert webhook_val not in json.dumps(body)

    # Verify DB stores encrypted ciphertext, never plaintext secret
    with engine.begin() as conn:
        row = conn.execute(
            select(
                CompanyPaymentSettings.razorpay_test_key_secret_enc,
                CompanyPaymentSettings.razorpay_test_webhook_secret_enc,
            ).where(CompanyPaymentSettings.company_id == comp_a["company_id"])
        ).one()
    assert row[0].startswith("enc:v1:")
    assert secret_val not in row[0]
    assert row[1].startswith("enc:v1:")
    assert webhook_val not in row[1]

    # Gateway status is isolated per company
    gw_a = client.get("/api/company/payments/gateway/status", headers=headers_a).json()
    gw_b = client.get("/api/company/payments/gateway/status", headers=headers_b).json()
    assert gw_a["configured"] is True
    assert gw_a["key_id"] == "rzp_test_ALPHA123456"
    assert gw_b["configured"] is False


def test_razorpay_order_checkout_tampering_and_signature_verification(razorpay_env, monkeypatch):
    client = razorpay_env["client"]
    comp_a = razorpay_env["comp_a"]
    comp_b = razorpay_env["comp_b"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {comp_b['access_token']}"}

    key_secret_a = "secret_alpha_checkout_key"
    client.put(
        "/api/company/settings/razorpay",
        headers=headers_a,
        json={
            "razorpay_enabled": True,
            "razorpay_mode": "test",
            "test_key_id": "rzp_test_ALPHACHECKOUT",
            "test_key_secret": key_secret_a,
            "test_webhook_secret": "whsec_alpha_chk",
        },
    )

    enq_a = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Razor Cust A",
            "customer_contact": "9811170001",
            "customer_email": _unique_email("rc_a"),
            "site_location": "Pune",
            "site_address": "10 Baner, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "5",
        },
    ).json()
    enq_b = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_b["company_id"],
            "customer_name": "Razor Cust B",
            "customer_contact": "9811170002",
            "customer_email": _unique_email("rc_b"),
            "site_location": "Mumbai",
            "site_address": "20 Juhu, Mumbai",
            "solar_requirement": "Residential",
            "system_capacity": "5",
        },
    ).json()

    ca_jwt = client.post("/api/auth/customer/access", json={"access_token": enq_a["access_token"]}).json()["access_token"]
    cb_jwt = client.post("/api/auth/customer/access", json={"access_token": enq_b["access_token"]}).json()["access_token"]
    ca_headers = {"Authorization": f"Bearer {ca_jwt}"}
    cb_headers = {"Authorization": f"Bearer {cb_jwt}"}

    pay_a = client.post(
        "/api/company/payments",
        headers=headers_a,
        json={
            "customer_id": enq_a["customer_id"],
            "description": "Booking Deposit",
            "amount": 50000,
            "due_date": "2026-12-30",
        },
    ).json()

    pay_b = client.post(
        "/api/company/payments",
        headers=headers_b,
        json={
            "customer_id": enq_b["customer_id"],
            "description": "Beta Booking",
            "amount": 30000,
            "due_date": "2026-12-30",
        },
    ).json()

    # Customer portal gateway status is scoped per company and exposes public key_id only
    gw_ca = client.get("/api/customer/payments/gateway/status", headers=ca_headers)
    gw_cb = client.get("/api/customer/payments/gateway/status", headers=cb_headers)
    assert gw_ca.status_code == 200
    assert gw_ca.json()["configured"] is True
    assert gw_ca.json()["key_id"] == "rzp_test_ALPHACHECKOUT"
    assert key_secret_a not in json.dumps(gw_ca.json())
    assert gw_cb.status_code == 200
    assert gw_cb.json()["configured"] is False

    # Company B has no Razorpay configured -> 501
    assert client.post(f"/api/customer/payments/{pay_b['id']}/razorpay/order", headers=cb_headers).status_code == 501

    seen_creds = []

    def fake_create_order(creds, *, amount_paise, currency, receipt, notes):
        seen_creds.append((creds.company_id, creds.key_id, creds.key_secret))
        return {
            "id": "order_RZP_A_001",
            "amount": amount_paise,
            "currency": currency,
            "status": "created",
        }

    monkeypatch.setattr(payment_gateway, "create_remote_order", fake_create_order)

    # Customer B cannot create an order for Customer A's payment
    assert client.post(f"/api/customer/payments/{pay_a['id']}/razorpay/order", headers=cb_headers).status_code == 403

    order_resp = client.post(f"/api/customer/payments/{pay_a['id']}/razorpay/order", headers=ca_headers)
    assert order_resp.status_code == 200
    order_data = order_resp.json()
    assert order_data["order_id"] == "order_RZP_A_001"
    assert order_data["key_id"] == "rzp_test_ALPHACHECKOUT"
    assert order_data["amount_paise"] == 5000000
    assert key_secret_a not in json.dumps(order_data)
    assert seen_creds[0][0] == comp_a["company_id"]

    # 1. Invalid HMAC signature rejected -> paid_amount stays 0
    bad_sig = client.post(
        f"/api/customer/payments/{pay_a['id']}/razorpay/verify",
        headers=ca_headers,
        json={
            "razorpay_order_id": "order_RZP_A_001",
            "razorpay_payment_id": "pay_RZP_A_001",
            "razorpay_signature": "deadbeef" * 8,
        },
    )
    assert bad_sig.status_code == 400
    assert client.get("/api/company/payments/overview", headers=headers_a).json()["total_amount_received"] == 0.0

    # 2. Tampered amount from Razorpay rejected -> paid_amount stays 0
    valid_sig = _sign_checkout(key_secret_a, "order_RZP_A_001", "pay_RZP_A_001")
    monkeypatch.setattr(
        payment_gateway,
        "fetch_remote_payment",
        lambda creds, pid: {
            "id": pid,
            "order_id": "order_RZP_A_001",
            "amount": 100,  # Tampered: 1 INR instead of 50000 INR!
            "currency": "INR",
            "status": "captured",
            "method": "upi",
            "notes": {"company_id": comp_a["company_id"]},
        },
    )
    tampered = client.post(
        f"/api/customer/payments/{pay_a['id']}/razorpay/verify",
        headers=ca_headers,
        json={
            "razorpay_order_id": "order_RZP_A_001",
            "razorpay_payment_id": "pay_RZP_A_001",
            "razorpay_signature": valid_sig,
        },
    )
    assert tampered.status_code == 400
    assert client.get("/api/company/payments/overview", headers=headers_a).json()["total_amount_received"] == 0.0

    # 3. Non-captured status ('authorized') NOT credited
    monkeypatch.setattr(
        payment_gateway,
        "fetch_remote_payment",
        lambda creds, pid: {
            "id": pid,
            "order_id": "order_RZP_A_001",
            "amount": 5000000,
            "currency": "INR",
            "status": "authorized",
            "method": "card",
        },
    )
    not_captured = client.post(
        f"/api/customer/payments/{pay_a['id']}/razorpay/verify",
        headers=ca_headers,
        json={
            "razorpay_order_id": "order_RZP_A_001",
            "razorpay_payment_id": "pay_RZP_A_001",
            "razorpay_signature": valid_sig,
        },
    )
    assert not_captured.status_code == 400
    assert client.get("/api/company/payments/overview", headers=headers_a).json()["total_amount_received"] == 0.0

    # 4. Valid captured payment succeeds and is idempotent on repeat verify
    monkeypatch.setattr(
        payment_gateway,
        "fetch_remote_payment",
        lambda creds, pid: {
            "id": pid,
            "order_id": "order_RZP_A_001",
            "amount": 5000000,
            "currency": "INR",
            "status": "captured",
            "method": "upi",
            "notes": {
                "company_id": comp_a["company_id"],
                "customer_id": enq_a["customer_id"],
                "payment_id": pay_a["id"],
            },
        },
    )
    ok_res = client.post(
        f"/api/customer/payments/{pay_a['id']}/razorpay/verify",
        headers=ca_headers,
        json={
            "razorpay_order_id": "order_RZP_A_001",
            "razorpay_payment_id": "pay_RZP_A_001",
            "razorpay_signature": valid_sig,
        },
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["status"] == "Paid"
    assert ok_res.json()["paid_amount"] == 50000.0
    assert ok_res.json()["receipt_number"].startswith("RCPT-")
    assert client.get("/api/company/payments/overview", headers=headers_a).json()["total_amount_received"] == 50000.0

    # Repeat verification does NOT double credit
    repeat_res = client.post(
        f"/api/customer/payments/{pay_a['id']}/razorpay/verify",
        headers=ca_headers,
        json={
            "razorpay_order_id": "order_RZP_A_001",
            "razorpay_payment_id": "pay_RZP_A_001",
            "razorpay_signature": valid_sig,
        },
    )
    assert repeat_res.status_code == 200
    assert repeat_res.json()["paid_amount"] == 50000.0


def test_razorpay_webhooks_signature_events_and_idempotency(razorpay_env, monkeypatch):
    client = razorpay_env["client"]
    comp_a = razorpay_env["comp_a"]
    comp_b = razorpay_env["comp_b"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {comp_b['access_token']}"}

    wh_secret_a = "whsec_company_alpha_only"
    client.put(
        "/api/company/settings/razorpay",
        headers=headers_a,
        json={
            "razorpay_enabled": True,
            "razorpay_mode": "live",
            "live_key_id": "rzp_live_ALPHA999",
            "live_key_secret": "live_sec_alpha",
            "live_webhook_secret": wh_secret_a,
        },
    )
    client.put(
        "/api/company/settings/razorpay",
        headers=headers_b,
        json={
            "razorpay_enabled": True,
            "razorpay_mode": "test",
            "test_key_id": "rzp_test_BETA999",
            "test_key_secret": "test_sec_beta",
            "test_webhook_secret": "whsec_company_beta_other",
        },
    )

    enq_a = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Webhook Cust A",
            "customer_contact": "9811170099",
            "customer_email": _unique_email("wh_a"),
            "site_location": "Pune",
            "site_address": "88 Kothrud, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "5",
        },
    ).json()
    ca_jwt = client.post("/api/auth/customer/access", json={"access_token": enq_a["access_token"]}).json()["access_token"]
    ca_headers = {"Authorization": f"Bearer {ca_jwt}"}

    pay_fail = client.post(
        "/api/company/payments",
        headers=headers_a,
        json={
            "customer_id": enq_a["customer_id"],
            "description": "Milestone Fail Then Capture",
            "amount": 20000,
            "due_date": "2026-12-30",
        },
    ).json()

    counter = {"n": 0}

    def fake_create(creds, *, amount_paise, currency, receipt, notes):
        counter["n"] += 1
        return {
            "id": f"order_WH_{counter['n']}",
            "amount": amount_paise,
            "currency": currency,
            "status": "created",
        }

    monkeypatch.setattr(payment_gateway, "create_remote_order", fake_create)
    ord_res = client.post(f"/api/customer/payments/{pay_fail['id']}/razorpay/order", headers=ca_headers).json()
    assert ord_res["mode"] == "live"
    assert ord_res["order_id"] == "order_WH_1"

    # 1. Invalid webhook signature rejected (401)
    cap_payload = json.dumps(
        {
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_WH_CAP_1",
                        "order_id": "order_WH_1",
                        "amount": 2000000,
                        "currency": "INR",
                        "status": "captured",
                        "method": "netbanking",
                    }
                }
            },
        }
    ).encode("utf-8")

    assert (
        client.post(
            "/api/webhooks/razorpay",
            content=cap_payload,
            headers={"X-Razorpay-Signature": "wrongsig", "X-Razorpay-Event-Id": "evt_1"},
        ).status_code
        == 401
    )

    # Cross-company webhook route mismatch blocked (403)
    assert (
        client.post(
            f"/api/webhooks/razorpay/{comp_b['company_id']}",
            content=cap_payload,
            headers={"X-Razorpay-Signature": _sign_webhook(wh_secret_a, cap_payload), "X-Razorpay-Event-Id": "evt_1"},
        ).status_code
        == 403
    )

    # 2. Failed event first -> marks Failed without crediting received amount
    fail_payload = json.dumps(
        {
            "event": "payment.failed",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_WH_FAIL_1",
                        "order_id": "order_WH_1",
                        "amount": 2000000,
                        "currency": "INR",
                        "status": "failed",
                        "method": "upi",
                        "error_description": "Customer cancelled UPI pin",
                    }
                }
            },
        }
    ).encode("utf-8")
    fail_res = client.post(
        "/api/webhooks/razorpay",
        content=fail_payload,
        headers={"X-Razorpay-Signature": _sign_webhook(wh_secret_a, fail_payload), "X-Razorpay-Event-Id": "evt_fail_1"},
    )
    assert fail_res.status_code == 200
    assert fail_res.json()["status"] == "processed"
    assert client.get(f"/api/company/payments/{pay_fail['id']}", headers=headers_a).json()["status"] == "Failed"
    assert client.get("/api/company/payments/overview", headers=headers_a).json()["total_amount_received"] == 0.0

    # 3. Valid payment.captured webhook settles payment
    cap_sig = _sign_webhook(wh_secret_a, cap_payload)
    cap_res = client.post(
        f"/api/webhooks/razorpay/{comp_a['company_id']}",
        content=cap_payload,
        headers={"X-Razorpay-Signature": cap_sig, "X-Razorpay-Event-Id": "evt_cap_1"},
    )
    assert cap_res.status_code == 200
    assert cap_res.json()["status"] == "processed"
    assert client.get("/api/company/payments/overview", headers=headers_a).json()["total_amount_received"] == 20000.0

    # 4. Duplicate webhook delivery (and order.paid for same payment/order) stays idempotent
    dup_res = client.post(
        f"/api/webhooks/razorpay/{comp_a['company_id']}",
        content=cap_payload,
        headers={"X-Razorpay-Signature": cap_sig, "X-Razorpay-Event-Id": "evt_cap_1"},
    )
    assert dup_res.status_code == 200
    assert dup_res.json()["status"] == "duplicate_ignored"

    order_paid_payload = json.dumps(
        {
            "event": "order.paid",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_WH_CAP_1",
                        "order_id": "order_WH_1",
                        "amount": 2000000,
                        "currency": "INR",
                        "status": "captured",
                        "method": "netbanking",
                    }
                },
                "order": {"entity": {"id": "order_WH_1", "amount_paid": 2000000, "currency": "INR"}},
            },
        }
    ).encode("utf-8")
    order_paid_res = client.post(
        "/api/webhooks/razorpay",
        content=order_paid_payload,
        headers={"X-Razorpay-Signature": _sign_webhook(wh_secret_a, order_paid_payload), "X-Razorpay-Event-Id": "evt_order_paid_1"},
    )
    assert order_paid_res.status_code == 200
    # Total received must remain exactly 20000.0 (never doubled!)
    assert client.get("/api/company/payments/overview", headers=headers_a).json()["total_amount_received"] == 20000.0
