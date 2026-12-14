"""Automated tests for Tamil narration preparation, provider selection, caching, streaming, and error handling."""

from __future__ import annotations

import asyncio
import base64
import io
from pathlib import Path
import wave

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.exceptions import NarrationValidationError, ProviderUnavailableError
from backend.main import create_app
from backend.schemas.prescription import (
    GenerateAudioRequest,
    MedicationItem,
    MedicationSchedule,
    PrescriptionRecord,
    SlotDosage,
)
from backend.services.narration import prepare_medication_narration, validate_narration
from backend.services.voice import (
    ElevenLabsVoiceProvider,
    GeminiVoiceProvider,
    SarvamVoiceProvider,
    VoiceService,
)

# Minimal valid MP3 frame bytes (ID3v2 header + >48 bytes payload) for non-live unit tests
_FAKE_MP3_BYTES = b"ID3\x03\x00\x00\x00\x00\x00\x00" + (b"\xff\xfb\x90\x00" * 20)
_FAKE_MP3_B64 = base64.b64encode(_FAKE_MP3_BYTES).decode("ascii")


def _make_med(
    *,
    med_id: str = "m1",
    name: str = "Metformin",
    strength: str = "500 mg",
    dosage: str = "1 tablet",
    frequency: str = "Twice daily",
    morning: int = 1,
    afternoon: int = 0,
    night: int = 1,
    food: str = "with_food",
    duration: int | None = 30,
    special: str = "Take with morning and evening meals to reduce stomach upset.",
    pill_shape: str = "oval",
) -> MedicationItem:
    return MedicationItem(
        id=med_id,
        medicineName=name,
        strength=strength,
        dosage=dosage,
        frequency=frequency,
        timing="Morning and Night",
        schedule=MedicationSchedule(
            morning=SlotDosage(enabled=morning > 0, pillCount=morning, label=f"{morning} {pill_shape}"),
            afternoon=SlotDosage(enabled=afternoon > 0, pillCount=afternoon, label=f"{afternoon} {pill_shape}"),
            night=SlotDosage(enabled=night > 0, pillCount=night, label=f"{night} {pill_shape}"),
        ),
        foodInstruction=food,  # type: ignore[arg-type]
        durationDays=duration,
        specialInstructions=special,
        pillShape=pill_shape,  # type: ignore[arg-type]
        pillColor="#FFFFFF",
    )


def _make_verified_record(meds: list[MedicationItem], *, rx_id: str = "rx-ta-test-1") -> PrescriptionRecord:
    return PrescriptionRecord(
        id=rx_id,
        patientId="pat-1",
        patientName="Lakshmi Narayanan",
        patientAge=67,
        preferredLanguage="ta",
        verified=True,
        status="verified",
        verifiedBy="Dr. K. Raghavan",
        verifiedAt="2026-12-14 10:00",
        medications=meds,
    )


def test_tamil_narration_single_and_multiple_medications() -> None:
    single_med = _make_med()
    single_record = _make_verified_record([single_med])
    prepared_single = prepare_medication_narration(single_record, language="ta")

    assert prepared_single.language == "ta"
    assert prepared_single.language_code == "ta-IN"
    assert "மெட்ஃபார்மின்" in prepared_single.transcript
    assert "500 மில்லிகிராம்" in prepared_single.transcript
    assert "ஒரு மாத்திரை" in prepared_single.transcript
    assert "30 நாட்களுக்கு" in prepared_single.transcript
    assert "வயிற்று உபாதையைத் தவிர்க்க" in prepared_single.transcript
    assert "·" not in prepared_single.transcript
    assert "—" not in prepared_single.transcript

    multi_record = _make_verified_record(
        [
            single_med,
            _make_med(
                med_id="m2",
                name="Dolo 650",
                strength="650 mg",
                dosage="1 tablet",
                morning=0,
                afternoon=0,
                night=0,
                food="after_food",
                duration=None,
                special="For fever or pain.",
            ),
            _make_med(
                med_id="m3",
                name="Azithromycin",
                strength="5 ml",
                dosage="5 ml",
                morning=1,
                afternoon=0,
                night=0,
                food="before_food",
                duration=5,
                special="",
            ),
        ]
    )
    prepared_multi = prepare_medication_narration(multi_record, language="ta")
    assert "முதல் மருந்து" in prepared_multi.transcript
    assert "இரண்டாவது மருந்து" in prepared_multi.transcript
    assert "மூன்றாவது மருந்து" in prepared_multi.transcript
    # Mixed Tamil and English medicine names preserved safely
    assert "Dolo 650" in prepared_multi.transcript
    assert "650 மில்லிகிராம்" in prepared_multi.transcript
    assert "5 மில்லிலிட்டர்" in prepared_multi.transcript
    # Missing duration is not invented
    assert "மருத்துவர் கூறிய காலம் வரை" in prepared_multi.transcript
    assert "5 நாட்களுக்கு" in prepared_multi.transcript


