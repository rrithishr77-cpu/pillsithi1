"""Vision extraction service interfaces and Gemini / synthetic providers."""

from __future__ import annotations

import asyncio
import base64
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import logging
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
from backend.schemas.prescription import OriginalExtractionRecord
from backend.services.normalizer import PrescriptionNormalizer

logger = logging.getLogger(__name__)

_NON_RETRYABLE_AUTH_STATUSES = {401, 403}
_FALLBACK_ELIGIBLE_STATUSES = {404, 429, 500, 502, 503, 504}


def _normalize_image_mime_type(content_type: str | None, file_bytes: bytes) -> str:
    """Normalize MIME aliases (e.g. image/jpg -> image/jpeg) and sniff image magic bytes."""
    cleaned = (content_type or "").split(";")[0].strip().lower()
    if cleaned in {"image/jpg", "image/pjpeg"}:
        return "image/jpeg"
    if cleaned in {"image/jpeg", "image/png", "image/webp"}:
        return cleaned

    if file_bytes.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if file_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if file_bytes[:4] == b"RIFF" and file_bytes[8:12] == b"WEBP":
        return "image/webp"
    return "image/jpeg"


def _extract_safe_gemini_error(response: httpx.Response) -> str:
    """Extract safe error summary from a Gemini error response without leaking keys."""
    summary = f"HTTP {response.status_code}"
    try:
        data = response.json()
        err = data.get("error") if isinstance(data, dict) else None
        if isinstance(err, dict):
            msg = str(err.get("message") or "").strip()
            status_text = str(err.get("status") or "").strip()
            if status_text and msg:
                summary = f"HTTP {response.status_code} ({status_text}: {msg})"
            elif msg:
                summary = f"HTTP {response.status_code} ({msg})"
    except Exception:
        pass
    return summary


