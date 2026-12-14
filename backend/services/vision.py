"""Vision extraction service interfaces and Gemini / synthetic providers."""

from __future__ import annotations

import base64
import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Protocol

import httpx

from backend.config import Settings
from backend.database.repository import UploadRecord
from backend.database.seed_data import (
    SAMPLE_RX_IMAGE_DISCHARGE,
    SAMPLE_RX_IMAGE_HANDWRITTEN,
    get_seed_prescriptions,
)
from backend.exceptions import InvalidPrescriptionStateError, ProviderUnavailableError
from backend.schemas.prescription import OriginalExtractionRecord, PrescriptionRecord
from backend.services.normalizer import PrescriptionNormalizer

logger = logging.getLogger(__name__)


@dataclass
class VisionExtractionOutput:
    provider: str
    raw_payload: dict[str, Any]
    is_demo: bool


class VisionExtractionProvider(Protocol):
    """Provider interface for prescription image OCR / structured extraction."""

    provider_name: str

    async def extract(self, upload: UploadRecord) -> VisionExtractionOutput: ...


class GeminiVisionProvider:
    """Calls Google Gemini REST API via HTTPX. Never fabricates responses on failure."""

    provider_name = "gemini"

    _PROMPT = (
        "Extract structured prescription fields from this medical prescription image. "
        "Return ONLY valid JSON with keys: patientName, patientAge, prescribedBy, clinicName, "
        "prescriptionDate, medications (list of objects with medicineName, strength, dosage, "
        "frequency, timing, schedule {morning, afternoon, night each with enabled, pillCount, label}, "
        "foodInstruction in [before_food, after_food, with_food, empty_stomach, any_time, unspecified], "
        "durationDays (int or null), specialInstructions, pillShape in [round, oval, capsule], "
        "uncertainty map with level in [high, uncertain, missing] and optional note). "
        "Do NOT guess missing or illegible values; mark them uncertain or missing."
    )

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._client = client

    async def extract(self, upload: UploadRecord) -> VisionExtractionOutput:
        if not self._settings.gemini_api_key:
            raise ProviderUnavailableError(
                "Vision extraction provider (Gemini) is unavailable: GEMINI_API_KEY is not configured.",
                provider=self.provider_name,
            )
        if not upload.fileBytes:
            raise ProviderUnavailableError(
                "Vision extraction provider (Gemini) requires uploaded image bytes.",
                provider=self.provider_name,
            )

        encoded_image = base64.b64encode(upload.fileBytes).decode("ascii")
        mime_type = upload.contentType or "image/jpeg"
        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._settings.gemini_model}:generateContent"
        )
        body = {
            "contents": [
                {
                    "parts": [
                        {"text": self._PROMPT},
                        {"inline_data": {"mime_type": mime_type, "data": encoded_image}},
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }

        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=self._settings.ai_timeout_seconds)
        try:
            response = await client.post(
                endpoint,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": self._settings.gemini_api_key,
                },
                json=body,
            )
        except httpx.HTTPError as exc:
            logger.error("Gemini API transport error", extra={"error": str(exc)})
            raise ProviderUnavailableError(
                f"Vision extraction provider (Gemini) request failed: {exc}",
                provider=self.provider_name,
            ) from exc
        finally:
            if owns_client:
                await client.aclose()

        if response.status_code >= 400:
            logger.error(
                "Gemini API returned non-success status",
                extra={"status_code": response.status_code},
            )
            raise ProviderUnavailableError(
                f"Vision extraction provider (Gemini) returned HTTP {response.status_code}.",
                provider=self.provider_name,
            )

        try:
            payload = response.json()
            text = str(payload["candidates"][0]["content"]["parts"][0]["text"]).strip()
            if text.startswith("```"):
                lines = text.splitlines()
                if lines and lines[0].startswith("```"):
                    lines = lines[1:]
                if lines and lines[-1].strip() == "```":
                    lines = lines[:-1]
                text = "\n".join(lines).strip()
            parsed = json.loads(text)
            if not isinstance(parsed, dict):
                raise ValueError("Gemini output JSON must be an object.")
        except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError) as exc:
            logger.error("Failed to parse Gemini vision JSON payload", extra={"error": str(exc)})
            raise ProviderUnavailableError(
                "Vision extraction provider (Gemini) returned an unreadable structured payload.",
                provider=self.provider_name,
            ) from exc

        return VisionExtractionOutput(
            provider=self.provider_name,
            raw_payload=parsed,
            is_demo=False,
        )


