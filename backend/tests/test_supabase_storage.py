"""Tests for Supabase Storage configuration, RLS error mapping, and synthetic image upload."""

from __future__ import annotations

import base64
import json
import logging

import httpx
from fastapi.testclient import TestClient

from backend.config import Settings, classify_supabase_key, is_privileged_supabase_key
from backend.database.repository import SupabasePrescriptionRepository
from backend.main import create_app


def _make_fake_jwt(role: str) -> str:
    header = base64.urlsafe_b64encode(b'{"alg":"HS256","typ":"JWT"}').decode("ascii").rstrip("=")
    payload = (
        base64.urlsafe_b64encode(json.dumps({"role": role, "iss": "supabase"}).encode("utf-8"))
        .decode("ascii")
        .rstrip("=")
    )
    return f"{header}.{payload}.signature"


def test_settings_strip_whitespace_and_never_fallback_to_anon_key() -> None:
    settings = Settings(
        supabase_url="  https://example.supabase.co/  ",
        supabase_anon_key="  sb_publishable_anon_only  ",
        supabase_service_role_key="   ",
        supabase_storage_bucket="  prescriptions  ",
    )
    assert settings.supabase_url == "https://example.supabase.co"
    assert settings.supabase_storage_bucket == "prescriptions"
    assert settings.supabase_api_key == ""
    assert settings.supabase_enabled is False


def test_supabase_key_classification_and_safe_diagnostics(caplog) -> None:
    secret_key = "sb_secret_unit_test_secret_value_12345"
    publishable_key = "sb_publishable_unit_test_pub_value_12345"
    service_jwt = _make_fake_jwt("service_role")
    anon_jwt = _make_fake_jwt("anon")

    assert classify_supabase_key(secret_key) == "secret"
    assert is_privileged_supabase_key(secret_key) is True
    assert classify_supabase_key(service_jwt) == "service_role_jwt"
    assert is_privileged_supabase_key(service_jwt) is True

    assert classify_supabase_key(publishable_key) == "publishable"
    assert is_privileged_supabase_key(publishable_key) is False
    assert classify_supabase_key(anon_jwt) == "anon_jwt"
    assert is_privileged_supabase_key(anon_jwt) is False

    settings = Settings(
        log_json=False,
        supabase_url="https://example.supabase.co",
        supabase_anon_key=publishable_key,
        supabase_service_role_key=secret_key,
        supabase_storage_bucket="prescriptions",
    )
    with caplog.at_level(logging.INFO):
        create_app(settings)

    assert secret_key not in caplog.text
    assert publishable_key not in caplog.text
    diagnostics = settings.get_startup_diagnostics()
    assert diagnostics["supabaseServiceRoleKeyPresent"] is True
    assert diagnostics["supabaseServiceRoleKeyKind"] == "secret"
    assert diagnostics["supabaseServiceRoleKeyPrivileged"] is True


def test_upload_uses_upsert_false_private_signed_url_and_secret_headers() -> None:
    recorded_requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        recorded_requests.append(request)
        if request.url.path.startswith("/storage/v1/object/prescriptions/"):
            return httpx.Response(200, json={"Key": "prescriptions/test.jpg"})
        if request.url.path.startswith("/storage/v1/object/sign/prescriptions/"):
            return httpx.Response(
                200,
                json={"signedURL": "/object/sign/prescriptions/rx/test.jpg?token=signed123"},
            )
        if request.url.path == "/rest/v1/patients":
            return httpx.Response(201, json=[{"id": "patient-uuid"}])
        if request.url.path == "/rest/v1/prescriptions":
            body = json.loads(request.content.decode("utf-8"))
            assert "payload" not in body
            assert "original_file_path" in body
            assert body["extraction_status"] == "pending"
            assert body["verification_status"] == "pending_verification"
            return httpx.Response(201, json=[{"id": body["id"]}])
        return httpx.Response(404, json={"error": "not found"})

    secret_key = "sb_secret_test_only_key_999"
    settings = Settings(
        log_json=False,
        supabase_url="https://example.supabase.co",
        supabase_service_role_key=f"  {secret_key}  ",
        supabase_storage_bucket="prescriptions",
    )
    app = create_app(settings)
    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    app.state.container.repository = SupabasePrescriptionRepository(settings, client=mock_client)

    with TestClient(app) as client:
        resp = client.post(
            "/api/prescriptions/upload",
            files={"file": ("synthetic_rx.jpg", b"\xff\xd8\xff\xe0" + b"0" * 2048, "image/jpeg")},
            data={"preferred_language": "ta", "patient_name": "Synthetic Patient"},
        )

    assert resp.status_code == 201
    body = resp.json()
    assert body["verified"] is False
    assert body["status"] == "pending_verification"
    assert "/object/sign/prescriptions/" in body["imageUrl"]
    assert "/object/public/" not in body["imageUrl"]

    storage_upload_req = recorded_requests[0]
    assert storage_upload_req.headers.get("x-upsert") == "false"
    assert storage_upload_req.headers.get("apikey") == secret_key
    assert "authorization" not in storage_upload_req.headers


