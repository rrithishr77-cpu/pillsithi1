"""Unit and endpoint tests for verification gating, separation of records, and AI error handling."""

from __future__ import annotations

import asyncio
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.database.repository import SupabasePrescriptionRepository, UploadRecord
from backend.exceptions import ProviderUnavailableError, RepositoryError
from backend.main import create_app
from backend.schemas.prescription import GenerateAudioRequest
from backend.services.translation import SarvamTranslationProvider, TranslationService
from backend.services.vision import GeminiVisionProvider
from backend.services.voice import (
    ElevenLabsVoiceProvider,
    GeminiVoiceProvider,
    SarvamVoiceProvider,
    VoiceService,
)


def _make_sample_verify_payload(medications: list[dict], *, confirmed: bool = True, verified_by: str = "Dr. K. Raghavan") -> dict:
    return {
        "medications": medications,
        "verifiedBy": verified_by,
        "reviewerNotes": "Confirmed dosages and food timing against clinic sheet.",
        "confirmed": confirmed,
    }


def test_health_endpoints(client: TestClient) -> None:
    for path in ("/health", "/api/health"):
        resp = client.get(path)
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["mode"] == "api"
        assert body["supabaseConfigured"] is False


def test_cors_headers_for_local_frontend(client: TestClient) -> None:
    resp = client.options(
        "/api/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_upload_validation_rejects_invalid_mime_and_small_files(client: TestClient) -> None:
    bad_mime = client.post(
        "/api/prescriptions/upload",
        files={"file": ("notes.txt", b"x" * 2048, "text/plain")},
        data={"preferred_language": "ta"},
    )
    assert bad_mime.status_code == 400
    assert bad_mime.json()["errorCode"] == "upload_validation_error"

    too_small = client.post(
        "/api/prescriptions/upload",
        files={"file": ("tiny.jpg", b"abc", "image/jpeg")},
        data={"preferred_language": "ta"},
    )
    assert too_small.status_code == 400


def test_real_upload_without_gemini_key_returns_503_not_fake_data(client: TestClient) -> None:
    upload_resp = client.post(
        "/api/prescriptions/upload",
        files={"file": ("real_rx.jpg", b"\xff\xd8\xff\xe0" + b"0" * 2048, "image/jpeg")},
        data={"preferred_language": "ta", "patient_name": "Test Patient"},
    )
    assert upload_resp.status_code == 201
    rx_id = upload_resp.json()["id"]
    assert upload_resp.json()["verified"] is False
    assert upload_resp.json()["status"] == "pending_verification"

    extract_resp = client.post(f"/api/prescriptions/{rx_id}/extract")
    assert extract_resp.status_code == 503
    assert extract_resp.json()["provider"] == "gemini"


def test_full_verification_and_release_workflow_preserves_original_extraction(client: TestClient) -> None:
    # 1. Upload synthetic sample
    upload_resp = client.post(
        "/api/prescriptions/upload",
        data={
            "file_name": "Oakwood_Clinic_Handwritten_Rx.jpg",
            "preferred_language": "ta",
            "patient_name": "Meenakshi Sundaram",
            "sample_key": "rx_handwritten",
        },
    )
    assert upload_resp.status_code == 201
    uploaded = upload_resp.json()
    rx_id = uploaded["id"]
    assert uploaded["verified"] is False
    assert uploaded["status"] == "pending_verification"

    # Cannot verify before extraction
    premature_verify = client.post(
        f"/api/prescriptions/{rx_id}/verify",
        json=_make_sample_verify_payload(
            [
                {
                    "id": "m1",
                    "medicineName": "Metformin",
                    "strength": "500 mg",
                    "dosage": "1 tablet",
                    "frequency": "Twice daily",
                    "timing": "Morning and Night",
                    "schedule": {
                        "morning": {"enabled": True, "pillCount": 1, "label": "1 tablet"},
                        "afternoon": {"enabled": False, "pillCount": 0, "label": ""},
                        "night": {"enabled": True, "pillCount": 1, "label": "1 tablet"},
                    },
                    "foodInstruction": "with_food",
                    "durationDays": 30,
                    "specialInstructions": "",
                    "pillShape": "oval",
                    "pillColor": "#FFFFFF",
                    "uncertainty": {},
                    "localized": {},
                }
            ]
        ),
    )
    assert premature_verify.status_code == 409

    # 2. Extract prescription (always starts unverified)
    extract_resp = client.post(f"/api/prescriptions/{rx_id}/extract")
    assert extract_resp.status_code == 200
    extracted = extract_resp.json()
    assert extracted["verified"] is False
    assert extracted["status"] == "pending_verification"
    assert len(extracted["medications"]) == 3
    original_first_dosage = extracted["medications"][0]["dosage"]

    # 3. Verify GET /api/prescriptions/{id} returns pending record
    get_resp = client.get(f"/api/prescriptions/{rx_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["verified"] is False

    # 4. Block patient plan, translation, and audio BEFORE verification succeeds
    assert client.get(f"/api/prescriptions/{rx_id}/plan").status_code == 403
    assert (
        client.post(f"/api/prescriptions/{rx_id}/translate", json={"language": "ta"}).status_code
        == 403
    )
    assert (
        client.post(f"/api/prescriptions/{rx_id}/audio", json={"language": "ta"}).status_code
        == 403
    )

    # 5. Reject verification without explicit confirmation or blank reviewer
    edited_meds = [dict(m) for m in extracted["medications"]]
    edited_meds[0] = {
        **edited_meds[0],
        "dosage": "2 tablets",
        "durationDays": 14,
    }
    unconfirmed = client.post(
        f"/api/prescriptions/{rx_id}/verify",
        json=_make_sample_verify_payload(edited_meds, confirmed=False),
    )
    assert unconfirmed.status_code == 422

    blank_reviewer = client.post(
        f"/api/prescriptions/{rx_id}/verify",
        json=_make_sample_verify_payload(edited_meds, verified_by="   "),
    )
    assert blank_reviewer.status_code == 422

    # 6. Verify with explicit confirmation
    verify_resp = client.post(
        f"/api/prescriptions/{rx_id}/verify",
        json=_make_sample_verify_payload(edited_meds),
    )
    assert verify_resp.status_code == 200
    verified_body = verify_resp.json()
    assert verified_body["verified"] is True
    assert verified_body["status"] == "verified"
    assert verified_body["verifiedBy"] == "Dr. K. Raghavan"
    assert verified_body["medications"][0]["dosage"] == "2 tablets"

    # 7. Confirm original extraction data and verified data are stored separately
    repo = client.app.state.container.repository
    original_snapshot = asyncio.run(repo.get_original_extraction(rx_id))
    verified_snapshot = asyncio.run(repo.get_verified_data(rx_id))
    assert original_snapshot is not None
    assert verified_snapshot is not None
    assert original_snapshot.normalizedPrescription.verified is False
    assert original_snapshot.normalizedPrescription.medications[0].dosage == original_first_dosage
    assert verified_snapshot.medications[0].dosage == "2 tablets"

    # 8. Patient plan, translation, and audio are now unlocked
    plan_resp = client.get(f"/api/prescriptions/{rx_id}/plan")
    assert plan_resp.status_code == 200
    plan = plan_resp.json()
    assert plan["verified"] is True
    assert plan["status"] == "verified"
    assert plan["medications"][0]["dosage"] == "2 tablets"
    assert "ta" in plan["medications"][0]["localized"]

    translate_resp = client.post(
        f"/api/prescriptions/{rx_id}/translate",
        json={"language": "hi"},
    )
    assert translate_resp.status_code == 200
    translated = translate_resp.json()
    assert translated["language"] == "hi"
    assert translated["verified"] is True
    assert "hi" in translated["medications"][0]["localized"]

    audio_resp = client.post(
        f"/api/prescriptions/{rx_id}/audio",
        json={"language": "hi"},
    )
    assert audio_resp.status_code == 200
    audio = audio_resp.json()
    assert audio["isPlaceholderAudio"] is True
    assert audio["audioUrl"] is None
    assert len(audio["transcript"]) > 10


def test_seeded_pending_record_blocked_until_verified(client: TestClient) -> None:
    assert client.get("/api/prescriptions/rx-ramesh-02/plan").status_code == 403
    assert client.get("/api/prescriptions/rx-lakshmi-01/plan").status_code == 200


def test_live_providers_fail_loudly_when_upstream_unavailable(tmp_path: Path) -> None:
    settings = Settings(
        local_upload_dir=tmp_path / "uploads",
        gemini_api_key="test-gemini-key",
        sarvam_api_key="test-sarvam-key",
        elevenlabs_api_key="test-el-key",
        elevenlabs_voice_id="voice-123",
        supabase_url="https://example.supabase.co",
        supabase_service_role_key="service-role-secret",
    )

    failing_transport = httpx.MockTransport(
        lambda request: httpx.Response(503, json={"error": "upstream down"})
    )

    async def _run_checks() -> None:
        async with httpx.AsyncClient(transport=failing_transport) as mock_client:
            gemini = GeminiVisionProvider(settings, client=mock_client)
            upload = UploadRecord(
                id="rx-1",
                fileName="rx.jpg",
                imageUrl="/rx.jpg",
                preferredLanguage="ta",
                patientName="Asha",
                sampleKey=None,
                contentType="image/jpeg",
                uploadedAt="2026-12-14 09:00",
                fileBytes=b"\xff\xd8\xff\xe0" + b"0" * 1200,
            )
            with pytest.raises(ProviderUnavailableError):
                await gemini.extract(upload)

            sarvam = SarvamTranslationProvider(settings, client=mock_client)
            app = create_app(
                Settings(
                    local_upload_dir=tmp_path / "u2",
                    supabase_url="",
                    supabase_service_role_key="",
                )
            )
            med = app.state.container.repository._prescriptions["rx-lakshmi-01"].medications[0]
            with pytest.raises(ProviderUnavailableError):
                await sarvam.translate_medication(med, "ta")

            el = ElevenLabsVoiceProvider(settings, client=mock_client)
            with pytest.raises(ProviderUnavailableError):
                await el.synthesize(
                    prescription_id="rx-1",
                    medication_id=None,
                    language="ta",
                    transcript="Take 1 tablet.",
                )

            repo = SupabasePrescriptionRepository(settings, client=mock_client)
            with pytest.raises(RepositoryError):
                await repo.get_prescription("00000000-0000-0000-0000-000000000001")

    asyncio.run(_run_checks())


def test_caregiver_overview_and_language_persistence(client: TestClient) -> None:
    health = client.get("/api/health").json()
    assert health["databaseConnected"] is True
    assert health["repository"] == "in_memory"
    assert health["providers"]["vision"] == "gemini (unconfigured)"
    assert "http://localhost:3000" in health["corsOrigins"]

    overview_resp = client.get("/api/caregiver/overview")
    assert overview_resp.status_code == 200
    overview = overview_resp.json()
    assert len(overview["prescriptions"]) >= 3
    assert len(overview["patients"]) >= 3

    list_resp = client.get("/api/prescriptions")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == len(overview["prescriptions"])

    patch_resp = client.patch(
        "/api/prescriptions/rx-lakshmi-01/language",
        json={"language": "hi"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["preferredLanguage"] == "hi"

    fetched = client.get("/api/prescriptions/rx-lakshmi-01").json()
    assert fetched["preferredLanguage"] == "hi"


def test_auto_voice_and_translation_fallback_to_gemini_and_wav(tmp_path: Path) -> None:
    import base64

    settings = Settings(
        local_upload_dir=tmp_path / "uploads",
        gemini_api_key="test-gemini",
        sarvam_api_key="bad-sarvam",
        elevenlabs_api_key="bad-el",
        elevenlabs_voice_id="voice-1",
        supabase_url="",
        supabase_service_role_key="",
    )
    pcm_b64 = base64.b64encode(b"\x00\x01" * 160).decode("ascii")

    def mock_handler(request: httpx.Request) -> httpx.Response:
        if "elevenlabs" in str(request.url):
            return httpx.Response(401, json={"detail": "invalid key"})
        if "sarvam" in str(request.url):
            return httpx.Response(403, json={"error": "invalid key"})
        if "preview-tts" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "inlineData": {
                                            "mimeType": "audio/L16;codec=pcm;rate=24000",
                                            "data": pcm_b64,
                                        }
                                    }
                                ]
                            }
                        }
                    ]
                },
            )
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": '{"instructionLine":"सुबह 1 गोली लें","foodLabel":"खाने के बाद","spokenScript":"सुबह 1 गोली लें"}'
                                }
                            ]
                        }
                    }
                ]
            },
        )

    async def _run() -> None:
        app = create_app(settings)
        record = app.state.container.repository._prescriptions["rx-lakshmi-01"]
        async with httpx.AsyncClient(transport=httpx.MockTransport(mock_handler)) as mock_client:
            voice_svc = VoiceService(
                settings,
                elevenlabs_provider=ElevenLabsVoiceProvider(settings, client=mock_client),
                sarvam_provider=SarvamVoiceProvider(settings, client=mock_client),
                gemini_provider=GeminiVoiceProvider(settings, client=mock_client),
            )
            audio = await voice_svc.generate_audio(
                record, GenerateAudioRequest(language="en", text="Take 1 tablet.")
            )
            assert audio.isPlaceholderAudio is False
            assert audio.audioUrl is not None
            assert audio.audioUrl.startswith("data:audio/wav;base64,")
            wav_bytes = base64.b64decode(audio.audioUrl.split(",", 1)[1])
            assert wav_bytes[:4] == b"RIFF"

            trans_svc = TranslationService(
                settings,
                sarvam_provider=SarvamTranslationProvider(settings, client=mock_client),
            )
            assert trans_svc._select_candidates(record, "hi")[0].provider_name == "sarvam"
            assert trans_svc._select_candidates(record, "hi")[1].provider_name == "gemini"

    asyncio.run(_run())
