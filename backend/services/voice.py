"""Voice synthesis service interfaces for ElevenLabs, Sarvam TTS, and placeholder transcripts."""

from __future__ import annotations

import base64
import logging
from typing import Protocol

import httpx

from backend.config import Settings
from backend.exceptions import (
    PrescriptionNotFoundError,
    ProviderUnavailableError,
    VerificationRequiredError,
)
from backend.schemas.prescription import (
    AudioGuidanceResponse,
    GenerateAudioRequest,
    LanguageCode,
    PrescriptionRecord,
    is_prescription_approved,
)
from backend.services.translation import build_deterministic_localized_content

logger = logging.getLogger(__name__)

_SARVAM_TTS_LANGS: dict[LanguageCode, str] = {
    "en": "en-IN",
    "ta": "ta-IN",
    "hi": "hi-IN",
    "bn": "bn-IN",
    "te": "te-IN",
}


class VoiceSynthesisProvider(Protocol):
    """Interface for text-to-speech providers."""

    provider_name: str

    async def synthesize(
        self,
        *,
        prescription_id: str,
        medication_id: str | None,
        language: LanguageCode,
        transcript: str,
    ) -> AudioGuidanceResponse: ...


class ElevenLabsVoiceProvider:
    """Calls ElevenLabs TTS API via HTTPX. Never fabricates audio on failure."""

    provider_name = "elevenlabs"

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._client = client

    async def synthesize(
        self,
        *,
        prescription_id: str,
        medication_id: str | None,
        language: LanguageCode,
        transcript: str,
    ) -> AudioGuidanceResponse:
        if not self._settings.elevenlabs_api_key or not self._settings.elevenlabs_voice_id:
            raise ProviderUnavailableError(
                "Voice provider (ElevenLabs) is unavailable: ELEVENLABS_API_KEY or ELEVENLABS_VOICE_ID is not configured.",
                provider=self.provider_name,
            )

        endpoint = (
            f"{self._settings.elevenlabs_base_url}/v1/text-to-speech/"
            f"{self._settings.elevenlabs_voice_id}"
        )
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=self._settings.ai_timeout_seconds)
        try:
            response = await client.post(
                endpoint,
                headers={
                    "xi-api-key": self._settings.elevenlabs_api_key,
                    "Content-Type": "application/json",
                    "Accept": "audio/mpeg",
                },
                json={
                    "text": transcript,
                    "model_id": "eleven_multilingual_v2",
                },
            )
        except httpx.HTTPError as exc:
            logger.error("ElevenLabs transport error", extra={"error": str(exc)})
            raise ProviderUnavailableError(
                f"Voice provider (ElevenLabs) request failed: {exc}",
                provider=self.provider_name,
            ) from exc
        finally:
            if owns_client:
                await client.aclose()

        if response.status_code >= 400 or not response.content:
            raise ProviderUnavailableError(
                f"Voice provider (ElevenLabs) returned HTTP {response.status_code}.",
                provider=self.provider_name,
            )

        audio_b64 = base64.b64encode(response.content).decode("ascii")
        return AudioGuidanceResponse(
            prescriptionId=prescription_id,
            medicationId=medication_id,
            language=language,
            transcript=transcript,
            audioUrl=f"data:audio/mpeg;base64,{audio_b64}",
            isPlaceholderAudio=False,
        )


class SarvamVoiceProvider:
    """Calls Sarvam AI TTS API via HTTPX. Never fabricates audio on failure."""

    provider_name = "sarvam"

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._client = client

    async def synthesize(
        self,
        *,
        prescription_id: str,
        medication_id: str | None,
        language: LanguageCode,
        transcript: str,
    ) -> AudioGuidanceResponse:
        if not self._settings.sarvam_api_key:
            raise ProviderUnavailableError(
                "Voice provider (Sarvam TTS) is unavailable: SARVAM_API_KEY is not configured.",
                provider=self.provider_name,
            )

        endpoint = f"{self._settings.sarvam_base_url}/text-to-speech"
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=self._settings.ai_timeout_seconds)
        try:
            response = await client.post(
                endpoint,
                headers={
                    "api-subscription-key": self._settings.sarvam_api_key,
                    "Content-Type": "application/json",
                },
                json={
                    "inputs": [transcript],
                    "target_language_code": _SARVAM_TTS_LANGS[language],
                },
            )
        except httpx.HTTPError as exc:
            logger.error("Sarvam TTS transport error", extra={"error": str(exc)})
            raise ProviderUnavailableError(
                f"Voice provider (Sarvam TTS) request failed: {exc}",
                provider=self.provider_name,
            ) from exc
        finally:
            if owns_client:
                await client.aclose()

        if response.status_code >= 400:
            raise ProviderUnavailableError(
                f"Voice provider (Sarvam TTS) returned HTTP {response.status_code}.",
                provider=self.provider_name,
            )

        try:
            audios = response.json()["audios"]
            audio_b64 = str(audios[0]).strip()
            if not audio_b64:
                raise ValueError("Empty audio payload")
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ProviderUnavailableError(
                "Voice provider (Sarvam TTS) returned an invalid audio payload.",
                provider=self.provider_name,
            ) from exc

        return AudioGuidanceResponse(
            prescriptionId=prescription_id,
            medicationId=medication_id,
            language=language,
            transcript=transcript,
            audioUrl=f"data:audio/wav;base64,{audio_b64}",
            isPlaceholderAudio=False,
        )