def test_rls_access_denied_maps_to_clear_403_storage_authorization_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            400,
            json={
                "statusCode": "403",
                "error": "Unauthorized",
                "message": "new row violates row-level security policy",
            },
        )

    settings = Settings(
        log_json=False,
        supabase_url="https://example.supabase.co",
        supabase_service_role_key="sb_publishable_wrong_key_for_server",
        supabase_storage_bucket="prescriptions",
    )
    app = create_app(settings)
    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    app.state.container.repository = SupabasePrescriptionRepository(settings, client=mock_client)

    with TestClient(app) as client:
        resp = client.post(
            "/api/prescriptions/upload",
            files={"file": ("synthetic_rx.jpg", b"\xff\xd8\xff\xe0" + b"0" * 2048, "image/jpeg")},
            data={"preferred_language": "ta"},
        )

    assert resp.status_code == 403
    body = resp.json()
    assert body["errorCode"] == "storage_authorization_error"
    assert "publishable" in body["detail"]


def test_list_prescriptions_batches_and_caches_signed_urls() -> None:
    import asyncio

    sign_calls: list[tuple[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/rest/v1/prescriptions":
            return httpx.Response(
                200,
                json=[
                    {
                        "id": "11111111-1111-1111-1111-111111111111",
                        "patient_id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
                        "original_file_path": "rx1/photo1.jpg",
                        "verification_status": "pending_verification",
                        "created_at": "2026-12-15T04:00:00+00:00",
                    },
                    {
                        "id": "22222222-2222-2222-2222-222222222222",
                        "patient_id": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
                        "original_file_path": "rx2/photo2.jpg",
                        "verification_status": "pending_verification",
                        "created_at": "2026-12-15T04:01:00+00:00",
                    },
                ],
            )
        if request.url.path == "/rest/v1/patients":
            return httpx.Response(
                200,
                json=[
                    {
                        "id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
                        "display_name": "Patient One",
                        "preferred_language": "ta",
                    },
                    {
                        "id": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
                        "display_name": "Patient Two",
                        "preferred_language": "hi",
                    },
                ],
            )
        if request.url.path == "/storage/v1/object/sign/prescriptions":
            payload = json.loads(request.content.decode("utf-8"))
            sign_calls.append((request.url.path, payload))
            return httpx.Response(
                200,
                json=[
                    {
                        "error": None,
                        "path": "rx1/photo1.jpg",
                        "signedURL": "/object/sign/prescriptions/rx1/photo1.jpg?token=tok1",
                    },
                    {
                        "error": None,
                        "path": "rx2/photo2.jpg",
                        "signedURL": "/object/sign/prescriptions/rx2/photo2.jpg?token=tok2",
                    },
                ],
            )
        return httpx.Response(404, json={"error": "unexpected path"})

    settings = Settings(
        log_json=False,
        supabase_url="https://example.supabase.co",
        supabase_service_role_key="sb_secret_test_only_key_999",
        supabase_storage_bucket="prescriptions",
    )
    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    repo = SupabasePrescriptionRepository(settings, client=mock_client)

    first = asyncio.run(repo.list_prescriptions())
    second = asyncio.run(repo.list_prescriptions())

    assert len(first) == 2
    assert first[0].imageUrl.endswith("rx1/photo1.jpg?token=tok1")
    assert first[1].imageUrl.endswith("rx2/photo2.jpg?token=tok2")
    assert len(second) == 2
    assert len(sign_calls) == 1
