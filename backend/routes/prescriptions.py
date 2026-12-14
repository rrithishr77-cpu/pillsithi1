"""Prescription extraction, retrieval, and patient plan release routes."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends

from backend.dependencies import AppContainer, get_container
from backend.exceptions import PrescriptionNotFoundError
from backend.schemas.prescription import PrescriptionRecord

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/prescriptions", tags=["Prescriptions"])


@router.post("/{prescription_id}/extract", response_model=PrescriptionRecord)
async def extract_prescription(
    prescription_id: str,
    container: Annotated[AppContainer, Depends(get_container)],
) -> PrescriptionRecord:
    """Extract structured medication fields and preserve the immutable original extraction."""
    existing = await container.repository.get_prescription(prescription_id)
    upload = await container.repository.get_upload(prescription_id)
    if existing is None and upload is None:
        raise PrescriptionNotFoundError(
            f'Prescription "{prescription_id}" not found.'
        )

    extraction = await container.vision_service.extract_prescription(upload)
    saved = await container.repository.save_original_extraction(extraction)
    return saved


@router.get("/{prescription_id}", response_model=PrescriptionRecord)
async def get_prescription(
    prescription_id: str,
    container: Annotated[AppContainer, Depends(get_container)],
) -> PrescriptionRecord:
    """Fetch a prescription record by ID."""
    record = await container.repository.get_prescription(prescription_id)
    if record is None:
        raise PrescriptionNotFoundError(
            f'Prescription "{prescription_id}" not found.'
        )
    return record


@router.get("/{prescription_id}/plan", response_model=PrescriptionRecord)
async def get_patient_medication_plan(
    prescription_id: str,
    container: Annotated[AppContainer, Depends(get_container)],
) -> PrescriptionRecord:
    """Release patient medication plan ONLY after clinician verification succeeds."""
    record = await container.repository.get_prescription(prescription_id)
    if record is None:
        raise PrescriptionNotFoundError(
            f'Prescription "{prescription_id}" not found.'
        )

    verified_data = await container.repository.get_verified_data(prescription_id)
    return container.plan_builder.build_plan(record, verified_data)
