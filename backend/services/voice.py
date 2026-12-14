"""Voice synthesis service for Sarvam Bulbul V4 Flash, ElevenLabs, Gemini, and audio caching."""

from __future__ import annotations

import asyncio
import base64
import binascii
from collections import OrderedDict, deque
from dataclasses import dataclass
from datetime import datetime, timezone
import io
import logging
import re
import time
from typing import AsyncIterator, Protocol
import wave

import httpx

from backend.config import Settings
from backend.exceptions import (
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
from backend.services.narration import (
    PreparedNarration,
    prepare_medication_narration,
)

logger = logging.getLogger(__name__)

_SARVAM_TTS_LANGS: dict[LanguageCode, str] = {
    "en": "en-IN",
    "ta": "ta-IN",
    "hi": "hi-IN",
    "bn": "bn-IN",
    "te": "te-IN",
}

TAMIL_V4_FLASH_SPEAKERS: tuple[str, ...] = (
    "gokul_ta_narration",
    "vijay_ta_narration",
    "aravind_ta_ads",
    "aravind_ta_suspense",
)

_DEFAULT_V4_FLASH_SPEAKERS: dict[LanguageCode, str] = {
    "ta": "gokul_ta_narration",
    "en": "simran_en_customer",
    "hi": "shubh_enhi_ads",
    "bn": "shubh_enhi_ads",
    "te": "shubh_enhi_ads",
}

_NON_RETRYABLE_AUTH_STATUSES = {401, 403}


def _detect_and_validate_audio_bytes(
    audio_bytes: bytes,
    *,
    provider: str,
    request_id: str | None = None,
) -> str:
    """Validate that raw bytes represent a real audio stream and return its MIME type."""
    if not audio_bytes or len(audio_bytes) < 45:
        raise ProviderUnavailableError(
            f"Voice provider ({provider}) returned an empty or truncated audio payload.",
            provider=provider,
            request_id=request_id,
            retryable=True,
        )

    stripped = audio_bytes.lstrip()
    if stripped[:1] in {b"{", b"[", b"<"}:
        raise ProviderUnavailableError(
            f"Voice provider ({provider}) returned text/markup instead of audio bytes.",
            provider=provider,
            request_id=request_id,
            retryable=False,
        )

    if audio_bytes[:4] == b"RIFF" and audio_bytes[8:12] == b"WAVE":
        if len(audio_bytes) <= 44:
            logger.warning(
                "WAV payload truncated",
                extra={
                    "provider": provider,
                    "request_id": request_id,
                    "decoded_audio_byte_length": len(audio_bytes),
                    "wav_header_valid": False,
                },
            )
            raise ProviderUnavailableError(
                f"Voice provider ({provider}) returned a WAV header with no audio frames.",
                provider=provider,
                request_id=request_id,
                retryable=True,
            )
        try:
            with wave.open(io.BytesIO(audio_bytes), "rb") as wav_file:
                nchannels = wav_file.getnchannels()
                sampwidth = wav_file.getsampwidth()
                framerate = wav_file.getframerate()
                nframes = wav_file.getnframes()
        except (wave.Error, EOFError) as exc:
            logger.warning(
                "Invalid WAV header or format",
                extra={
                    "provider": provider,
                    "request_id": request_id,
                    "decoded_audio_byte_length": len(audio_bytes),
                    "wav_header_valid": False,
                    "error": str(exc),
                },
            )
            raise ProviderUnavailableError(
                f"Voice provider ({provider}) returned an invalid WAV header or format.",
                provider=provider,
                request_id=request_id,
                retryable=True,
            ) from exc

        if nchannels < 1 or sampwidth < 1 or framerate <= 0 or nframes <= 0:
            logger.warning(
                "Empty or invalid WAV stream parameters",
                extra={
                    "provider": provider,
                    "request_id": request_id,
                    "decoded_audio_byte_length": len(audio_bytes),
                    "wav_header_valid": False,
                    "wav_channels": nchannels,
                    "wav_sample_width": sampwidth,
                    "wav_sample_rate": framerate,
                    "wav_frames": nframes,
                },
            )
            raise ProviderUnavailableError(
                f"Voice provider ({provider}) returned a WAV header with no audio frames.",
                provider=provider,
                request_id=request_id,
                retryable=True,
            )

        logger.info(
            "WAV audio header validated",
            extra={
                "provider": provider,
                "request_id": request_id,
                "decoded_audio_byte_length": len(audio_bytes),
                "wav_header_valid": True,
                "wav_channels": nchannels,
                "wav_sample_width": sampwidth,
                "wav_sample_rate": framerate,
                "wav_frames": nframes,
            },
        )
        return "audio/wav"

    if audio_bytes[:3] == b"ID3" or (
        len(audio_bytes) >= 2 and audio_bytes[0] == 0xFF and (audio_bytes[1] & 0xE0) == 0xE0
    ):
        return "audio/mpeg"

    if audio_bytes[:4] == b"OggS":
        return "audio/ogg"

    if audio_bytes[:4] == b"fLaC":
        return "audio/flac"

    raise ProviderUnavailableError(
        f"Voice provider ({provider}) returned an unrecognized audio format.",
        provider=provider,
        request_id=request_id,
        retryable=False,
    )


def _extract_safe_error_meta(response: httpx.Response) -> tuple[str | None, str]:
    """Extract request_id and safe error summary without ever touching secrets."""
    request_id = (
        response.headers.get("x-request-id")
        or response.headers.get("request-id")
        or None
    )
    summary = f"HTTP {response.status_code}"
    try:
        data = response.json()
        if isinstance(data, dict):
            err = data.get("error") if isinstance(data.get("error"), dict) else data.get("detail")
            if isinstance(err, dict):
                request_id = request_id or (
                    str(err.get("request_id")) if err.get("request_id") else None
                )
                code = err.get("code") or err.get("status")
                msg = err.get("message")
                if code and msg:
                    summary = f"HTTP {response.status_code} ({code}: {msg})"
                elif msg:
                    summary = f"HTTP {response.status_code} ({msg})"
            elif isinstance(err, str) and err.strip():
                summary = f"HTTP {response.status_code} ({err.strip()})"
            elif isinstance(data.get("message"), str):
                summary = f"HTTP {response.status_code} ({data['message'].strip()})"
            if not request_id and data.get("request_id"):
                request_id = str(data["request_id"])
    except Exception:
        pass
    return request_id, summary


@dataclass(frozen=True)
class AudioDiagnosticEntry:
    """Recorded diagnostic metadata for every TTS synthesis attempt or cache hit."""

    timestamp: str
    prescriptionId: str
    medicationId: str | None
    language: LanguageCode
    languageCode: str
    provider: str
    model: str | None
    durationMs: float
    requestId: str | None
    success: bool
    cached: bool
    upstreamStatusCode: int | None = None
    error: str | None = None


@dataclass(frozen=True)
class CachedAudioArtifact:
    """In-memory cached audio payload bound to prescription, language, narration hash, and model."""

    response: AudioGuidanceResponse
    audio_bytes: bytes
    mime_type: str
    created_at: float


class AudioCache:
    """Bounded LRU + TTL cache keyed by prescription, medication, language, narration hash, and model."""

    def __init__(self, *, max_entries: int = 256, ttl_seconds: float = 3600.0) -> None:
        self._max_entries = max_entries
        self._ttl_seconds = ttl_seconds
        self._store: OrderedDict[tuple[str, ...], CachedAudioArtifact] = OrderedDict()

    @staticmethod
    def make_key(
        *,
        prescription_id: str,
        medication_id: str | None,
        language: LanguageCode,
        narration_hash: str,
        provider_scope: str,
        model_version: str,
    ) -> tuple[str, ...]:
        return (
            prescription_id,
            medication_id or "__full__",
            language,
            narration_hash,
            provider_scope,
            model_version,
        )

    def get(self, key: tuple[str, ...]) -> CachedAudioArtifact | None:
        item = self._store.get(key)
        if item is None:
            return None
        if (time.monotonic() - item.created_at) > self._ttl_seconds:
            self._store.pop(key, None)
            return None
        self._store.move_to_end(key)
        return item

    def put(self, key: tuple[str, ...], artifact: CachedAudioArtifact) -> None:
        self._store[key] = artifact
        self._store.move_to_end(key)
        while len(self._store) > self._max_entries:
            self._store.popitem(last=False)

    def invalidate_prescription(self, prescription_id: str) -> int:
        keys_to_remove = [k for k in self._store if k[0] == prescription_id]
        for key in keys_to_remove:
            self._store.pop(key, None)
        return len(keys_to_remove)

    def clear(self) -> None:
        self._store.clear()

    def __len__(self) -> int:
        return len(self._store)


class VoiceSynthesisProvider(Protocol):
    """Interface for text-to-speech providers."""

    provider_name: str
    model_name: str

    async def synthesize(
        self,
        *,
        prescription_id: str,
        medication_id: str | None,
        language: LanguageCode,
        transcript: str,
    ) -> AudioGuidanceResponse: ...


class ElevenLabsVoiceProvider:
    """Calls ElevenLabs TTS API via HTTPX with multilingual model and bounded error handling."""

    provider_name = "elevenlabs"

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._client = client
        self.model_name = settings.elevenlabs_model_id
        self._auth_failed = False

    @property
    def is_configured(self) -> bool:
        return bool(
            self._settings.elevenlabs_enabled
            and self._settings.elevenlabs_api_key
            and self._settings.elevenlabs_voice_id
        )

    @property
    def auth_failed(self) -> bool:
        return self._auth_failed

    async def verify_auth(self) -> bool:
        """Validate ElevenLabs API key via GET /v1/user without exposing credentials."""
        if not self.is_configured:
            return False
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(
            timeout=httpx.Timeout(min(8.0, self._settings.tts_timeout_seconds), connect=4.0)
        )
        try:
            response = await client.get(
                f"{self._settings.elevenlabs_base_url}/v1/user",
                headers={"xi-api-key": self._settings.elevenlabs_api_key},
            )
            if response.status_code in _NON_RETRYABLE_AUTH_STATUSES:
                self._auth_failed = True
                return False
            self._auth_failed = False
            return response.status_code < 400
        except httpx.HTTPError:
            return False
        finally:
            if owns_client:
                await client.aclose()

    async def synthesize(
        self,
        *,
        prescription_id: str,
        medication_id: str | None,
        language: LanguageCode,
        transcript: str,
    ) -> AudioGuidanceResponse:
        if not self._settings.elevenlabs_enabled:
            raise ProviderUnavailableError(
                "Voice provider (ElevenLabs) is disabled by configuration.",
                provider=self.provider_name,
                retryable=False,
            )
        if not self._settings.elevenlabs_api_key or not self._settings.elevenlabs_voice_id:
            raise ProviderUnavailableError(
                "Voice provider (ElevenLabs) is unavailable: ELEVENLABS_API_KEY or ELEVENLABS_VOICE_ID is not configured.",
                provider=self.provider_name,
                retryable=False,
            )

        endpoint = (
            f"{self._settings.elevenlabs_base_url}/v1/text-to-speech/"
            f"{self._settings.elevenlabs_voice_id}"
        )
        owns_client = self._client is None
        timeout = httpx.Timeout(self._settings.tts_timeout_seconds, connect=5.0)
        client = self._client or httpx.AsyncClient(timeout=timeout)
        started = time.perf_counter()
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
                    "model_id": self._settings.elevenlabs_model_id,
                },
            )
        except httpx.HTTPError as exc:
            logger.error("ElevenLabs transport error", extra={"error": str(exc)})
            raise ProviderUnavailableError(
                f"Voice provider (ElevenLabs) request failed: {exc}",
                provider=self.provider_name,
                retryable=True,
            ) from exc
        finally:
            if owns_client:
                await client.aclose()

        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        if response.status_code >= 400:
            req_id, summary = _extract_safe_error_meta(response)
            if response.status_code in _NON_RETRYABLE_AUTH_STATUSES:
                self._auth_failed = True
            raise ProviderUnavailableError(
                f"Voice provider (ElevenLabs) returned {summary}.",
                provider=self.provider_name,
                upstream_status_code=response.status_code,
                request_id=req_id,
                retryable=response.status_code not in _NON_RETRYABLE_AUTH_STATUSES,
            )

        req_id = response.headers.get("request-id") or response.headers.get("x-request-id")
        content_type = (response.headers.get("content-type") or "").lower()
        response_byte_length = len(response.content)
        logger.info(
            "ElevenLabs TTS response received",
            extra={
                "provider": self.provider_name,
                "request_id": req_id,
                "response_content_type": content_type,
                "response_byte_length": response_byte_length,
                "decoded_audio_byte_length": response_byte_length,
            },
        )
        mime_type = _detect_and_validate_audio_bytes(
            response.content,
            provider=self.provider_name,
            request_id=req_id,
        )
        audio_b64 = base64.b64encode(response.content).decode("ascii")
        return AudioGuidanceResponse(
            prescriptionId=prescription_id,
            medicationId=medication_id,
            language=language,
            languageCode=_SARVAM_TTS_LANGS[language],
            transcript=transcript,
            audioUrl=f"data:{mime_type};base64,{audio_b64}",
            isPlaceholderAudio=False,
            provider=self.provider_name,
            model=self._settings.elevenlabs_model_id,
            durationMs=duration_ms,
            requestId=req_id,
            cached=False,
            success=True,
        )


