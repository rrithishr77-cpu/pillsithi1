"""Audio guidance routes: buffered synthesis, HTTP streaming, and diagnostics."""

from __future__ import annotations

import base64
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response, StreamingResponse

from backend.dependencies import AppContainer, get_container
from backend.exceptions import PrescriptionNotFoundError, ProviderUnavailableError
from backend.schemas.prescription import AudioGuidanceResponse, GenerateAudioRequest

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/prescriptions", tags=["Audio"])


def _audio_filename_for_mime(media_type: str) -> str:
    lowered = media_type.lower()
    if "wav" in lowered:
        return "pillsathi-audio.wav"
    if "mpeg" in lowered or "mp3" in lowered:
        return "pillsathi-audio.mp3"
    if "ogg" in lowered:
        return "pillsathi-audio.ogg"
    if "flac" in lowered:
        return "pillsathi-audio.flac"
    return "pillsathi-audio.bin"


@router.post("/{prescription_id}/audio", response_model=AudioGuidanceResponse)
async def generate_audio_guidance(
    prescription_id: str,
    payload: GenerateAudioRequest,
    request: Request,
    container: Annotated[AppContainer, Depends(get_container)],
) -> AudioGuidanceResponse | Response:
    """Generate spoken medication guidance for verified prescriptions."""
    record = await container.repository.get_prescription(prescription_id)
    if record is None:
        raise PrescriptionNotFoundError(
            f'Prescription "{prescription_id}" not found.'
        )

    result = await container.voice_service.generate_audio(record, payload)

    accept_header = (request.headers.get("accept") or "").lower()
    requested_format = (request.query_params.get("format") or "").strip().lower()
    wants_binary_audio = requested_format in {"audio", "wav", "mp3"} or (
        "audio/" in accept_header and "application/json" not in accept_header
    )
    if not wants_binary_audio:
        return result

    if not result.audioUrl or "," not in result.audioUrl:
        raise ProviderUnavailableError(
            "Generated audio did not contain playable audio bytes.",
            provider=result.provider or "voice",
            request_id=result.requestId,
            retryable=True,
        )

    header, b64_part = result.audioUrl.split(",", 1)
    media_type = header.split(";")[0].replace("data:", "").strip() or "audio/wav"
    audio_bytes = base64.b64decode(b64_part)
    filename = _audio_filename_for_mime(media_type)
    transcript_b64 = base64.b64encode(result.transcript.encode("utf-8")).decode("ascii")
    headers = {
        "Content-Disposition": f'inline; filename="{filename}"',
        "X-Audio-Language": result.language,
        "X-Audio-Language-Code": result.languageCode or "",
        "X-Audio-Transcript-Base64": transcript_b64,
        "Cache-Control": "no-store",
    }
    if result.requestId:
        headers["X-Audio-Request-Id"] = result.requestId
    logger.info(
        "Returning binary audio response",
        extra={
            "provider": result.provider,
            "request_id": result.requestId,
            "response_content_type": media_type,
            "response_byte_length": len(audio_bytes),
        },
    )
    return Response(content=audio_bytes, media_type=media_type, headers=headers)


@router.post("/{prescription_id}/audio/stream")
async def stream_audio_guidance(
    prescription_id: str,
    payload: GenerateAudioRequest,
    container: Annotated[AppContainer, Depends(get_container)],
) -> StreamingResponse:
    """Stream spoken medication guidance audio chunks (Sarvam HTTP streaming / cache)."""
    record = await container.repository.get_prescription(prescription_id)
    if record is None:
        raise PrescriptionNotFoundError(
            f'Prescription "{prescription_id}" not found.'
        )

    chunk_iter, media_type, prepared, request_id = await container.voice_service.stream_tamil_audio(
        record, payload
    )
    transcript_b64 = base64.b64encode(prepared.transcript.encode("utf-8")).decode("ascii")
    filename = _audio_filename_for_mime(media_type)
    headers = {
        "Content-Disposition": f'inline; filename="{filename}"',
        "X-Audio-Language": prepared.language,
        "X-Audio-Language-Code": prepared.language_code,
        "X-Audio-Transcript-Base64": transcript_b64,
        "Cache-Control": "no-store",
    }
    if request_id:
        headers["X-Audio-Request-Id"] = request_id

    return StreamingResponse(
        chunk_iter,
        media_type=media_type,
        headers=headers,
    )


@router.get("/audio/diagnostics")
async def get_audio_diagnostics(
    container: Annotated[AppContainer, Depends(get_container)],
) -> dict[str, object]:
    """Return recent TTS synthesis diagnostics without exposing credentials."""
    entries = container.voice_service.get_diagnostics()
    return {
        "count": len(entries),
        "entries": entries,
    }
