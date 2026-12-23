import uuid

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.connection import get_engine
from app.main import app
from app.models.company import Company
from app.models.payment import MediaAsset
from app.services.storage_service import build_cloudinary_signature, storage_service

VALID_PNG = (
    b"\x89PNG\r\n\x1a\n"
    b"\x00\x00\x00\rIHDR"
    b"\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00"
    b"\x1f\x15\xc4\x89"
    b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4"
    b"\x00\x00\x00\x00IEND\xaeB`\x82"
)

VALID_PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"


def _unique_email(prefix: str) -> str:
    return f"{prefix}.{uuid.uuid4().hex[:10]}@suntrack-test.in"


@pytest.fixture
def cloudinary_env(monkeypatch):
    monkeypatch.setenv("CLOUDINARY_CLOUD_NAME", "suntrack-test-cloud")
    monkeypatch.setenv("CLOUDINARY_API_KEY", "cld_test_key_123")
    monkeypatch.setenv("CLOUDINARY_API_SECRET", "cld_test_secret_abc")
    get_settings.cache_clear()
    created_company_ids: list[str] = []

    with TestClient(app) as client:
        reg_a = client.post(
            "/api/auth/company/register",
            json={
                "company_name": "Cloud Alpha Solar",
                "owner_name": "Cloud Owner A",
                "email": _unique_email("cld_a"),
                "phone_number": "+91 98220 97101",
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
                "company_name": "Cloud Beta Solar",
                "owner_name": "Cloud Owner B",
                "email": _unique_email("cld_b"),
                "phone_number": "+91 98220 97102",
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


def test_cloudinary_folder_structure_signed_uploads_private_delivery_and_logos(
    cloudinary_env, monkeypatch
):
    client = cloudinary_env["client"]
    comp_a = cloudinary_env["comp_a"]
    comp_b = cloudinary_env["comp_b"]
    engine = cloudinary_env["engine"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {comp_b['access_token']}"}

    uploaded_calls = []

    async def fake_upload(self, *, category, company_id, item):
        folder_map = {
            "enquiries": "enquiries",
            "project_updates": "project_updates",
            "payment_proofs": "payment_proofs",
            "company_logos": "logos",
        }
        public_id = f"companies/{company_id}/{folder_map[category]}/{item.file_stem}"
        uploaded_calls.append(
            {
                "category": category,
                "company_id": company_id,
                "public_id": public_id,
                "delivery_type": item.delivery_type,
                "resource_type": item.resource_type,
            }
        )
        return {
            "public_id": public_id,
            "secure_url": f"https://res.cloudinary.com/suntrack-test-cloud/{item.resource_type}/{item.delivery_type}/v1/{public_id}{item.extension}",
            "bytes": item.bytes_size,
        }

    monkeypatch.setattr(type(storage_service), "_upload_single_to_cloudinary", fake_upload)

    # 1. Company Logo -> companies/{company_id}/logos, delivery_type="upload", public URL returned
    logo_res = client.post(
        "/api/company/settings/logo",
        headers=headers_a,
        files={"logo": ("brand.png", VALID_PNG, "image/png")},
    )
    assert logo_res.status_code == 200
    assert f"companies/{comp_a['company_id']}/logos/" in logo_res.json()["logo_url"]
    assert uploaded_calls[-1]["delivery_type"] == "upload"

    # Public company profile exposes logo_url cleanly
    pub_prof = client.get(f"/api/public/companies/{comp_a['company_id']}")
    assert pub_prof.status_code == 200
    assert pub_prof.json()["logo_url"] == logo_res.json()["logo_url"]

    # 2. Enquiry site photo -> companies/{company_id}/enquiries, delivery_type="authenticated"
    enq1 = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Cloud Cust One",
            "customer_contact": "9811180001",
            "customer_email": _unique_email("cldc1"),
            "site_location": "Pune",
            "site_address": "10 Baner, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "5",
        },
        files=[("photos", ("terrace.png", VALID_PNG, "image/png"))],
    ).json()
    enq2 = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Cloud Cust Two",
            "customer_contact": "9811180002",
            "customer_email": _unique_email("cldc2"),
            "site_location": "Pune",
            "site_address": "20 Wakad, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "4",
        },
    ).json()

    assert uploaded_calls[-1]["delivery_type"] == "authenticated"
    assert uploaded_calls[-1]["public_id"].startswith(
        f"companies/{comp_a['company_id']}/enquiries/"
    )
    # Returned path must NOT leak unsigned public cloudinary URL
    photo_access_url = enq1["photos"][0]
    assert photo_access_url.startswith(f"/api/uploads/enquiries/{comp_a['company_id']}/")

    # Verify DB MediaAsset metadata row
    with engine.begin() as conn:
        asset_row = conn.execute(
            select(
                MediaAsset.storage_provider,
                MediaAsset.delivery_type,
                MediaAsset.public_id,
                MediaAsset.bytes_size,
            ).where(MediaAsset.access_url == photo_access_url)
        ).one()
    assert asset_row[0] == "cloudinary"
    assert asset_row[1] == "authenticated"
    assert asset_row[2].startswith(f"companies/{comp_a['company_id']}/enquiries/")
    assert asset_row[3] == len(VALID_PNG)

    c1_jwt = client.post("/api/auth/customer/access", json={"access_token": enq1["access_token"]}).json()["access_token"]
    c2_jwt = client.post("/api/auth/customer/access", json={"access_token": enq2["access_token"]}).json()["access_token"]
    c1_headers = {"Authorization": f"Bearer {c1_jwt}"}
    c2_headers = {"Authorization": f"Bearer {c2_jwt}"}

    # Signed URL endpoint enforces strict company & customer authorization
    assert client.get(f"{photo_access_url}/signed-url").status_code == 401
    assert client.get(f"{photo_access_url}/signed-url", headers=headers_b).status_code == 403
    assert client.get(f"{photo_access_url}/signed-url", headers=c2_headers).status_code == 403

    signed_admin = client.get(f"{photo_access_url}/signed-url", headers=headers_a)
    assert signed_admin.status_code == 200
    signed_data = signed_admin.json()
    assert "api.cloudinary.com/v1_1/suntrack-test-cloud/image/download" in signed_data["signed_url"]
    assert "expires_at=" in signed_data["signed_url"]
    assert "signature=" in signed_data["signed_url"]
    assert "type=authenticated" in signed_data["signed_url"]

    signed_cust = client.get(f"{photo_access_url}/signed-url", headers=c1_headers)
    assert signed_cust.status_code == 200

    # Authenticated proxy fetch streams bytes from signed Cloudinary download URL
    class FakeRemoteResp:
        status_code = 200
        content = VALID_PNG

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url):
            assert "signature=" in url
            return FakeRemoteResp()

    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)
    stream_res = client.get(photo_access_url, headers=c1_headers)
    assert stream_res.status_code == 200
    assert stream_res.content == VALID_PNG
    assert stream_res.headers.get("cache-control") == "private, no-store"

    # 3. Project updates PDF & Payment proofs folders verified
    prj = client.post(
        "/api/company/projects",
        headers=headers_a,
        json={
            "customer_id": enq1["customer_id"],
            "name": "Cloud Project 5kW",
            "system_capacity": 5.0,
            "start_date": "2026-12-20",
            "expected_completion": "2027-01-15",
        },
    ).json()
    upd = client.post(
        f"/api/company/projects/{prj['id']}/updates",
        headers=headers_a,
        data={"title": "SLD Uploaded"},
        files=[("attachments", ("sld.pdf", VALID_PDF, "application/pdf"))],
    )
    assert upd.status_code == 201
    assert uploaded_calls[-1]["resource_type"] == "raw"
    assert uploaded_calls[-1]["public_id"].startswith(
        f"companies/{comp_a['company_id']}/project_updates/"
    )

    pay = client.post(
        "/api/company/payments",
        headers=headers_a,
        json={
            "customer_id": enq1["customer_id"],
            "description": "Cloud Booking",
            "amount": 25000,
            "due_date": "2026-12-30",
        },
    ).json()
    proof = client.post(
        f"/api/customer/payments/{pay['id']}/submit-proof",
        headers=c1_headers,
        data={"paid_amount": "25000", "payment_method": "UPI", "transaction_ref": "UTRCLD"},
        files=[("proof", ("upi.png", VALID_PNG, "image/png"))],
    )
    assert proof.status_code == 200
    assert uploaded_calls[-1]["public_id"].startswith(
        f"companies/{comp_a['company_id']}/payment_proofs/"
    )