class SarvamVoiceProvider:
    """Calls Sarvam AI Bulbul V4 Flash TTS API via HTTPX with Tamil speaker validation."""

    provider_name = "sarvam"

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._client = client
        self.model_name = settings.sarvam_tts_model

    def resolve_speaker(self, language: LanguageCode) -> str:
        """Select a valid speaker compatible with Bulbul V4 Flash and the target language."""
        configured = (self._settings.sarvam_tts_speaker or "").strip()
        if language == "ta":
            if configured in TAMIL_V4_FLASH_SPEAKERS or "_ta_" in configured:
                return configured
            return _DEFAULT_V4_FLASH_SPEAKERS["ta"]
        if configured and "_ta_" not in configured:
            return configured
        return _DEFAULT_V4_FLASH_SPEAKERS.get(language, "simran_en_customer")

    def build_request_payload(
        self,
        *,
        language: LanguageCode,
        transcript: str,
        codec: str | None = None,
    ) -> dict[str, object]:
        """Build the official Bulbul V4 Flash REST/stream payload."""
        resolved_codec = codec or self._settings.sarvam_tts_codec
        return {
            "text": transcript,
            "language_code": _SARVAM_TTS_LANGS[language],
            "model": self._settings.sarvam_tts_model,
            "speaker": self.resolve_speaker(language),
            "pace": self._settings.sarvam_tts_pace,
            "speech_sample_rate": self._settings.sarvam_tts_sample_rate,
            "output_audio_codec": resolved_codec,
        }

    async def _post_with_bounded_retry(
        self,
        endpoint: str,
        payload: dict[str, object],
    ) -> httpx.Response:
        max_retries = max(0, min(2, self._settings.tts_max_retries))
        timeout = httpx.Timeout(self._settings.tts_timeout_seconds, connect=5.0)
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=timeout)
        last_exc: Exception | None = None

        try:
            for attempt in range(max_retries + 1):
                try:
                    response = await client.post(
                        endpoint,
                        headers={
                            "api-subscription-key": self._settings.sarvam_api_key,
                            "Content-Type": "application/json",
                        },
                        json=payload,
                    )
                except httpx.HTTPError as exc:
                    last_exc = exc
                    if attempt < max_retries:
                        await asyncio.sleep(0.35 * (attempt + 1))
                        continue
                    logger.error("Sarvam TTS transport error", extra={"error": str(exc)})
                    raise ProviderUnavailableError(
                        f"Voice provider (Sarvam TTS) request failed: {exc}",
                        provider=self.provider_name,
                        retryable=True,
                    ) from exc

                # Never retry invalid authentication credentials (401/403) or bad payloads (400/422).
                if response.status_code in _NON_RETRYABLE_AUTH_STATUSES or response.status_code in {400, 422}:
                    return response

                if response.status_code == 429:
                    retry_after_raw = response.headers.get("retry-after")
                    try:
                        retry_after = float(retry_after_raw) if retry_after_raw else 0.75
                    except ValueError:
                        retry_after = 0.75
                    if attempt < max_retries and retry_after <= 2.0:
                        await asyncio.sleep(retry_after)
                        continue
                    return response

                if response.status_code >= 500 and attempt < max_retries:
                    await asyncio.sleep(0.35 * (attempt + 1))
                    continue

                return response

            raise ProviderUnavailableError(
                f"Voice provider (Sarvam TTS) request failed: {last_exc}",
                provider=self.provider_name,
                retryable=True,
            )
        finally:
            if owns_client:
                await client.aclose()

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
                retryable=False,
            )

        endpoint = f"{self._settings.sarvam_base_url}/text-to-speech"
        payload = self.build_request_payload(language=language, transcript=transcript)
        started = time.perf_counter()
        response = await self._post_with_bounded_retry(endpoint, payload)
        duration_ms = round((time.perf_counter() - started) * 1000, 2)

        if response.status_code >= 400:
            req_id, summary = _extract_safe_error_meta(response)
            is_auth_err = response.status_code in _NON_RETRYABLE_AUTH_STATUSES
            raise ProviderUnavailableError(
                f"Voice provider (Sarvam TTS) returned {summary}.",
                provider=self.provider_name,
                upstream_status_code=response.status_code,
                request_id=req_id,
                retryable=not is_auth_err,
            )

        content_type = (response.headers.get("content-type") or "").lower()
        response_byte_length = len(response.content)
        req_id = response.headers.get("x-request-id") or response.headers.get("request-id")
        if content_type.startswith("audio/"):
            audio_bytes = response.content
        else:
            try:
                body = response.json()
                if not isinstance(body, dict):
                    raise ValueError("Sarvam response body is not a JSON object")
                req_id = req_id or (str(body["request_id"]) if body.get("request_id") else None)
                audios = body.get("audios")
                if not isinstance(audios, list) or not audios:
                    raise ValueError("Sarvam response missing non-empty 'audios' list")
                raw_audio_entry = audios[0]
                if not isinstance(raw_audio_entry, str):
                    raise ValueError("Sarvam 'audios[0]' is not a string")
                audio_b64 = re.sub(r"\s+", "", raw_audio_entry)
                if not audio_b64:
                    raise ValueError("Empty audio payload")
                if audio_b64.startswith("data:") and "," in audio_b64:
                    audio_b64 = audio_b64.split(",", 1)[1]
                audio_bytes = base64.b64decode(audio_b64, validate=True)
                if not audio_bytes:
                    raise ValueError("Decoded audio bytes are empty")
            except (KeyError, IndexError, TypeError, ValueError, binascii.Error) as exc:
                logger.warning(
                    "Sarvam TTS returned invalid audio payload",
                    extra={
                        "provider": self.provider_name,
                        "request_id": req_id,
                        "response_content_type": content_type,
                        "response_byte_length": response_byte_length,
                        "error": str(exc),
                    },
                )
                raise ProviderUnavailableError(
                    "Voice provider (Sarvam TTS) returned an invalid audio payload.",
                    provider=self.provider_name,
                    request_id=req_id,
                    retryable=True,
                ) from exc

        logger.info(
            "Sarvam TTS audio decoded",
            extra={
                "provider": self.provider_name,
                "request_id": req_id,
                "response_content_type": content_type,
                "response_byte_length": response_byte_length,
                "decoded_audio_byte_length": len(audio_bytes),
            },
        )
        mime_type = _detect_and_validate_audio_bytes(
            audio_bytes,
            provider=self.provider_name,
            request_id=req_id,
        )
        encoded_b64 = base64.b64encode(audio_bytes).decode("ascii")
        return AudioGuidanceResponse(
            prescriptionId=prescription_id,
            medicationId=medication_id,
            language=language,
            languageCode=_SARVAM_TTS_LANGS[language],
            transcript=transcript,
            audioUrl=f"data:{mime_type};base64,{encoded_b64}",
            isPlaceholderAudio=False,
            provider=self.provider_name,
            model=self._settings.sarvam_tts_model,
            durationMs=duration_ms,
            requestId=req_id,
            cached=False,
            success=True,
        )

    async def stream_synthesize(
        self,
        *,
        language: LanguageCode,
        transcript: str,
    ) -> tuple[AsyncIterator[bytes], str, str | None]:
        """Stream audio bytes from Sarvam /text-to-speech/stream (MP3 by default)."""
        if not self._settings.sarvam_api_key:
            raise ProviderUnavailableError(
                "Voice provider (Sarvam TTS) is unavailable: SARVAM_API_KEY is not configured.",
                provider=self.provider_name,
                retryable=False,
            )

        endpoint = f"{self._settings.sarvam_base_url}/text-to-speech/stream"
        payload = self.build_request_payload(
            language=language,
            transcript=transcript,
            codec="mp3",
        )
        timeout = httpx.Timeout(self._settings.tts_timeout_seconds, connect=5.0)
        client = self._client or httpx.AsyncClient(timeout=timeout)
        owns_client = self._client is None

        req = client.build_request(
            "POST",
            endpoint,
            headers={
                "api-subscription-key": self._settings.sarvam_api_key,
                "Content-Type": "application/json",
            },
            json=payload,
        )
        try:
            response = await client.send(req, stream=True)
        except httpx.HTTPError as exc:
            if owns_client:
                await client.aclose()
            raise ProviderUnavailableError(
                f"Voice provider (Sarvam TTS stream) request failed: {exc}",
                provider=self.provider_name,
                retryable=True,
            ) from exc

        if response.status_code >= 400:
            await response.aread()
            req_id, summary = _extract_safe_error_meta(response)
            await response.aclose()
            if owns_client:
                await client.aclose()
            raise ProviderUnavailableError(
                f"Voice provider (Sarvam TTS stream) returned {summary}.",
                provider=self.provider_name,
                upstream_status_code=response.status_code,
                request_id=req_id,
                retryable=response.status_code not in _NON_RETRYABLE_AUTH_STATUSES,
            )

        req_id = response.headers.get("x-request-id") or response.headers.get("request-id")
        media_type = (response.headers.get("content-type") or "audio/mpeg").split(";")[0].strip()
        logger.info(
            "Sarvam TTS stream opened",
            extra={
                "provider": self.provider_name,
                "request_id": req_id,
                "response_content_type": media_type,
            },
        )

        async def _chunk_iter() -> AsyncIterator[bytes]:
            try:
                async for chunk in response.aiter_bytes(chunk_size=8192):
                    if chunk:
                        yield chunk
            finally:
                await response.aclose()
                if owns_client:
                    await client.aclose()

        return _chunk_iter(), media_type, req_id