class SyntheticDemoVisionProvider:
    """Deterministic synthetic extraction ONLY for explicit synthetic demo sample keys."""

    provider_name = "synthetic_demo"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def extract(self, upload: UploadRecord) -> VisionExtractionOutput:
        if not self._settings.enable_synthetic_demo_data:
            raise ProviderUnavailableError(
                "Synthetic demo extraction is disabled.",
                provider=self.provider_name,
            )

        seeds = {item.id: item for item in get_seed_prescriptions()}
        is_discharge = (
            upload.sampleKey == "rx_discharge"
            or "discharge" in upload.fileName.lower()
        )
        source_key = "rx-ramesh-02" if is_discharge else "rx-demo-tamil"
        template = seeds[source_key]

        raw_payload = template.model_dump(mode="json")
        raw_payload["imageUrl"] = (
            upload.imageUrl
            or (SAMPLE_RX_IMAGE_DISCHARGE if is_discharge else SAMPLE_RX_IMAGE_HANDWRITTEN)
        )
        raw_payload["patientId"] = "pat-new"
        raw_payload["patientName"] = (
            (upload.patientName or "").strip() or "Uploaded Patient Record"
        )
        return VisionExtractionOutput(
            provider=self.provider_name,
            raw_payload=raw_payload,
            is_demo=True,
        )


class VisionService:
    """Coordinates prescription extraction while preserving original extraction data."""

    def __init__(
        self,
        settings: Settings,
        *,
        gemini_provider: VisionExtractionProvider | None = None,
        synthetic_provider: VisionExtractionProvider | None = None,
    ) -> None:
        self._settings = settings
        self._gemini = gemini_provider or GeminiVisionProvider(settings)
        self._synthetic = synthetic_provider or SyntheticDemoVisionProvider(settings)

    def _select_provider(self, upload: UploadRecord) -> VisionExtractionProvider:
        mode = self._settings.vision_provider
        if mode == "gemini":
            return self._gemini
        if mode == "synthetic_demo":
            if upload.sampleKey is None and not self._settings.enable_synthetic_demo_data:
                raise ProviderUnavailableError(
                    "Synthetic vision provider requires synthetic demo data to be enabled.",
                    provider="synthetic_demo",
                )
            return self._synthetic

        # mode == "auto":
        # Use synthetic fixtures ONLY for explicit synthetic sample uploads when enabled;
        # real user uploads require the configured Gemini provider and never fabricate results.
        if upload.sampleKey is not None and self._settings.enable_synthetic_demo_data:
            return self._synthetic
        return self._gemini

    async def extract_prescription(self, upload: UploadRecord | None) -> OriginalExtractionRecord:
        if upload is None:
            raise InvalidPrescriptionStateError(
                "Prescription upload metadata not found. Upload a prescription before calling extract."
            )

        provider = self._select_provider(upload)
        output = await provider.extract(upload)

        default_image = (
            SAMPLE_RX_IMAGE_DISCHARGE
            if upload.sampleKey == "rx_discharge"
            else SAMPLE_RX_IMAGE_HANDWRITTEN
        )
        normalized = PrescriptionNormalizer.normalize_extraction(
            prescription_id=upload.id,
            raw_payload=output.raw_payload,
            patient_name=upload.patientName,
            preferred_language=upload.preferredLanguage,
            image_url=upload.imageUrl or default_image,
            image_label=upload.fileName,
            uploaded_at=upload.uploadedAt,
            is_demo=output.is_demo,
        )

        logger.info(
            "Prescription extracted",
            extra={
                "prescription_id": upload.id,
                "provider": output.provider,
                "medication_count": len(normalized.medications),
                "verified": normalized.verified,
            },
        )

        return OriginalExtractionRecord(
            prescriptionId=upload.id,
            extractedAt=datetime.now(timezone.utc).isoformat(),
            provider=output.provider,
            rawPayload=output.raw_payload,
            normalizedPrescription=normalized,
        )
