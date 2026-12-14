"""Audio guidance route: POST /api/prescriptions/{id}/audio."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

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