class GeminiVoiceProvider:
    """Calls Google Gemini TTS API via HTTPX and wraps L16 PCM output into a playable WAV stream."""

    provider_name = "gemini"

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._client = client
        self.model_name = settings.gemini_tts_model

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
                retryable=False,
            )

        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._settings.gemini_tts_model}:generateContent"
        )
        owns_client = self._client is None
        timeout = httpx.Timeout(self._settings.tts_timeout_seconds, connect=5.0)
        client = self._client or httpx.AsyncClient(timeout=timeout)
        started = time.perf_counter()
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
                retryable=True,
            ) from exc
        finally:
            if owns_client:
                await client.aclose()

        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        if response.status_code >= 400:
            req_id, summary = _extract_safe_error_meta(response)
            raise ProviderUnavailableError(
                f"Voice provider (Gemini TTS) returned {summary}.",
                provider=self.provider_name,
                upstream_status_code=response.status_code,
                request_id=req_id,
                retryable=response.status_code not in _NON_RETRYABLE_AUTH_STATUSES,
            )

        try:
            payload = response.json()
            inline = payload["candidates"][0]["content"]["parts"][0]["inlineData"]
            raw_b64 = re.sub(r"\s+", "", str(inline["data"]))
            mime_type = str(inline.get("mimeType") or "audio/L16;codec=pcm;rate=24000")
            if not raw_b64:
                raise ValueError("Empty audio data")
            audio_bytes = base64.b64decode(raw_b64)
            if "l16" in mime_type.lower() or "pcm" in mime_type.lower():
                final_bytes = self._pcm_to_wav_bytes(audio_bytes, mime_type)
            else:
                final_bytes = audio_bytes
            logger.info(
                "Gemini TTS audio decoded",
                extra={
                    "provider": self.provider_name,
                    "response_content_type": response.headers.get("content-type") or "",
                    "response_byte_length": len(response.content),
                    "decoded_audio_byte_length": len(final_bytes),
                },
            )
            validated_mime = _detect_and_validate_audio_bytes(final_bytes, provider=self.provider_name)
            audio_url = f"data:{validated_mime};base64,{base64.b64encode(final_bytes).decode('ascii')}"
        except (KeyError, IndexError, TypeError, ValueError, binascii.Error) as exc:
            raise ProviderUnavailableError(
                "Voice provider (Gemini TTS) returned an invalid audio payload.",
                provider=self.provider_name,
                retryable=True,
            ) from exc

        return AudioGuidanceResponse(
            prescriptionId=prescription_id,
            medicationId=medication_id,
            language=language,
            languageCode=_SARVAM_TTS_LANGS[language],
            transcript=transcript,
            audioUrl=audio_url,
            isPlaceholderAudio=False,
            provider=self.provider_name,
            model=self._settings.gemini_tts_model,
            durationMs=duration_ms,
            cached=False,
            success=True,
        )