def test_narration_validation_rejects_numbers_only_empty_and_json() -> None:
    with pytest.raises(NarrationValidationError):
        validate_narration("", language="ta")
    with pytest.raises(NarrationValidationError):
        validate_narration("500 2 30", language="ta")
    with pytest.raises(NarrationValidationError):
        validate_narration('{"medicineName":"Metformin","strength":"500 mg"}', language="ta")
    with pytest.raises(NarrationValidationError):
        validate_narration("Take 1 tablet daily", language="ta")


def test_tamil_routing_uses_sarvam_bulbul_v4_flash_and_never_calls_gemini(tmp_path: Path) -> None:
    called_urls: list[str] = []
    captured_payloads: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        called_urls.append(str(request.url))
        if "sarvam" in str(request.url):
            import json

            captured_payloads.append(json.loads(request.content.decode("utf-8")))
            return httpx.Response(
                200,
                json={"request_id": "req-sarvam-1", "audios": [_FAKE_MP3_B64]},
            )
        raise AssertionError(f"Unexpected provider called for Tamil: {request.url}")

    settings = Settings(
        local_upload_dir=tmp_path / "uploads",
        sarvam_api_key="sarvam-unit-key",
        elevenlabs_api_key="el-unit-key",
        elevenlabs_voice_id="voice-1",
        gemini_api_key="gemini-unit-key",
        supabase_url="",
        supabase_service_role_key="",
    )
    record = _make_verified_record([_make_med()])

    async def _run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as mock_client:
            svc = VoiceService(
                settings,
                sarvam_provider=SarvamVoiceProvider(settings, client=mock_client),
                elevenlabs_provider=ElevenLabsVoiceProvider(settings, client=mock_client),
                gemini_provider=GeminiVoiceProvider(settings, client=mock_client),
            )
            res = await svc.generate_audio(record, GenerateAudioRequest(language="ta-IN"))
            assert res.isPlaceholderAudio is False
            assert res.provider == "sarvam"
            assert res.model == "bulbul:v4-flash"
            assert res.language == "ta"
            assert res.languageCode == "ta-IN"
            assert res.requestId == "req-sarvam-1"
            assert res.cached is False
            assert res.audioUrl is not None and res.audioUrl.startswith("data:audio/mpeg;base64,")

            assert len(called_urls) == 1
            assert captured_payloads[0]["model"] == "bulbul:v4-flash"
            assert captured_payloads[0]["language_code"] == "ta-IN"
            assert captured_payloads[0]["speaker"] == "gokul_ta_narration"
            assert "500 மில்லிகிராம்" in captured_payloads[0]["text"]

            # Repeated Listen click hits cache -> zero additional provider requests!
            replay = await svc.generate_audio(record, GenerateAudioRequest(language="ta"))
            assert replay.cached is True
            assert replay.audioUrl == res.audioUrl
            assert len(called_urls) == 1

            # Switching to English generates fresh English audio instead of reusing Tamil cache
            # (with ElevenLabs primary for English)
            # Let's check diagnostics were recorded
            diags = svc.get_diagnostics()
            assert len(diags) == 2
            assert diags[0]["cached"] is True
            assert diags[1]["success"] is True

    asyncio.run(_run())


