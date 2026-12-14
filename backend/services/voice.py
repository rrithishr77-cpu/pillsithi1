"""Voice synthesis service interfaces for ElevenLabs, Sarvam TTS, and placeholder transcripts."""

from __future__ import annotations

import base64
import io
import logging
import re
import wave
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


class GeminiVoiceProvider:
    """Calls Google Gemini TTS API via HTTPX and wraps L16 PCM output into a playable WAV stream."""

    provider_name = "gemini"

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._client = client

    @staticmethod
    def _pcm_to_wav_bytes(pcm_bytes: bytes, mime_type: str) -> bytes:
        rate_match = re.search(r"rate=(\d+)", mime_type)
        sample_rate = int(rate_match.group(1)) if rate_match else 24000
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(pcm_bytes)
        return buffer.getvalue()

    async def synthesize(
        self,
        *,
        prescription_id: str,
        medication_id: str | None,
        language: LanguageCode,
        transcript: str,
    ) -> AudioGuidanceResponse:
        if not self._settings.gemini_api_key:
            raise ProviderUnavailableError(
                "Voice provider (Gemini TTS) is unavailable: GEMINI_API_KEY is not configured.",
                provider=self.provider_name,
            )

        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._settings.gemini_tts_model}:generateContent"
        )
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=self._settings.ai_timeout_seconds)
        try:
            response = await client.post(
                endpoint,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": self._settings.gemini_api_key,
                },
                json={
                    "contents": [
                        {
                            "parts": [
                                {
                                    "text": (
                                        "Read the following verified medication instructions "
                                        f"clearly, calmly, and slowly for a patient: {transcript}"
                                    )
                                }
                            ]
                        }
                    ],
                    "generationConfig": {
                        "responseModalities": ["AUDIO"],
                        "speechConfig": {
                            "voiceConfig": {
                                "prebuiltVoiceConfig": {
                                    "voiceName": "Kore",
                                }
                            }
                        },
                    },
                },
            )
        except httpx.HTTPError as exc:
            logger.error("Gemini TTS transport error", extra={"error": str(exc)})
            raise ProviderUnavailableError(
                f"Voice provider (Gemini TTS) request failed: {exc}",
                provider=self.provider_name,
            ) from exc
        finally:
            if owns_client:
                await client.aclose()

        if response.status_code >= 400:
            raise ProviderUnavailableError(
                f"Voice provider (Gemini TTS) returned HTTP {response.status_code}.",
                provider=self.provider_name,
            )

        try:
            payload = response.json()
            inline = payload["candidates"][0]["content"]["parts"][0]["inlineData"]
            raw_b64 = str(inline["data"]).strip()
            mime_type = str(inline.get("mimeType") or "audio/L16;codec=pcm;rate=24000")
            if not raw_b64:
                raise ValueError("Empty audio data")
            audio_bytes = base64.b64decode(raw_b64)
            if "l16" in mime_type.lower() or "pcm" in mime_type.lower():
                wav_bytes = self._pcm_to_wav_bytes(audio_bytes, mime_type)
                audio_url = f"data:audio/wav;base64,{base64.b64encode(wav_bytes).decode('ascii')}"
            else:
                base_mime = mime_type.split(";")[0].strip() or "audio/wav"
                audio_url = f"data:{base_mime};base64,{raw_b64}"
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ProviderUnavailableError(
                "Voice provider (Gemini TTS) returned an invalid audio payload.",
                provider=self.provider_name,
            ) from exc

        return AudioGuidanceResponse(
            prescriptionId=prescription_id,
            medicationId=medication_id,
            language=language,
            transcript=transcript,
            audioUrl=audio_url,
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
        gemini_provider: VoiceSynthesisProvider | None = None,
        placeholder_provider: VoiceSynthesisProvider | None = None,
    ) -> None:
        self._settings = settings
        self._elevenlabs = elevenlabs_provider or ElevenLabsVoiceProvider(settings)
        self._sarvam = sarvam_provider or SarvamVoiceProvider(settings)
        self._gemini = gemini_provider or GeminiVoiceProvider(settings)
        self._placeholder = placeholder_provider or PlaceholderVoiceProvider()

    def _select_candidates(self) -> list[VoiceSynthesisProvider]:
        mode = self._settings.voice_provider
        if mode == "elevenlabs":
            return [self._elevenlabs]
        if mode == "sarvam":
            return [self._sarvam]
        if mode == "gemini":
            return [self._gemini]
        if mode == "placeholder":
            return [self._placeholder]

        # mode == "auto": try configured live TTS providers in order, falling back gracefully
        candidates: list[VoiceSynthesisProvider] = []
        if self._settings.elevenlabs_api_key and self._settings.elevenlabs_voice_id:
            candidates.append(self._elevenlabs)
        if self._settings.sarvam_api_key:
            candidates.append(self._sarvam)
        if self._settings.gemini_api_key:
            candidates.append(self._gemini)
        candidates.append(self._placeholder)
        return candidates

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
        candidates = self._select_candidates()
        result: AudioGuidanceResponse | None = None
        used_provider_name = candidates[-1].provider_name

        for idx, provider in enumerate(candidates):
            try:
                result = await provider.synthesize(
                    prescription_id=record.id,
                    medication_id=request.medicationId,
                    language=request.language,
                    transcript=transcript,
                )
                used_provider_name = provider.provider_name
                break
            except ProviderUnavailableError as exc:
                is_last = idx == len(candidates) - 1
                if is_last:
                    raise
                logger.warning(
                    "Voice provider unavailable in auto mode; trying next fallback",
                    extra={"failed_provider": provider.provider_name, "error": exc.message},
                )

        assert result is not None
        logger.info(
            "Generated audio guidance",
            extra={
                "prescription_id": record.id,
                "medication_id": request.medicationId,
                "language": request.language,
                "provider": used_provider_name,
                "is_placeholder": result.isPlaceholderAudio,
            },
        )
        return result
