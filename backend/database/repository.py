"""Prescription repository with Supabase REST/Storage integration and local fallback."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

import httpx

from backend.config import Settings
from backend.database.seed_data import (
    SAMPLE_RX_IMAGE_DISCHARGE,
    SAMPLE_RX_IMAGE_HANDWRITTEN,
    build_seed_extraction_and_verification,
    get_seed_prescriptions,
)
from backend.exceptions import (
    InvalidPrescriptionStateError,
    PrescriptionNotFoundError,
    RepositoryError,
)
from backend.schemas.prescription import (
    LanguageCode,
    MedicationItem,
    OriginalExtractionRecord,
    PrescriptionRecord,
    SampleKey,
    VerifiedPrescriptionRecord,
)

logger = logging.getLogger(__name__)


@dataclass
class UploadRecord:
    """Metadata and optional file bytes stored at intake before extraction."""

    id: str
    fileName: str
    imageUrl: str
    preferredLanguage: LanguageCode
    patientName: str | None
    sampleKey: SampleKey | None
    contentType: str | None
    uploadedAt: str
    localFilePath: Path | None = None
    fileBytes: bytes | None = None


class PrescriptionRepository(Protocol):
    """Repository interface separating persistence from FastAPI route handlers."""

    async def save_upload(self, upload: UploadRecord) -> UploadRecord: ...

    async def get_upload(self, prescription_id: str) -> UploadRecord | None: ...

    async def save_original_extraction(
        self, extraction: OriginalExtractionRecord
    ) -> PrescriptionRecord: ...

    async def get_original_extraction(
        self, prescription_id: str
    ) -> OriginalExtractionRecord | None: ...

    async def get_prescription(self, prescription_id: str) -> PrescriptionRecord | None: ...

    async def save_verification(
        self, verified_record: VerifiedPrescriptionRecord
    ) -> PrescriptionRecord: ...

    async def get_verified_data(
        self, prescription_id: str
    ) -> VerifiedPrescriptionRecord | None: ...

    async def update_localized_medications(
        self,
        prescription_id: str,
        medications: list[MedicationItem],
    ) -> PrescriptionRecord: ...

    async def ping(self) -> bool: ...


class InMemoryPrescriptionRepository:
    """Async-safe in-memory repository with local disk upload storage and synthetic seeds."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._lock = asyncio.Lock()
        self._uploads: dict[str, UploadRecord] = {}
        self._original_extractions: dict[str, OriginalExtractionRecord] = {}
        self._verified_records: dict[str, VerifiedPrescriptionRecord] = {}
        self._prescriptions: dict[str, PrescriptionRecord] = {}

        if settings.enable_synthetic_demo_data:
            self._seed_demo_records()

    def _seed_demo_records(self) -> None:
        for record in get_seed_prescriptions():
            original, verified = build_seed_extraction_and_verification(record)
            self._original_extractions[record.id] = original
            self._prescriptions[record.id] = record.model_copy(deep=True)
            if verified is not None:
                self._verified_records[record.id] = verified

    async def save_upload(self, upload: UploadRecord) -> UploadRecord:
        async with self._lock:
            stored = upload
            if upload.fileBytes is not None:
                self._settings.local_upload_dir.mkdir(parents=True, exist_ok=True)
                safe_name = Path(upload.fileName).name or f"{upload.id}.bin"
                dest = self._settings.local_upload_dir / f"{upload.id}_{safe_name}"
                dest.write_bytes(upload.fileBytes)
                stored = UploadRecord(
                    id=upload.id,
                    fileName=upload.fileName,
                    imageUrl=upload.imageUrl,
                    preferredLanguage=upload.preferredLanguage,
                    patientName=upload.patientName,
                    sampleKey=upload.sampleKey,
                    contentType=upload.contentType,
                    uploadedAt=upload.uploadedAt,
                    localFilePath=dest,
                    fileBytes=upload.fileBytes,
                )

            self._uploads[upload.id] = stored
            default_image = (
                SAMPLE_RX_IMAGE_DISCHARGE
                if upload.sampleKey == "rx_discharge"
                else SAMPLE_RX_IMAGE_HANDWRITTEN
            )
            self._prescriptions[upload.id] = PrescriptionRecord(
                id=upload.id,
                patientId=f"pat-{upload.id}",
                patientName=(upload.patientName or "Uploaded Patient Record").strip(),
                patientAge=0,
                preferredLanguage=upload.preferredLanguage,
                prescribedBy="",
                clinicName="",
                prescriptionDate=datetime.now(timezone.utc).date().isoformat(),
                uploadedAt=upload.uploadedAt,
                imageUrl=upload.imageUrl or default_image,
                imageLabel=upload.fileName,
                verified=False,
                status="pending_verification",
                medications=[],
                isDemo=bool(upload.sampleKey),
            )
            return stored

    async def get_upload(self, prescription_id: str) -> UploadRecord | None:
        async with self._lock:
            return self._uploads.get(prescription_id)

    async def save_original_extraction(
        self, extraction: OriginalExtractionRecord
    ) -> PrescriptionRecord:
        async with self._lock:
            # Preserve the first original extraction snapshot if already recorded.
            if extraction.prescriptionId not in self._original_extractions:
                self._original_extractions[extraction.prescriptionId] = extraction.model_copy(
                    deep=True
                )

            normalized = extraction.normalizedPrescription.model_copy(
                deep=True,
                update={
                    "verified": False,
                    "status": "pending_verification",
                    "verifiedBy": None,
                    "verifiedAt": None,
                    "reviewerNotes": None,
                },
            )
            self._prescriptions[extraction.prescriptionId] = normalized
            return normalized.model_copy(deep=True)

    async def get_original_extraction(
        self, prescription_id: str
    ) -> OriginalExtractionRecord | None:
        async with self._lock:
            found = self._original_extractions.get(prescription_id)
            return found.model_copy(deep=True) if found else None

    async def get_prescription(self, prescription_id: str) -> PrescriptionRecord | None:
        async with self._lock:
            found = self._prescriptions.get(prescription_id)
            return found.model_copy(deep=True) if found else None

    async def save_verification(
        self, verified_record: VerifiedPrescriptionRecord
    ) -> PrescriptionRecord:
        async with self._lock:
            if verified_record.prescriptionId not in self._prescriptions:
                raise PrescriptionNotFoundError(
                    f'Prescription "{verified_record.prescriptionId}" not found.'
                )
            if verified_record.prescriptionId not in self._original_extractions:
                raise InvalidPrescriptionStateError(
                    "Prescription must be extracted before clinician verification."
                )

            # Store verified data separately; never mutate original_extraction.
            self._verified_records[verified_record.prescriptionId] = (
                verified_record.model_copy(deep=True)
            )
            snapshot = verified_record.prescriptionSnapshot.model_copy(deep=True)
            self._prescriptions[verified_record.prescriptionId] = snapshot
            return snapshot.model_copy(deep=True)

    async def get_verified_data(
        self, prescription_id: str
    ) -> VerifiedPrescriptionRecord | None:
        async with self._lock:
            found = self._verified_records.get(prescription_id)
            return found.model_copy(deep=True) if found else None

    async def update_localized_medications(
        self,
        prescription_id: str,
        medications: list[MedicationItem],
    ) -> PrescriptionRecord:
        async with self._lock:
            current = self._prescriptions.get(prescription_id)
            if current is None:
                raise PrescriptionNotFoundError(
                    f'Prescription "{prescription_id}" not found.'
                )
            updated = current.model_copy(
                deep=True,
                update={"medications": [m.model_copy(deep=True) for m in medications]},
            )
            self._prescriptions[prescription_id] = updated

            verified = self._verified_records.get(prescription_id)
            if verified is not None:
                self._verified_records[prescription_id] = verified.model_copy(
                    deep=True,
                    update={
                        "medications": [m.model_copy(deep=True) for m in medications],
                        "prescriptionSnapshot": updated.model_copy(deep=True),
                    },
                )
            return updated.model_copy(deep=True)

    async def ping(self) -> bool:
        return True