def test_tamil_concurrent_listen_deduplication_and_language_switch(tmp_path: Path) -> None:
    sarvam_calls = 0
    el_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal sarvam_calls, el_calls
        if "sarvam" in str(request.url):
            sarvam_calls += 1
            return httpx.Response(200, json={"request_id": "s-1", "audios": [_FAKE_MP3_B64]})
        if "elevenlabs" in str(request.url):
            el_calls += 1
            return httpx.Response(200, content=_FAKE_MP3_BYTES, headers={"request-id": "el-1"})
        return httpx.Response(500)

    settings = Settings(
        local_upload_dir=tmp_path / "uploads",
        sarvam_api_key="sarvam-unit-key",
        elevenlabs_api_key="el-unit-key",
        elevenlabs_voice_id="voice-1",
        supabase_url="",
        supabase_service_role_key="",
    )
    record = _make_verified_record([_make_med()])

    async def _run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as mock_client:
            svc = VoiceService(
                settings,
                sarvam_provider=SarvamVoiceProvider(settings, client=mock_client),
                elevenlabs_provider=ElevenLabsVoiceProvider(settings, client=mock_client),
            )
            r1, r2, r3 = await asyncio.gather(
                svc.generate_audio(record, GenerateAudioRequest(language="ta")),
                svc.generate_audio(record, GenerateAudioRequest(language="ta")),
                svc.generate_audio(record, GenerateAudioRequest(language="ta")),
            )
            assert sarvam_calls == 1
            assert r1.audioUrl == r2.audioUrl == r3.audioUrl

            en_res = await svc.generate_audio(record, GenerateAudioRequest(language="en"))
            assert el_calls == 1
            assert en_res.language == "en"
            assert en_res.languageCode == "en-IN"
            assert en_res.provider == "elevenlabs"

    asyncio.run(_run())


def test_auth_failure_does_not_retry_or_return_fake_200_placeholder(tmp_path: Path) -> None:
    sarvam_attempts = 0
    el_attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal sarvam_attempts, el_attempts
        if "sarvam" in str(request.url):
            sarvam_attempts += 1
            return httpx.Response(
                403,
                json={
                    "error": {
                        "message": "Invalid or missing authentication credentials",
                        "code": "invalid_api_key_error",
                        "request_id": "req-403",
                    }
                },
            )
        if "elevenlabs" in str(request.url):
            el_attempts += 1
            return httpx.Response(
                401,
                json={"detail": {"status": "invalid_api_key", "message": "Invalid API key"}},
            )
        raise AssertionError(f"Should not call {request.url}")

    settings = Settings(
        local_upload_dir=tmp_path / "uploads",
        sarvam_api_key="bad-sarvam",
        elevenlabs_api_key="bad-el",
        elevenlabs_voice_id="voice-1",
        gemini_api_key="unused-gemini",
        tts_max_retries=2,
        supabase_url="",
        supabase_service_role_key="",
    )
    app = create_app(settings)
    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    app.state.container.voice_service = VoiceService(
        settings,
        sarvam_provider=SarvamVoiceProvider(settings, client=mock_client),
        elevenlabs_provider=ElevenLabsVoiceProvider(settings, client=mock_client),
        gemini_provider=GeminiVoiceProvider(settings, client=mock_client),
    )

    with TestClient(app) as client:
        resp = client.post("/api/prescriptions/rx-lakshmi-01/audio", json={"language": "ta"})
        assert resp.status_code == 503
        body = resp.json()
        assert body["errorCode"] == "provider_unavailable"
        assert body["upstreamStatusCode"] == 403
        assert body["requestId"] == "req-403"
        assert body["retryable"] is False
        # Must NOT retry 403/401 credentials repeatedly
        assert sarvam_attempts == 1
        assert el_attempts == 1

        # Subsequent request skips auth-failed ElevenLabs automatically
        resp2 = client.post("/api/prescriptions/rx-lakshmi-01/audio", json={"language": "ta"})
        assert resp2.status_code == 503
        assert sarvam_attempts == 2
        assert el_attempts == 1