class PlaceholderVoiceProvider:
    """Explicit placeholder audio response (audioUrl=None, isPlaceholderAudio=True) with transcript."""

    provider_name = "placeholder"

    async def synthesize(
        self,
        *,
        prescription_id: str,
        medication_id: str | None,
        language: LanguageCode,
        transcript: str,
    ) -> AudioGuidanceResponse:
        return AudioGuidanceResponse(
            prescriptionId=prescription_id,
            medicationId=medication_id,
            language=language,
            transcript=transcript,
            audioUrl=None,
            isPlaceholderAudio=True,
        )


class VoiceService:
    """Enforces verification gate before generating spoken transcripts or TTS audio."""

    def __init__(
        self,
        settings: Settings,
        *,
        elevenlabs_provider: VoiceSynthesisProvider | None = None,
        sarvam_provider: VoiceSynthesisProvider | None = None,
        placeholder_provider: VoiceSynthesisProvider | None = None,
    ) -> None:
        self._settings = settings
        self._elevenlabs = elevenlabs_provider or ElevenLabsVoiceProvider(settings)
        self._sarvam = sarvam_provider or SarvamVoiceProvider(settings)
        self._placeholder = placeholder_provider or PlaceholderVoiceProvider()

    def _select_provider(self) -> VoiceSynthesisProvider:
        mode = self._settings.voice_provider
        if mode == "elevenlabs":
            return self._elevenlabs
        if mode == "sarvam":
            return self._sarvam
        if mode == "placeholder":
            return self._placeholder

        # mode == "auto":
        if self._settings.elevenlabs_api_key and self._settings.elevenlabs_voice_id:
            return self._elevenlabs
        if self._settings.sarvam_api_key:
            return self._sarvam
        return self._placeholder

    @staticmethod
    def _build_transcript(
        record: PrescriptionRecord,
        request: GenerateAudioRequest,
    ) -> str:
        if request.text and request.text.strip():
            return request.text.strip()

        if request.medicationId:
            med = next((m for m in record.medications if m.id == request.medicationId), None)
            if med is None:
                raise PrescriptionNotFoundError(
                    f'Medication "{request.medicationId}" not found on prescription "{record.id}".'
                )
            localized = med.localized.get(request.language) or build_deterministic_localized_content(
                med, request.language
            )
            return localized.spokenScript

        sentences: list[str] = []
        for idx, med in enumerate(record.medications, start=1):
            localized = med.localized.get(request.language) or build_deterministic_localized_content(
                med, request.language
            )
            sentences.append(f"{idx}. {localized.spokenScript}")
        return " ".join(sentences)

    async def generate_audio(
        self,
        record: PrescriptionRecord,
        request: GenerateAudioRequest,
    ) -> AudioGuidanceResponse:
        if not is_prescription_approved(record):
            raise VerificationRequiredError(
                "Audio guidance can only be generated for verified medication plans."
            )

        transcript = self._build_transcript(record, request)
        provider = self._select_provider()
        result = await provider.synthesize(
            prescription_id=record.id,
            medication_id=request.medicationId,
            language=request.language,
            transcript=transcript,
        )

        logger.info(
            "Generated audio guidance",
            extra={
                "prescription_id": record.id,
                "medication_id": request.medicationId,
                "language": request.language,
                "provider": provider.provider_name,
                "is_placeholder": result.isPlaceholderAudio,
            },
        )
        return result