class PlaceholderVoiceProvider:
    """Explicit placeholder audio response (only when voice_provider='placeholder' or demo has zero keys)."""

    provider_name = "placeholder"
    model_name = "placeholder"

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
            languageCode=_SARVAM_TTS_LANGS[language],
            transcript=transcript,
            audioUrl=None,
            isPlaceholderAudio=True,
            provider=self.provider_name,
            model=self.model_name,
            durationMs=0.0,
            cached=False,
            success=True,
        )


class VoiceService:
    """Enforces verification gate, narration validation, explicit provider routing, caching, and diagnostics."""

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
        self._cache = AudioCache()
        self._inflight: dict[tuple[str, ...], asyncio.Task[AudioGuidanceResponse]] = {}
        self._diagnostics: deque[AudioDiagnosticEntry] = deque(maxlen=100)

    def _elevenlabs_ready_as_secondary(self) -> bool:
        if not (
            self._settings.elevenlabs_enabled
            and self._settings.elevenlabs_api_key
            and self._settings.elevenlabs_voice_id
        ):
            return False
        auth_failed = getattr(self._elevenlabs, "auth_failed", False)
        return not bool(auth_failed)

    def _select_candidates(self, language: LanguageCode) -> list[VoiceSynthesisProvider]:
        mode = self._settings.voice_provider
        if mode == "elevenlabs":
            return [self._elevenlabs]
        if mode == "sarvam":
            return [self._sarvam]
        if mode == "gemini":
            return [self._gemini]
        if mode == "placeholder":
            return [self._placeholder]

        # Explicit, language-aware routing in "auto" mode:
        # For Tamil ("ta"): Primary = Sarvam AI, Secondary = ElevenLabs (only if enabled & not failed auth).
        # Never sequentially chain Gemini -> Sarvam -> ElevenLabs for Tamil, and never fake success with placeholder!
        if language == "ta":
            candidates: list[VoiceSynthesisProvider] = []
            if self._settings.sarvam_api_key:
                candidates.append(self._sarvam)
            if self._elevenlabs_ready_as_secondary():
                candidates.append(self._elevenlabs)
            if not candidates:
                # Even without keys, return [sarvam] so a clear structured ProviderUnavailableError is raised
                # instead of returning a fake HTTP 200 placeholder for Tamil.
                return [self._sarvam]
            return candidates

        # Non-Tamil languages:
        candidates = []
        if language == "en":
            if self._elevenlabs_ready_as_secondary():
                candidates.append(self._elevenlabs)
            if self._settings.sarvam_api_key:
                candidates.append(self._sarvam)
            if self._settings.gemini_api_key:
                candidates.append(self._gemini)
        else:
            if self._settings.sarvam_api_key:
                candidates.append(self._sarvam)
            if self._elevenlabs_ready_as_secondary():
                candidates.append(self._elevenlabs)
            if self._settings.gemini_api_key:
                candidates.append(self._gemini)

        if not candidates:
            if self._settings.enable_synthetic_demo_data:
                return [self._placeholder]
            return [self._sarvam]
        return candidates

    def _record_diagnostic(self, entry: AudioDiagnosticEntry) -> None:
        self._diagnostics.append(entry)
        log_fn = logger.info if entry.success else logger.warning
        log_fn(
            "TTS diagnostic event",
            extra={
                "prescription_id": entry.prescriptionId,
                "medication_id": entry.medicationId,
                "language": entry.language,
                "language_code": entry.languageCode,
                "provider": entry.provider,
                "model": entry.model,
                "duration_ms": entry.durationMs,
                "request_id": entry.requestId,
                "success": entry.success,
                "cached": entry.cached,
                "upstream_status_code": entry.upstreamStatusCode,
                "error": entry.error,
            },
        )

    def get_diagnostics(self) -> list[dict[str, object]]:
        """Return recent TTS diagnostic entries (most recent first)."""
        return [
            {
                "timestamp": item.timestamp,
                "prescriptionId": item.prescriptionId,
                "medicationId": item.medicationId,
                "language": item.language,
                "languageCode": item.languageCode,
                "provider": item.provider,
                "model": item.model,
                "durationMs": item.durationMs,
                "requestId": item.requestId,
                "success": item.success,
                "cached": item.cached,
                "upstreamStatusCode": item.upstreamStatusCode,
                "error": item.error,
            }
            for item in reversed(self._diagnostics)
        ]

    def invalidate_prescription_cache(self, prescription_id: str) -> int:
        """Invalidate cached audio whenever a prescription or translation changes."""
        return self._cache.invalidate_prescription(prescription_id)

    def get_cached_audio_artifact(self, cache_key_str: str) -> CachedAudioArtifact | None:
        """Look up a cached audio artifact by stringified cache token if needed."""
        for key, artifact in list(self._cache._store.items()):
            if "|".join(key) == cache_key_str:
                return self._cache.get(key)
        return None

    async def _synthesize_uncached(
        self,
        *,
        record: PrescriptionRecord,
        request: GenerateAudioRequest,
        prepared: PreparedNarration,
        candidates: list[VoiceSynthesisProvider],
        cache_key: tuple[str, ...],
    ) -> AudioGuidanceResponse:
        errors: list[ProviderUnavailableError] = []

        for idx, provider in enumerate(candidates):
            started = time.perf_counter()
            model_name = getattr(provider, "model_name", None)
            try:
                result = await provider.synthesize(
                    prescription_id=record.id,
                    medication_id=request.medicationId,
                    language=request.language,
                    transcript=prepared.transcript,
                )
                duration_ms = result.durationMs if result.durationMs is not None else round(
                    (time.perf_counter() - started) * 1000, 2
                )
                if not result.isPlaceholderAudio and not result.audioUrl:
                    raise ProviderUnavailableError(
                        f"Voice provider ({provider.provider_name}) returned no audio content.",
                        provider=provider.provider_name,
                        retryable=True,
                    )

                final_result = result.model_copy(
                    update={
                        "languageCode": prepared.language_code,
                        "provider": result.provider or provider.provider_name,
                        "model": result.model or model_name,
                        "durationMs": duration_ms,
                        "cached": False,
                        "success": True,
                    }
                )
                self._record_diagnostic(
                    AudioDiagnosticEntry(
                        timestamp=datetime.now(timezone.utc).isoformat(),
                        prescriptionId=record.id,
                        medicationId=request.medicationId,
                        language=request.language,
                        languageCode=prepared.language_code,
                        provider=final_result.provider or provider.provider_name,
                        model=final_result.model,
                        durationMs=duration_ms,
                        requestId=final_result.requestId,
                        success=True,
                        cached=False,
                    )
                )
                if not final_result.isPlaceholderAudio and final_result.audioUrl:
                    mime_type = "audio/mpeg"
                    audio_bytes = b""
                    if "," in final_result.audioUrl:
                        header, b64_part = final_result.audioUrl.split(",", 1)
                        mime_type = header.split(";")[0].replace("data:", "") or "audio/mpeg"
                        audio_bytes = base64.b64decode(b64_part)
                    self._cache.put(
                        cache_key,
                        CachedAudioArtifact(
                            response=final_result,
                            audio_bytes=audio_bytes,
                            mime_type=mime_type,
                            created_at=time.monotonic(),
                        ),
                    )
                return final_result
            except ProviderUnavailableError as exc:
                duration_ms = round((time.perf_counter() - started) * 1000, 2)
                errors.append(exc)
                self._record_diagnostic(
                    AudioDiagnosticEntry(
                        timestamp=datetime.now(timezone.utc).isoformat(),
                        prescriptionId=record.id,
                        medicationId=request.medicationId,
                        language=request.language,
                        languageCode=prepared.language_code,
                        provider=provider.provider_name,
                        model=model_name,
                        durationMs=duration_ms,
                        requestId=exc.request_id,
                        success=False,
                        cached=False,
                        upstreamStatusCode=exc.upstream_status_code,
                        error=exc.message,
                    )
                )
                is_last = idx == len(candidates) - 1
                if is_last:
                    if len(errors) == 1:
                        raise
                    combined = " | ".join(err.message for err in errors)
                    primary_err = errors[0]
                    raise ProviderUnavailableError(
                        f"All configured voice providers failed: {combined}",
                        provider=primary_err.provider,
                        upstream_status_code=primary_err.upstream_status_code,
                        request_id=primary_err.request_id,
                        retryable=any(err.retryable is not False for err in errors),
                    ) from exc

                logger.warning(
                    "Primary voice provider failed; switching to configured secondary provider",
                    extra={
                        "failed_provider": provider.provider_name,
                        "next_provider": candidates[idx + 1].provider_name,
                        "upstream_status_code": exc.upstream_status_code,
                    },
                )

        raise ProviderUnavailableError("No voice synthesis provider available.", provider="voice")

    async def generate_audio(
        self,
        record: PrescriptionRecord,
        request: GenerateAudioRequest,
    ) -> AudioGuidanceResponse:
        if not is_prescription_approved(record):
            raise VerificationRequiredError(
                "Audio guidance can only be generated for verified medication plans."
            )

        prepared = prepare_medication_narration(
            record,
            language=request.language,
            medication_id=request.medicationId,
            custom_text=request.text,
        )
        candidates = self._select_candidates(request.language)
        provider_scope = ",".join(c.provider_name for c in candidates)
        model_version = "|".join(str(getattr(c, "model_name", c.provider_name)) for c in candidates)
        cache_key = AudioCache.make_key(
            prescription_id=record.id,
            medication_id=request.medicationId,
            language=request.language,
            narration_hash=prepared.narration_hash,
            provider_scope=provider_scope,
            model_version=model_version,
        )

        cached_artifact = self._cache.get(cache_key)
        if cached_artifact is not None:
            cached_resp = cached_artifact.response.model_copy(
                update={"cached": True, "durationMs": 0.5}
            )
            self._record_diagnostic(
                AudioDiagnosticEntry(
                    timestamp=datetime.now(timezone.utc).isoformat(),
                    prescriptionId=record.id,
                    medicationId=request.medicationId,
                    language=request.language,
                    languageCode=prepared.language_code,
                    provider=cached_resp.provider or "cache",
                    model=cached_resp.model,
                    durationMs=0.5,
                    requestId=cached_resp.requestId,
                    success=True,
                    cached=True,
                )
            )
            return cached_resp

        existing_task = self._inflight.get(cache_key)
        if existing_task is not None and not existing_task.done():
            result = await asyncio.shield(existing_task)
            return result.model_copy(update={"cached": True})

        task = asyncio.create_task(
            self._synthesize_uncached(
                record=record,
                request=request,
                prepared=prepared,
                candidates=candidates,
                cache_key=cache_key,
            )
        )
        self._inflight[cache_key] = task
        try:
            return await task
        finally:
            if self._inflight.get(cache_key) is task:
                self._inflight.pop(cache_key, None)

    async def stream_tamil_audio(
        self,
        record: PrescriptionRecord,
        request: GenerateAudioRequest,
    ) -> tuple[AsyncIterator[bytes], str, PreparedNarration, str | None]:
        """Prepare & validate narration, then stream audio via Sarvam HTTP streaming (or cache)."""
        if not is_prescription_approved(record):
            raise VerificationRequiredError(
                "Audio guidance can only be generated for verified medication plans."
            )

        prepared = prepare_medication_narration(
            record,
            language=request.language,
            medication_id=request.medicationId,
            custom_text=request.text,
        )

        candidates = self._select_candidates(request.language)
        provider_scope = ",".join(c.provider_name for c in candidates)
        model_version = "|".join(str(getattr(c, "model_name", c.provider_name)) for c in candidates)
        cache_key = AudioCache.make_key(
            prescription_id=record.id,
            medication_id=request.medicationId,
            language=request.language,
            narration_hash=prepared.narration_hash,
            provider_scope=provider_scope,
            model_version=model_version,
        )
        cached_artifact = self._cache.get(cache_key)
        if cached_artifact is not None and cached_artifact.audio_bytes:
            async def _cached_iter() -> AsyncIterator[bytes]:
                yield cached_artifact.audio_bytes

            return _cached_iter(), cached_artifact.mime_type, prepared, cached_artifact.response.requestId

        if isinstance(self._sarvam, SarvamVoiceProvider) and self._settings.sarvam_api_key:
            started = time.perf_counter()
            stream_iter, media_type, req_id = await self._sarvam.stream_synthesize(
                language=request.language,
                transcript=prepared.transcript,
            )

            async def _tee_and_cache() -> AsyncIterator[bytes]:
                chunks: list[bytes] = []
                async for chunk in stream_iter:
                    chunks.append(chunk)
                    yield chunk
                full_bytes = b"".join(chunks)
                if full_bytes:
                    mime = _detect_and_validate_audio_bytes(full_bytes, provider="sarvam")
                    b64 = base64.b64encode(full_bytes).decode("ascii")
                    duration_ms = round((time.perf_counter() - started) * 1000, 2)
                    resp = AudioGuidanceResponse(
                        prescriptionId=record.id,
                        medicationId=request.medicationId,
                        language=request.language,
                        languageCode=prepared.language_code,
                        transcript=prepared.transcript,
                        audioUrl=f"data:{mime};base64,{b64}",
                        isPlaceholderAudio=False,
                        provider="sarvam",
                        model=self._settings.sarvam_tts_model,
                        durationMs=duration_ms,
                        requestId=req_id,
                        cached=False,
                        success=True,
                    )
                    self._cache.put(
                        cache_key,
                        CachedAudioArtifact(
                            response=resp,
                            audio_bytes=full_bytes,
                            mime_type=mime,
                            created_at=time.monotonic(),
                        ),
                    )
                    self._record_diagnostic(
                        AudioDiagnosticEntry(
                            timestamp=datetime.now(timezone.utc).isoformat(),
                            prescriptionId=record.id,
                            medicationId=request.medicationId,
                            language=request.language,
                            languageCode=prepared.language_code,
                            provider="sarvam",
                            model=self._settings.sarvam_tts_model,
                            durationMs=duration_ms,
                            requestId=req_id,
                            success=True,
                            cached=False,
                        )
                    )

            return _tee_and_cache(), media_type, prepared, req_id

        # Fallback to buffered synthesis if streaming isn't applicable
        generated = await self.generate_audio(record, request)
        if not generated.audioUrl or "," not in generated.audioUrl:
            raise ProviderUnavailableError(
                "No real audio stream could be generated.",
                provider=generated.provider or "voice",
            )
        header, b64_part = generated.audioUrl.split(",", 1)
        mime = header.split(";")[0].replace("data:", "") or "audio/mpeg"
        raw = base64.b64decode(b64_part)

        async def _single_iter() -> AsyncIterator[bytes]:
            yield raw

        return _single_iter(), mime, prepared, generated.requestId
