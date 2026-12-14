"""Prescription upload route: POST /api/prescriptions/upload."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Annotated, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, UploadFile, status

from backend.database.repository import UploadRecord
from backend.database.seed_data import (
    SAMPLE_RX_IMAGE_DISCHARGE,
    SAMPLE_RX_IMAGE_HANDWRITTEN,
)
from backend.dependencies import AppContainer, get_container
from backend.exceptions import UploadValidationError
from backend.schemas.prescription import (
    LanguageCode,
    SampleKey,
    UploadPrescriptionResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/prescriptions", tags=["Prescriptions"])

ALLOWED_IMAGE_MIME_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
}


@router.post(
    "/upload",
    response_model=UploadPrescriptionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_prescription(
    container: Annotated[AppContainer, Depends(get_container)],
    file: Optional[UploadFile] = File(default=None),
    file_name: Optional[str] = Form(default=None),
    preferred_language: LanguageCode = Form(default="ta"),
    patient_name: Optional[str] = Form(default=None),
    sample_key: Optional[SampleKey] = Form(default=None),
) -> UploadPrescriptionResponse:
    """Accept a prescription image upload (or synthetic sample key) for pending extraction."""
    settings = container.settings
    file_bytes: bytes | None = None
    content_type: str | None = None
    resolved_file_name = (file_name or "").strip()

    if file is not None:
        content_type = (file.content_type or "").strip().lower()
        if content_type not in ALLOWED_IMAGE_MIME_TYPES:
            raise UploadValidationError(
                f"Unsupported file format ({content_type or 'unknown'}). "
                "Upload a JPG, PNG, or WebP prescription image."
            )
        file_bytes = await file.read()
        size_bytes = len(file_bytes)
        if size_bytes < settings.min_upload_size_bytes:
            raise UploadValidationError(
                "Uploaded image is too small or empty. Please upload a clear prescription image."
            )
        if size_bytes > settings.max_upload_size_bytes:
            raise UploadValidationError(
                f"Uploaded image exceeds {settings.max_upload_size_bytes // (1024 * 1024)} MB limit."
            )
        if not resolved_file_name:
            resolved_file_name = (file.filename or "prescription.jpg").strip()
    else:
        if sample_key is None:
            raise UploadValidationError(
                "Either an image file or a synthetic sample_key must be provided."
            )
        if not resolved_file_name:
            resolved_file_name = (
                "Cityside_Outpatient_Discharge_Rx.jpg"
                if sample_key == "rx_discharge"
                else "Oakwood_Clinic_Handwritten_Rx.jpg"
            )

    prescription_id = f"rx-{uuid4().hex[:10]}"
    uploaded_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    image_url = (
        SAMPLE_RX_IMAGE_DISCHARGE
        if sample_key == "rx_discharge"
        else SAMPLE_RX_IMAGE_HANDWRITTEN
    )

    upload_record = UploadRecord(
        id=prescription_id,
        fileName=resolved_file_name,
        imageUrl=image_url,
        preferredLanguage=preferred_language,
        patientName=patient_name.strip() if patient_name else None,
        sampleKey=sample_key,
        contentType=content_type,
        uploadedAt=uploaded_at,
        fileBytes=file_bytes,
    )
    saved = await container.repository.save_upload(upload_record)

    logger.info(
        "Prescription uploaded",
        extra={
            "prescription_id": saved.id,
            "preferred_language": saved.preferredLanguage,
            "has_file_bytes": saved.fileBytes is not None,
            "sample_key": saved.sampleKey,
        },
    )

    return UploadPrescriptionResponse(
        id=saved.id,
        fileName=saved.fileName,
        imageUrl=saved.imageUrl,
        preferredLanguage=saved.preferredLanguage,
        patientName=saved.patientName,
        verified=False,
        status="pending_verification",
        sampleKey=saved.sampleKey,
    )