def _extract_json_from_gemini_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Extract structured JSON from Gemini candidates, skipping thought parts and code fences."""
    candidates = payload.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise ValueError("Missing candidates in Gemini response.")

    content = candidates[0].get("content") if isinstance(candidates[0], dict) else None
    parts = content.get("parts") if isinstance(content, dict) else None
    if not isinstance(parts, list) or not parts:
        raise ValueError("Missing content parts in Gemini response.")

    candidate_texts: list[str] = []
    for part in parts:
        if not isinstance(part, dict):
            continue
        if part.get("thought") is True:
            continue
        text_val = part.get("text")
        if isinstance(text_val, str) and text_val.strip():
            candidate_texts.append(text_val.strip())

    if not candidate_texts:
        # Fallback if all parts lacked non-thought filtering
        for part in parts:
            if isinstance(part, dict) and isinstance(part.get("text"), str) and part["text"].strip():
                candidate_texts.append(part["text"].strip())

    if not candidate_texts:
        raise ValueError("No text payload returned in Gemini parts.")

    raw_text = candidate_texts[-1]
    if raw_text.startswith("```"):
        lines = raw_text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        raw_text = "\n".join(lines).strip()

    parsed = json.loads(raw_text)
    if isinstance(parsed, list) and len(parsed) == 1 and isinstance(parsed[0], dict):
        parsed = parsed[0]
    if not isinstance(parsed, dict):
        raise ValueError("Gemini output JSON must be an object.")
    return parsed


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
    """Calls Google Gemini REST API via HTTPX with bounded retries and fallback models."""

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

    def _model_candidates(self) -> list[str]:
        ordered: list[str] = []
        for model in [self._settings.gemini_model, *self._settings.gemini_fallback_models]:
            cleaned = (model or "").strip()
            if cleaned and cleaned not in ordered:
                ordered.append(cleaned)
        return ordered or ["gemini-2.5-flash"]

    async def _call_model(
        self,
        client: httpx.AsyncClient,
        *,
        model: str,
        body: dict[str, Any],
    ) -> dict[str, Any]:
        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent"
        )
        max_retries = 1
        last_error: ProviderUnavailableError | None = None

        for attempt in range(max_retries + 1):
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
                logger.error(
                    "Gemini API transport error",
                    extra={"model": model, "attempt": attempt + 1, "error": str(exc)},
                )
                last_error = ProviderUnavailableError(
                    f"Vision extraction provider (Gemini {model}) request failed: {exc}",
                    provider=self.provider_name,
                    retryable=True,
                )
                if attempt < max_retries:
                    await asyncio.sleep(0.5)
                    continue
                raise last_error from exc

            if response.status_code in _NON_RETRYABLE_AUTH_STATUSES:
                summary = _extract_safe_gemini_error(response)
                raise ProviderUnavailableError(
                    f"Vision extraction provider (Gemini) returned {summary}.",
                    provider=self.provider_name,
                    upstream_status_code=response.status_code,
                    retryable=False,
                )

            if response.status_code in {500, 502, 503, 504} and attempt < max_retries:
                logger.warning(
                    "Gemini vision model returned transient HTTP error; retrying",
                    extra={"model": model, "status_code": response.status_code},
                )
                await asyncio.sleep(0.6)
                continue

            if response.status_code >= 400:
                summary = _extract_safe_gemini_error(response)
                logger.error(
                    "Gemini API returned non-success status",
                    extra={"model": model, "status_code": response.status_code},
                )
                raise ProviderUnavailableError(
                    f"Vision extraction provider (Gemini) returned {summary}.",
                    provider=self.provider_name,
                    upstream_status_code=response.status_code,
                    retryable=response.status_code in _FALLBACK_ELIGIBLE_STATUSES,
                )

            try:
                return _extract_json_from_gemini_payload(response.json())
            except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError) as exc:
                logger.error(
                    "Failed to parse Gemini vision JSON payload",
                    extra={"model": model, "error": str(exc)},
                )
                raise ProviderUnavailableError(
                    "Vision extraction provider (Gemini) returned an unreadable structured payload.",
                    provider=self.provider_name,
                    retryable=True,
                ) from exc

        assert last_error is not None
        raise last_error

    async def extract(self, upload: UploadRecord) -> VisionExtractionOutput:
        if not self._settings.gemini_api_key:
            raise ProviderUnavailableError(
                "Vision extraction provider (Gemini) is unavailable: GEMINI_API_KEY is not configured.",
                provider=self.provider_name,
                retryable=False,
            )
        if not upload.fileBytes:
            raise ProviderUnavailableError(
                "Vision extraction provider (Gemini) requires uploaded image bytes.",
                provider=self.provider_name,
                retryable=False,
            )

        encoded_image = base64.b64encode(upload.fileBytes).decode("ascii")
        mime_type = _normalize_image_mime_type(upload.contentType, upload.fileBytes)
        body: dict[str, Any] = {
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
        per_call_timeout = min(self._settings.ai_timeout_seconds, 18.0)
        timeout = httpx.Timeout(per_call_timeout, connect=5.0)
        client = self._client or httpx.AsyncClient(timeout=timeout)
        models = self._model_candidates()
        last_exc: ProviderUnavailableError | None = None

        try:
            for idx, model in enumerate(models):
                try:
                    parsed = await self._call_model(client, model=model, body=body)
                    return VisionExtractionOutput(
                        provider=self.provider_name,
                        raw_payload=parsed,
                        is_demo=False,
                    )
                except ProviderUnavailableError as exc:
                    last_exc = exc
                    is_last = idx == len(models) - 1
                    if is_last or exc.retryable is False:
                        raise
                    logger.warning(
                        "Primary Gemini vision model unavailable; trying fallback model",
                        extra={
                            "failed_model": model,
                            "next_model": models[idx + 1],
                            "upstream_status_code": exc.upstream_status_code,
                        },
                    )
        finally:
            if owns_client:
                await client.aclose()

        assert last_exc is not None
        raise last_exc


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
