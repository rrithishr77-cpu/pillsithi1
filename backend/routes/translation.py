"""Translation route: POST /api/prescriptions/{id}/translate."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from backend.dependencies import AppContainer, get_container
from backend.exceptions import PrescriptionNotFoundError
from backend.schemas.prescription import (
    TranslatePrescriptionRequest,
    TranslatedPlanResponse,
)

router = APIRouter(prefix="/api/prescriptions", tags=["Translation"])


@router.post("/{prescription_id}/translate", response_model=TranslatedPlanResponse)
async def translate_prescription(
    prescription_id: str,
    payload: TranslatePrescriptionRequest,
    container: Annotated[AppContainer, Depends(get_container)],
) -> TranslatedPlanResponse:
    """Translate verified medication instructions into the requested patient language."""
    record = await container.repository.get_prescription(prescription_id)
    if record is None:
        raise PrescriptionNotFoundError(
            f'Prescription "{prescription_id}" not found.'
        )

    translated_meds = await container.translation_service.translate_prescription(
        record, payload.language
    )
    await container.repository.update_localized_medications(
        prescription_id, translated_meds
    )
    container.voice_service.invalidate_prescription_cache(prescription_id)

    return TranslatedPlanResponse(
        prescriptionId=record.id,
        language=payload.language,
        verified=True,
        status="verified",
        medications=translated_meds,
    )