def test_quota_429_failure_bounded_and_structured(tmp_path: Path) -> None:
    sarvam_attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal sarvam_attempts
        sarvam_attempts += 1
        return httpx.Response(
            429,
            headers={"retry-after": "0.01", "x-request-id": "req-429"},
            json={"error": {"message": "Rate limit exceeded", "code": "rate_limit"}},
        )

    settings = Settings(
        local_upload_dir=tmp_path / "uploads",
        sarvam_api_key="sarvam-key",
        elevenlabs_enabled=False,
        tts_max_retries=1,
        supabase_url="",
        supabase_service_role_key="",
    )
    app = create_app(settings)
    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    app.state.container.voice_service = VoiceService(
        settings,
        sarvam_provider=SarvamVoiceProvider(settings, client=mock_client),
    )

    with TestClient(app) as client:
        resp = client.post("/api/prescriptions/rx-lakshmi-01/audio", json={"language": "ta"})
        assert resp.status_code == 503
        body = resp.json()
        assert body["upstreamStatusCode"] == 429
        assert body["retryable"] is True
        assert sarvam_attempts == 2  # 1 initial + 1 bounded retry


def test_streaming_endpoint_and_cache_invalidation(tmp_path: Path) -> None:
    stream_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal stream_calls
        if "/text-to-speech/stream" in str(request.url):
            stream_calls += 1
            return httpx.Response(
                200,
                content=_FAKE_MP3_BYTES,
                headers={"content-type": "audio/mpeg", "x-request-id": "stream-1"},
            )
        return httpx.Response(404)

    settings = Settings(
        local_upload_dir=tmp_path / "uploads",
        sarvam_api_key="sarvam-key",
        elevenlabs_enabled=False,
        supabase_url="",
        supabase_service_role_key="",
    )
    app = create_app(settings)
    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    app.state.container.voice_service = VoiceService(
        settings,
        sarvam_provider=SarvamVoiceProvider(settings, client=mock_client),
    )

    with TestClient(app) as client:
        r1 = client.post("/api/prescriptions/rx-lakshmi-01/audio/stream", json={"language": "ta"})
        assert r1.status_code == 200
        assert r1.headers["content-type"].startswith("audio/mpeg")
        assert r1.headers["x-audio-language-code"] == "ta-IN"
        assert r1.content == _FAKE_MP3_BYTES
        assert stream_calls == 1

        # Second request hits populated cache
        r2 = client.post("/api/prescriptions/rx-lakshmi-01/audio/stream", json={"language": "ta"})
        assert r2.status_code == 200
        assert stream_calls == 1

        # Invalidate via language update -> next stream calls upstream again
        app.state.container.voice_service.invalidate_prescription_cache("rx-lakshmi-01")
        r3 = client.post("/api/prescriptions/rx-lakshmi-01/audio/stream", json={"language": "ta"})
        assert r3.status_code == 200
        assert stream_calls == 2

        diag_resp = client.get("/api/prescriptions/audio/diagnostics")
        assert diag_resp.status_code == 200
        assert diag_resp.json()["count"] >= 1


def _make_fake_wav_bytes(num_frames: int = 2205) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(22050)
        wav_file.writeframes(b"\x01\x00" * num_frames)
    return buf.getvalue()