def test_cloudinary_signature_format_and_failure_cleanup(cloudinary_env, monkeypatch):
    client = cloudinary_env["client"]
    comp_a = cloudinary_env["comp_a"]
    engine = cloudinary_env["engine"]
    headers_a = {"Authorization": f"Bearer {comp_a['access_token']}"}

    # Verify Cloudinary signature determinism
    sig1 = build_cloudinary_signature(
        {"folder": "companies/c1/enquiries", "public_id": "abc", "timestamp": 1700000000, "type": "authenticated"},
        "my_secret",
    )
    sig2 = build_cloudinary_signature(
        {"type": "authenticated", "timestamp": 1700000000, "public_id": "abc", "folder": "companies/c1/enquiries", "file": "ignored"},
        "my_secret",
    )
    assert sig1 == sig2
    assert len(sig1) == 64

    # 1. Timeout handling via real _upload_single_to_cloudinary returns 504 gracefully
    class TimeoutAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def post(self, *args, **kwargs):
            raise httpx.ReadTimeout("Cloudinary upload timeout")

    monkeypatch.setattr(httpx, "AsyncClient", TimeoutAsyncClient)
    timeout_res = client.post(
        "/api/company/settings/logo",
        headers=headers_a,
        files={"logo": ("logo.png", VALID_PNG, "image/png")},
    )
    assert timeout_res.status_code == 504

    # 2. Partial multi-file upload failure destroys already-uploaded assets via real upload loop
    destroyed = []
    call_idx = {"n": 0}

    class PartialFailAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def post(self, url, *, data=None, files=None):
            if url.endswith("/destroy"):
                destroyed.append((data["public_id"], data["type"]))
                return httpx.Response(200, json={"result": "ok"})
            call_idx["n"] += 1
            if call_idx["n"] == 1:
                assert data["folder"] == f"companies/{comp_a['company_id']}/enquiries"
                assert data["type"] == "authenticated"
                assert len(data["signature"]) == 64
                pub_id = f"{data['folder']}/{data['public_id']}"
                return httpx.Response(
                    200,
                    json={
                        "public_id": pub_id,
                        "secure_url": f"https://res.cloudinary.com/suntrack-test-cloud/image/authenticated/v1/{pub_id}.png",
                        "bytes": len(VALID_PNG),
                    },
                )
            raise httpx.ConnectError("Second upload failed")

    monkeypatch.setattr(httpx, "AsyncClient", PartialFailAsyncClient)

    fail_res = client.post(
        "/api/public/enquiries",
        data={
            "company_id": comp_a["company_id"],
            "customer_name": "Cleanup User",
            "customer_contact": "9811180088",
            "customer_email": _unique_email("cldfail"),
            "site_location": "Pune",
            "site_address": "99 Baner, Pune",
            "solar_requirement": "Residential",
            "system_capacity": "3",
        },
        files=[
            ("photos", ("first.png", VALID_PNG, "image/png")),
            ("photos", ("second.png", VALID_PNG, "image/png")),
        ],
    )
    assert fail_res.status_code == 502
    assert len(destroyed) == 1
    assert destroyed[0][0].startswith(f"companies/{comp_a['company_id']}/enquiries/")
    assert destroyed[0][1] == "authenticated"

    # 3. DB commit failure destroys Cloudinary upload & rolls back MediaAsset row
    destroyed_sync = []

    class SuccessUploadAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def post(self, url, *, data=None, files=None):
            pub_id = f"{data['folder']}/{data['public_id']}"
            return httpx.Response(
                200,
                json={
                    "public_id": pub_id,
                    "secure_url": f"https://res.cloudinary.com/suntrack-test-cloud/image/authenticated/v1/{pub_id}.png",
                    "bytes": len(VALID_PNG),
                },
            )

    def fake_destroy_sync(self, *, public_id, resource_type, delivery_type):
        destroyed_sync.append((public_id, resource_type, delivery_type))

    monkeypatch.setattr(httpx, "AsyncClient", SuccessUploadAsyncClient)
    monkeypatch.setattr(type(storage_service), "_destroy_cloudinary_asset_sync", fake_destroy_sync)

    original_commit = Session.commit

    def fail_commit(self):
        raise RuntimeError("Simulated DB commit crash")

    monkeypatch.setattr(Session, "commit", fail_commit)
    with pytest.raises(RuntimeError, match="Simulated DB commit crash"):
        client.post(
            "/api/public/enquiries",
            data={
                "company_id": comp_a["company_id"],
                "customer_name": "DB Rollback Cloudinary",
                "customer_contact": "9811180099",
                "customer_email": _unique_email("cldrb"),
                "site_location": "Pune",
                "site_address": "100 Baner, Pune",
                "solar_requirement": "Residential",
                "system_capacity": "4",
            },
            files=[("photos", ("rb.png", VALID_PNG, "image/png"))],
        )
    monkeypatch.setattr(Session, "commit", original_commit)

    assert len(destroyed_sync) == 1
    with engine.begin() as conn:
        rows = conn.execute(
            select(MediaAsset.id).where(MediaAsset.company_id == comp_a["company_id"])
        ).all()
    assert rows == []
