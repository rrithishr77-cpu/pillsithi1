"""Clinician verification route: POST /api/prescriptions/{id}/verify."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends

from backend.dependencies import AppContainer, get_container
from backend.exceptions import InvalidPrescriptionStateError, PrescriptionNotFoundError
from backend.schemas.prescription import PrescriptionRecord, VerificationConfirmRequest
from backend.services.normalizer import PrescriptionNormalizer

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/prescriptions", tags=["Verification"])


@router.post("/{prescription_id}/verify", response_model=PrescriptionRecord)
async def verify_prescription(
    prescription_id: str,
    payload: VerificationConfirmRequest,
    container: Annotated[AppContainer, Depends(get_container)],
) -> PrescriptionRecord:
    """Save clinician-verified data separately while preserving original extraction."""
    existing = await container.repository.get_prescription(prescription_id)
    if existing is None:
        raise PrescriptionNotFoundError(
            f'Prescription "{prescription_id}" not found.'
        )

    original = await container.repository.get_original_extraction(prescription_id)
    if original is None:
        raise InvalidPrescriptionStateError(
            "Prescription must be extracted before clinician verification."
        )

    verified_record = PrescriptionNormalizer.build_verified_record(
        existing=existing,
        request=payload,
    )
    saved = await container.repository.save_verification(verified_record)
    container.voice_service.invalidate_prescription_cache(prescription_id)

    logger.info(
        "Prescription verified by clinician",
        extra={
            "prescription_id": prescription_id,
            "verified_by": verified_record.verifiedBy,
            "medication_count": len(verified_record.medications),
        },
    )
    return saved