def test_sarvam_wav_decoding_validation_and_binary_headers(tmp_path: Path) -> None:
    wav_bytes = _make_fake_wav_bytes()
    wav_b64 = base64.b64encode(wav_bytes).decode("ascii")
    calls: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        calls.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(
            200,
            json={"request_id": "req-wav-1", "audios": [f"  {wav_b64}\n"]},
        )

    settings = Settings(
        local_upload_dir=tmp_path / "uploads",
        sarvam_api_key="sarvam-key",
        sarvam_tts_codec="wav",
        elevenlabs_enabled=False,
        supabase_url="",
        supabase_service_role_key="",
    )
    app = create_app(settings)
    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    app.state.container.voice_service = VoiceService(
        settings,
        sarvam_provider=SarvamVoiceProvider(settings, client=mock_client),
    )

    with TestClient(app) as client:
        # 1. JSON contract returns valid data:audio/wav;base64 URI without double WAV headers
        json_resp = client.post(
            "/api/prescriptions/rx-lakshmi-01/audio",
            json={"language": "ta"},
        )
        assert json_resp.status_code == 200
        body = json_resp.json()
        assert body["audioUrl"].startswith("data:audio/wav;base64,")
        decoded = base64.b64decode(body["audioUrl"].split(",", 1)[1])
        assert decoded == wav_bytes
        assert decoded.count(b"RIFF") == 1

        # 2. Binary audio response returns Content-Type: audio/wav and inline Content-Disposition
        bin_resp = client.post(
            "/api/prescriptions/rx-lakshmi-01/audio?format=wav",
            json={"language": "ta"},
            headers={"Accept": "audio/wav"},
        )
        assert bin_resp.status_code == 200
        assert bin_resp.headers["content-type"].startswith("audio/wav")
        assert bin_resp.headers["content-disposition"] == 'inline; filename="pillsathi-audio.wav"'
        assert bin_resp.content == wav_bytes

        # 3. Individual medicine Tamil & English + full-plan English produce distinct non-empty audio
        med_ta = client.post(
            "/api/prescriptions/rx-lakshmi-01/audio",
            json={"language": "ta", "medicationId": "med-metformin-1"},
        )
        med2_ta = client.post(
            "/api/prescriptions/rx-lakshmi-01/audio",
            json={"language": "ta", "medicationId": "med-pantoprazole-3"},
        )
        full_en = client.post(
            "/api/prescriptions/rx-lakshmi-01/audio",
            json={"language": "en"},
        )
        med_en = client.post(
            "/api/prescriptions/rx-lakshmi-01/audio",
            json={"language": "en", "medicationId": "med-amlodipine-2"},
        )
        for resp in (med_ta, med2_ta, full_en, med_en):
            assert resp.status_code == 200
            assert resp.json()["audioUrl"].startswith("data:audio/wav;base64,")
        assert med_ta.json()["transcript"] != med2_ta.json()["transcript"]
        assert "Pantoprazole" in full_en.json()["transcript"]
        assert "Amlodipine" in med_en.json()["transcript"]
        assert "Metformin" not in med_en.json()["transcript"]


def test_sarvam_rejects_corrupt_wav_and_allows_retry_after_failure(tmp_path: Path) -> None:
    attempt = 0
    valid_wav = _make_fake_wav_bytes()

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempt
        attempt += 1
        if attempt == 1:
            # Corrupt WAV header (RIFF/WAVE prefix with garbage body)
            corrupt = b"RIFF\x10\x00\x00\x00WAVE" + (b"\x00" * 64)
            return httpx.Response(
                200,
                json={"request_id": "req-bad-wav", "audios": [base64.b64encode(corrupt).decode("ascii")]},
            )
        if attempt == 2:
            # Empty audios array
            return httpx.Response(200, json={"request_id": "req-empty", "audios": []})
        return httpx.Response(
            200,
            json={"request_id": "req-good-wav", "audios": [base64.b64encode(valid_wav).decode("ascii")]},
        )

    settings = Settings(
        local_upload_dir=tmp_path / "uploads",
        sarvam_api_key="sarvam-key",
        sarvam_tts_codec="wav",
        elevenlabs_enabled=False,
        supabase_url="",
        supabase_service_role_key="",
    )
    app = create_app(settings)
    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    app.state.container.voice_service = VoiceService(
        settings,
        sarvam_provider=SarvamVoiceProvider(settings, client=mock_client),
    )

    with TestClient(app) as client:
        r1 = client.post("/api/prescriptions/rx-lakshmi-01/audio", json={"language": "ta"})
        assert r1.status_code == 503
        r2 = client.post("/api/prescriptions/rx-lakshmi-01/audio", json={"language": "ta"})
        assert r2.status_code == 503
        # Retry succeeds and is not poisoned by prior failure
        r3 = client.post("/api/prescriptions/rx-lakshmi-01/audio", json={"language": "ta"})
        assert r3.status_code == 200
        assert r3.json()["audioUrl"].startswith("data:audio/wav;base64,")
