"""Audio guidance routes: buffered synthesis, HTTP streaming, and diagnostics."""

from __future__ import annotations

import base64
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from backend.dependencies import AppContainer, get_container
from backend.exceptions import PrescriptionNotFoundError
from backend.schemas.prescription import AudioGuidanceResponse, GenerateAudioRequest

router = APIRouter(prefix="/api/prescriptions", tags=["Audio"])


@router.post("/{prescription_id}/audio", response_model=AudioGuidanceResponse)
async def generate_audio_guidance(
    prescription_id: str,
    payload: GenerateAudioRequest,
    container: Annotated[AppContainer, Depends(get_container)],
) -> AudioGuidanceResponse:
    """Generate spoken medication guidance for verified prescriptions."""
    record = await container.repository.get_prescription(prescription_id)
    if record is None:
        raise PrescriptionNotFoundError(
            f'Prescription "{prescription_id}" not found.'
        )

    return await container.voice_service.generate_audio(record, payload)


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
    headers = {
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
