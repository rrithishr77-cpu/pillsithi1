"""Prescription extraction, retrieval, and patient plan release routes."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends

from backend.dependencies import AppContainer, get_container
from backend.exceptions import PrescriptionNotFoundError
from backend.schemas.prescription import (
    CaregiverOverviewResponse,
    PrescriptionRecord,
    UpdateLanguageRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/prescriptions", tags=["Prescriptions"])
caregiver_router = APIRouter(prefix="/api/caregiver", tags=["Caregiver"])


@router.get("", response_model=list[PrescriptionRecord])
async def list_prescriptions(
    container: Annotated[AppContainer, Depends(get_container)],
) -> list[PrescriptionRecord]:
    """List all stored prescriptions ordered by most recent first."""
    return await container.repository.list_prescriptions()


@caregiver_router.get("/overview", response_model=CaregiverOverviewResponse)
async def get_caregiver_overview(
    container: Annotated[AppContainer, Depends(get_container)],
) -> CaregiverOverviewResponse:
    """Return stored patients and prescriptions for the Caregiver Dashboard."""
    prescriptions = await container.repository.list_prescriptions()
    patients = await container.repository.list_patients(prescriptions)
    return CaregiverOverviewResponse(
        patients=patients,
        prescriptions=prescriptions,
    )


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


@router.patch("/{prescription_id}/language", response_model=PrescriptionRecord)
async def update_prescription_language(
    prescription_id: str,
    payload: UpdateLanguageRequest,
    container: Annotated[AppContainer, Depends(get_container)],
) -> PrescriptionRecord:
    """Persist updated preferred language for a prescription and its patient."""
    updated = await container.repository.update_preferred_language(
        prescription_id, payload.language
    )
    container.voice_service.invalidate_prescription_cache(prescription_id)
    return updated
