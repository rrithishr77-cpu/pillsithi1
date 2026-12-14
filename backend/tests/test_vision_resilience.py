"""Tests for Gemini vision extraction retries, fallback models, MIME normalization, and thought-part parsing."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
import pytest

from backend.config import Settings
from backend.database.repository import UploadRecord
from backend.exceptions import ProviderUnavailableError
from backend.services.vision import GeminiVisionProvider


def _make_upload(*, content_type: str = "image/jpg") -> UploadRecord:
    return UploadRecord(
        id="rx-vision-1",
        fileName="rx.jpg",
        imageUrl="/rx.jpg",
        preferredLanguage="ta",
        patientName="Lakshmi",
        sampleKey=None,
        contentType=content_type,
        uploadedAt="2026-12-14 15:58",
        fileBytes=b"\xff\xd8\xff\xe0" + b"0" * 1200,
    )


def test_gemini_vision_retries_503_and_falls_back_to_stable_model(tmp_path: Path) -> None:
    called_models: list[str] = []
    sent_mimes: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        model_segment = url.split("/models/")[1].split(":")[0]
        called_models.append(model_segment)
        body = json.loads(request.content.decode("utf-8"))
        sent_mimes.append(body["contents"][0]["parts"][1]["inline_data"]["mime_type"])

        if model_segment == "gemini-3.5-flash-lite":
            return httpx.Response(
                503,
                json={"error": {"code": 503, "message": "Model overloaded", "status": "UNAVAILABLE"}},
            )
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"thought": True, "text": "Analyzing prescription..."},
                                {
                                    "text": json.dumps(
                                        {
                                            "patientName": "Lakshmi",
                                            "medications": [
                                                {
                                                    "medicineName": "Metformin",
                                                    "strength": "500 mg",
                                                    "dosage": "1 tablet",
                                                    "foodInstruction": "with_food",
                                                    "durationDays": 30,
                                                    "schedule": {
                                                        "morning": {"enabled": True, "pillCount": 1, "label": "1 tablet"},
                                                        "afternoon": {"enabled": False, "pillCount": 0, "label": ""},
                                                        "night": {"enabled": True, "pillCount": 1, "label": "1 tablet"},
                                                    },
                                                }
                                            ],
                                        }
                                    )
                                },
                            ]
                        }
                    }
                ]
            },
        )

    settings = Settings(
        local_upload_dir=tmp_path / "uploads",
        gemini_api_key="test-gemini-key",
        gemini_model="gemini-3.5-flash-lite",
        gemini_fallback_models=["gemini-2.5-flash"],
    )

    async def _run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as mock_client:
            provider = GeminiVisionProvider(settings, client=mock_client)
            output = await provider.extract(_make_upload(content_type="image/jpg"))
            assert output.provider == "gemini"
            assert output.raw_payload["medications"][0]["medicineName"] == "Metformin"
            assert called_models == [
                "gemini-3.5-flash-lite",
                "gemini-3.5-flash-lite",
                "gemini-2.5-flash",
            ]
            assert all(m == "image/jpeg" for m in sent_mimes)

    asyncio.run(_run())


def test_gemini_vision_does_not_retry_auth_403(tmp_path: Path) -> None:
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            403,
            json={"error": {"code": 403, "message": "API key invalid", "status": "PERMISSION_DENIED"}},
        )

    settings = Settings(
        local_upload_dir=tmp_path / "uploads",
        gemini_api_key="bad-key",
        gemini_model="gemini-3.5-flash-lite",
        gemini_fallback_models=["gemini-2.5-flash"],
    )

    async def _run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as mock_client:
            provider = GeminiVisionProvider(settings, client=mock_client)
            with pytest.raises(ProviderUnavailableError) as exc_info:
                await provider.extract(_make_upload())
            assert exc_info.value.upstream_status_code == 403
            assert exc_info.value.retryable is False
            assert calls == 1

    asyncio.run(_run())