class SupabasePrescriptionRepository:
    """Supabase PostgREST + Storage repository backed by async HTTPX."""

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        if not settings.supabase_enabled:
            raise RepositoryError("Supabase URL and API key must be configured.")
        self._settings = settings
        self._client = client
        self._upload_cache: dict[str, UploadRecord] = {}

    def _headers(self, *, prefer: str | None = None) -> dict[str, str]:
        headers = {
            "apikey": self._settings.supabase_api_key,
            "Authorization": f"Bearer {self._settings.supabase_api_key}",
            "Content-Type": "application/json",
        }
        if prefer:
            headers["Prefer"] = prefer
        return headers

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: object | None = None,
        params: dict[str, str] | None = None,
        prefer: str | None = None,
        content: bytes | None = None,
        content_type: str | None = None,
    ) -> httpx.Response:
        url = f"{self._settings.supabase_url}{path}"
        headers = self._headers(prefer=prefer)
        if content_type:
            headers["Content-Type"] = content_type

        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=self._settings.ai_timeout_seconds)
        try:
            response = await client.request(
                method,
                url,
                headers=headers,
                json=json_body,
                params=params,
                content=content,
            )
        except httpx.HTTPError as exc:
            logger.error("Supabase HTTP transport failure", extra={"error": str(exc), "path": path})
            raise RepositoryError(f"Failed to communicate with Supabase: {exc}") from exc
        finally:
            if owns_client:
                await client.aclose()

        if response.status_code >= 400:
            logger.error(
                "Supabase returned error status",
                extra={"status_code": response.status_code, "path": path},
            )
            raise RepositoryError(
                f"Supabase error ({response.status_code}) on {path}: {response.text[:300]}"
            )
        return response

    async def save_upload(self, upload: UploadRecord) -> UploadRecord:
        image_url = upload.imageUrl
        if upload.fileBytes is not None:
            object_path = f"{upload.id}/{Path(upload.fileName).name}"
            await self._request(
                "POST",
                f"/storage/v1/object/{self._settings.supabase_storage_bucket}/{object_path}",
                content=upload.fileBytes,
                content_type=upload.contentType or "application/octet-stream",
                prefer="return=representation",
            )
            image_url = (
                f"{self._settings.supabase_url}/storage/v1/object/public/"
                f"{self._settings.supabase_storage_bucket}/{object_path}"
            )

        stored = UploadRecord(
            id=upload.id,
            fileName=upload.fileName,
            imageUrl=image_url,
            preferredLanguage=upload.preferredLanguage,
            patientName=upload.patientName,
            sampleKey=upload.sampleKey,
            contentType=upload.contentType,
            uploadedAt=upload.uploadedAt,
            fileBytes=upload.fileBytes,
        )
        self._upload_cache[upload.id] = stored

        initial_record = PrescriptionRecord(
            id=upload.id,
            patientId=f"pat-{upload.id}",
            patientName=(upload.patientName or "Uploaded Patient Record").strip(),
            patientAge=0,
            preferredLanguage=upload.preferredLanguage,
            prescriptionDate=datetime.now(timezone.utc).date().isoformat(),
            uploadedAt=upload.uploadedAt,
            imageUrl=image_url,
            imageLabel=upload.fileName,
            verified=False,
            status="pending_verification",
            medications=[],
            isDemo=bool(upload.sampleKey),
        )
        await self._request(
            "POST",
            f"/rest/v1/{self._settings.supabase_prescriptions_table}",
            json_body={
                "id": initial_record.id,
                "verified": False,
                "status": "pending_verification",
                "payload": initial_record.model_dump(mode="json"),
            },
            prefer="resolution=merge-duplicates",
        )
        return stored

    async def get_upload(self, prescription_id: str) -> UploadRecord | None:
        return self._upload_cache.get(prescription_id)

    async def save_original_extraction(
        self, extraction: OriginalExtractionRecord
    ) -> PrescriptionRecord:
        existing = await self.get_original_extraction(extraction.prescriptionId)
        if existing is None:
            await self._request(
                "POST",
                f"/rest/v1/{self._settings.supabase_extractions_table}",
                json_body={
                    "prescription_id": extraction.prescriptionId,
                    "extracted_at": extraction.extractedAt,
                    "provider": extraction.provider,
                    "raw_payload": extraction.rawPayload,
                    "normalized_payload": extraction.normalizedPrescription.model_dump(mode="json"),
                },
                prefer="resolution=merge-duplicates",
            )

        normalized = extraction.normalizedPrescription.model_copy(
            deep=True,
            update={
                "verified": False,
                "status": "pending_verification",
                "verifiedBy": None,
                "verifiedAt": None,
                "reviewerNotes": None,
            },
        )
        await self._request(
            "POST",
            f"/rest/v1/{self._settings.supabase_prescriptions_table}",
            json_body={
                "id": normalized.id,
                "verified": False,
                "status": "pending_verification",
                "payload": normalized.model_dump(mode="json"),
            },
            prefer="resolution=merge-duplicates",
        )
        return normalized

    async def get_original_extraction(
        self, prescription_id: str
    ) -> OriginalExtractionRecord | None:
        resp = await self._request(
            "GET",
            f"/rest/v1/{self._settings.supabase_extractions_table}",
            params={"prescription_id": f"eq.{prescription_id}", "select": "*"},
        )
        rows = resp.json()
        if not rows:
            return None
        row = rows[0]
        return OriginalExtractionRecord(
            prescriptionId=row["prescription_id"],
            extractedAt=row["extracted_at"],
            provider=row["provider"],
            rawPayload=row.get("raw_payload") or {},
            normalizedPrescription=PrescriptionRecord.model_validate(row["normalized_payload"]),
        )

    async def get_prescription(self, prescription_id: str) -> PrescriptionRecord | None:
        resp = await self._request(
            "GET",
            f"/rest/v1/{self._settings.supabase_prescriptions_table}",
            params={"id": f"eq.{prescription_id}", "select": "payload"},
        )
        rows = resp.json()
        if not rows:
            return None
        return PrescriptionRecord.model_validate(rows[0]["payload"])

    async def save_verification(
        self, verified_record: VerifiedPrescriptionRecord
    ) -> PrescriptionRecord:
        current = await self.get_prescription(verified_record.prescriptionId)
        if current is None:
            raise PrescriptionNotFoundError(
                f'Prescription "{verified_record.prescriptionId}" not found.'
            )
        extraction = await self.get_original_extraction(verified_record.prescriptionId)
        if extraction is None:
            raise InvalidPrescriptionStateError(
                "Prescription must be extracted before clinician verification."
            )

        await self._request(
            "POST",
            f"/rest/v1/{self._settings.supabase_verifications_table}",
            json_body={
                "prescription_id": verified_record.prescriptionId,
                "verified_at": verified_record.verifiedAt,
                "verified_by": verified_record.verifiedBy,
                "reviewer_notes": verified_record.reviewerNotes,
                "confirmed": True,
                "medications": [m.model_dump(mode="json") for m in verified_record.medications],
                "prescription_snapshot": verified_record.prescriptionSnapshot.model_dump(
                    mode="json"
                ),
            },
            prefer="resolution=merge-duplicates",
        )
        await self._request(
            "PATCH",
            f"/rest/v1/{self._settings.supabase_prescriptions_table}",
            params={"id": f"eq.{verified_record.prescriptionId}"},
            json_body={
                "verified": True,
                "status": "verified",
                "payload": verified_record.prescriptionSnapshot.model_dump(mode="json"),
            },
        )
        return verified_record.prescriptionSnapshot

    async def get_verified_data(
        self, prescription_id: str
    ) -> VerifiedPrescriptionRecord | None:
        resp = await self._request(
            "GET",
            f"/rest/v1/{self._settings.supabase_verifications_table}",
            params={"prescription_id": f"eq.{prescription_id}", "select": "*"},
        )
        rows = resp.json()
        if not rows:
            return None
        row = rows[0]
        return VerifiedPrescriptionRecord(
            prescriptionId=row["prescription_id"],
            verifiedAt=row["verified_at"],
            verifiedBy=row["verified_by"],
            reviewerNotes=row.get("reviewer_notes", ""),
            confirmed=True,
            medications=[MedicationItem.model_validate(m) for m in row["medications"]],
            prescriptionSnapshot=PrescriptionRecord.model_validate(row["prescription_snapshot"]),
        )

    async def update_localized_medications(
        self,
        prescription_id: str,
        medications: list[MedicationItem],
    ) -> PrescriptionRecord:
        current = await self.get_prescription(prescription_id)
        if current is None:
            raise PrescriptionNotFoundError(
                f'Prescription "{prescription_id}" not found.'
            )
        updated = current.model_copy(
            deep=True,
            update={"medications": [m.model_copy(deep=True) for m in medications]},
        )
        await self._request(
            "PATCH",
            f"/rest/v1/{self._settings.supabase_prescriptions_table}",
            params={"id": f"eq.{prescription_id}"},
            json_body={"payload": updated.model_dump(mode="json")},
        )
        return updated

    async def ping(self) -> bool:
        try:
            await self._request(
                "GET",
                f"/rest/v1/{self._settings.supabase_prescriptions_table}",
                params={"select": "id", "limit": "1"},
            )
            return True
        except RepositoryError:
            return False


def create_repository(settings: Settings) -> PrescriptionRepository:
    """Create configured repository instance (Supabase when configured, else in-memory)."""
    if settings.supabase_enabled:
        logger.info("Initializing Supabase prescription repository")
        return SupabasePrescriptionRepository(settings)
    logger.info(
        "Initializing in-memory prescription repository",
        extra={"synthetic_demo_seeded": settings.enable_synthetic_demo_data},
    )
    return InMemoryPrescriptionRepository(settings)
