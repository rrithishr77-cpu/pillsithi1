"""Prescription repository with Supabase REST/Storage integration and local fallback."""

from __future__ import annotations

import asyncio
import base64
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

import httpx

from backend.config import Settings, classify_supabase_key, is_privileged_supabase_key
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
    StorageAuthorizationError,
    StorageBucketNotFoundError,
)
from backend.schemas.prescription import (
    CaregiverPatientRecord,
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

    async def list_prescriptions(self) -> list[PrescriptionRecord]: ...

    async def list_patients(
        self, prescriptions: list[PrescriptionRecord] | None = None
    ) -> list[CaregiverPatientRecord]: ...

    async def update_preferred_language(
        self, prescription_id: str, language: LanguageCode
    ) -> PrescriptionRecord: ...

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
            resolved_image_url = upload.imageUrl or default_image
            if upload.fileBytes is not None and upload.sampleKey is None:
                mime = upload.contentType or "image/jpeg"
                encoded = base64.b64encode(upload.fileBytes).decode("ascii")
                resolved_image_url = f"data:{mime};base64,{encoded}"
                stored = UploadRecord(
                    id=stored.id,
                    fileName=stored.fileName,
                    imageUrl=resolved_image_url,
                    preferredLanguage=stored.preferredLanguage,
                    patientName=stored.patientName,
                    sampleKey=stored.sampleKey,
                    contentType=stored.contentType,
                    uploadedAt=stored.uploadedAt,
                    localFilePath=stored.localFilePath,
                    fileBytes=stored.fileBytes,
                )
                self._uploads[upload.id] = stored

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
                imageUrl=resolved_image_url,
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
            existing_rx = self._prescriptions.get(extraction.prescriptionId)
            if existing_rx is not None and existing_rx.verified:
                raise InvalidPrescriptionStateError(
                    "Cannot re-extract an already verified prescription."
                )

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

    async def list_prescriptions(self) -> list[PrescriptionRecord]:
        async with self._lock:
            records = [rx.model_copy(deep=True) for rx in self._prescriptions.values()]
            records.sort(key=lambda r: r.uploadedAt or r.prescriptionDate or "", reverse=True)
            return records

    async def list_patients(
        self, prescriptions: list[PrescriptionRecord] | None = None
    ) -> list[CaregiverPatientRecord]:
        rx_list = prescriptions if prescriptions is not None else await self.list_prescriptions()
        by_patient: dict[str, CaregiverPatientRecord] = {}
        for rx in rx_list:
            existing = by_patient.get(rx.patientId)
            if existing is None:
                by_patient[rx.patientId] = CaregiverPatientRecord(
                    id=rx.patientId,
                    name=rx.patientName,
                    age=rx.patientAge,
                    relationLabel="Synthetic Demo Patient" if rx.isDemo else "Uploaded Patient",
                    preferredLanguage=rx.preferredLanguage,
                    caregiverName="Assigned Caregiver",
                    prescriptionIds=[rx.id],
                    lastVisitDate=rx.prescriptionDate,
                )
            else:
                if rx.id not in existing.prescriptionIds:
                    existing.prescriptionIds.append(rx.id)
        return list(by_patient.values())

    async def update_preferred_language(
        self, prescription_id: str, language: LanguageCode
    ) -> PrescriptionRecord:
        async with self._lock:
            current = self._prescriptions.get(prescription_id)
            if current is None:
                raise PrescriptionNotFoundError(
                    f'Prescription "{prescription_id}" not found.'
                )
            updated = current.model_copy(
                deep=True,
                update={"preferredLanguage": language},
            )
            self._prescriptions[prescription_id] = updated

            verified = self._verified_records.get(prescription_id)
            if verified is not None:
                self._verified_records[prescription_id] = verified.model_copy(
                    deep=True,
                    update={"prescriptionSnapshot": updated.model_copy(deep=True)},
                )
            return updated.model_copy(deep=True)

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
            raise RepositoryError(
                "Supabase URL and SUPABASE_SERVICE_ROLE_KEY must be configured."
            )
        self._settings = settings
        self._client = client
        self._upload_cache: dict[str, UploadRecord] = {}

    def _headers(
        self,
        *,
        prefer: str | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> dict[str, str]:
        api_key = self._settings.supabase_api_key
        headers: dict[str, str] = {
            "apikey": api_key,
            "Content-Type": "application/json",
        }
        # Only legacy JWT keys (3 dot-separated segments) are valid Bearer JWTs.
        # Modern sb_secret_* keys are authenticated via the apikey header alone.
        if api_key.count(".") == 2:
            headers["Authorization"] = f"Bearer {api_key}"
        if prefer:
            headers["Prefer"] = prefer
        if extra_headers:
            headers.update(extra_headers)
        return headers

    def _raise_mapped_error(self, response: httpx.Response, path: str) -> None:
        body_text = response.text[:400]
        lowered = body_text.lower()
        key_kind = classify_supabase_key(self._settings.supabase_api_key)

        if (
            "row-level security" in lowered
            or "accessdenied" in lowered
            or "unauthorized" in lowered
            or response.status_code in {401, 403}
        ):
            hint = (
                f"Configured SUPABASE_SERVICE_ROLE_KEY has key kind '{key_kind}' rather than "
                "a privileged 'secret' (sb_secret_...) or 'service_role_jwt' key."
                if not is_privileged_supabase_key(self._settings.supabase_api_key)
                else "Verify the server secret key and storage bucket policies."
            )
            raise StorageAuthorizationError(
                f"Supabase authorization denied ({response.status_code}) on {path}: {body_text}. {hint}"
            )

        if "nosuchbucket" in lowered or "bucket not found" in lowered:
            hint = (
                f" Note: SUPABASE_SERVICE_ROLE_KEY is classified as '{key_kind}', which cannot "
                "view private buckets."
                if not is_privileged_supabase_key(self._settings.supabase_api_key)
                else ""
            )
            raise StorageBucketNotFoundError(
                f"Supabase Storage bucket '{self._settings.supabase_storage_bucket}' was not found "
                f"or is inaccessible ({response.status_code}).{hint}"
            )

        if (
            response.status_code == 409
            or "duplicate" in lowered
            or "already exists" in lowered
        ):
            raise InvalidPrescriptionStateError(
                f"Supabase storage/database conflict on {path}: {body_text}"
            )

        raise RepositoryError(
            f"Supabase error ({response.status_code}) on {path}: {body_text}"
        )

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
        extra_headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        url = f"{self._settings.supabase_url}{path}"
        headers = self._headers(prefer=prefer, extra_headers=extra_headers)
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
            self._raise_mapped_error(response, path)
        return response

    async def verify_storage_bucket(self) -> dict[str, object]:
        """Verify that the configured private storage bucket exists."""
        bucket_name = self._settings.supabase_storage_bucket
        resp = await self._request("GET", f"/storage/v1/bucket/{bucket_name}")
        data = resp.json()
        if isinstance(data, dict) and data.get("public") is True:
            logger.warning(
                "Configured Supabase bucket is marked public; private access is recommended",
                extra={"bucket": bucket_name},
            )
        return data if isinstance(data, dict) else {"name": bucket_name}

    async def _create_signed_url(self, object_path: str, *, expires_in: int = 3600) -> str:
        """Create a short-lived signed URL for a private storage object."""
        bucket_name = self._settings.supabase_storage_bucket
        resp = await self._request(
            "POST",
            f"/storage/v1/object/sign/{bucket_name}/{object_path}",
            json_body={"expiresIn": expires_in},
        )
        payload = resp.json()
        signed_path = payload.get("signedURL") or payload.get("signedUrl") or ""
        if not signed_path:
            return (
                f"{self._settings.supabase_url}/storage/v1/object/authenticated/"
                f"{bucket_name}/{object_path}"
            )
        if signed_path.startswith("http"):
            return signed_path
        if signed_path.startswith("/storage/v1"):
            return f"{self._settings.supabase_url}{signed_path}"
        return f"{self._settings.supabase_url}/storage/v1{signed_path}"

    @staticmethod
    def _is_valid_uuid(value: str) -> bool:
        try:
            UUID(value)
            return True
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _medicine_uuid(prescription_id: str, med_id: str) -> str:
        try:
            return str(UUID(med_id))
        except (TypeError, ValueError):
            return str(uuid5(NAMESPACE_URL, f"pillsathi:med:{prescription_id}:{med_id}"))

    @staticmethod
    def _confidence_score(med: MedicationItem) -> float:
        levels = []
        for field in (
            med.uncertainty.medicineName,
            med.uncertainty.strength,
            med.uncertainty.dosage,
            med.uncertainty.frequency,
            med.uncertainty.timing,
            med.uncertainty.foodInstruction,
            med.uncertainty.durationDays,
        ):
            if field is None:
                continue
            levels.append(1.0 if field.level == "high" else (0.5 if field.level == "uncertain" else 0.0))
        return round(sum(levels) / len(levels), 2) if levels else 0.85

    @staticmethod
    def _guess_content_type(file_name: str) -> str:
        lower = file_name.lower()
        if lower.endswith(".png"):
            return "image/png"
        if lower.endswith(".webp"):
            return "image/webp"
        return "image/jpeg"

    async def _fetch_prescription_row(self, prescription_id: str) -> dict[str, object] | None:
        if not self._is_valid_uuid(prescription_id):
            return None
        resp = await self._request(
            "GET",
            f"/rest/v1/{self._settings.supabase_prescriptions_table}",
            params={"id": f"eq.{prescription_id}", "select": "*"},
        )
        rows = resp.json()
        return rows[0] if rows else None

    async def _fetch_patient_row(self, patient_id: str | None) -> dict[str, object] | None:
        if not patient_id or not self._is_valid_uuid(patient_id):
            return None
        resp = await self._request(
            "GET",
            f"/rest/v1/{self._settings.supabase_patients_table}",
            params={"id": f"eq.{patient_id}", "select": "*"},
        )
        rows = resp.json()
        return rows[0] if rows else None

    async def _resolve_image_url(self, original_file_path: str, fallback: str = "") -> str:
        if not original_file_path:
            return fallback
        if original_file_path.startswith("sample://"):
            if "rx_discharge" in original_file_path:
                return SAMPLE_RX_IMAGE_DISCHARGE
            return SAMPLE_RX_IMAGE_HANDWRITTEN
        if original_file_path.startswith(("/", "http://", "https://")):
            return original_file_path
        return await self._create_signed_url(original_file_path)

    async def _sync_medicines(
        self,
        prescription_id: str,
        medications: list[MedicationItem],
        *,
        needs_verification: bool,
    ) -> None:
        # Replace structured medicine rows for this prescription idempotently.
        await self._request(
            "DELETE",
            f"/rest/v1/{self._settings.supabase_medicines_table}",
            params={"prescription_id": f"eq.{prescription_id}"},
        )
        if not medications:
            return
        rows = [
            {
                "id": self._medicine_uuid(prescription_id, med.id),
                "prescription_id": prescription_id,
                "name": med.medicineName,
                "strength": med.strength or None,
                "dosage_form": med.pillShape,
                "prescribed_dose": med.dosage,
                "frequency": med.frequency or None,
                "timing": med.schedule.model_dump(mode="json"),
                "food_relation": med.foodInstruction,
                "duration": f"{med.durationDays} days" if med.durationDays else None,
                "special_instructions": med.specialInstructions or None,
                "extraction_confidence": self._confidence_score(med),
                "needs_verification": needs_verification,
            }
            for med in medications
        ]
        await self._request(
            "POST",
            f"/rest/v1/{self._settings.supabase_medicines_table}",
            json_body=rows,
            prefer="resolution=merge-duplicates",
        )

    async def save_upload(self, upload: UploadRecord, *, upsert: bool = False) -> UploadRecord:
        safe_name = Path(upload.fileName).name or f"{upload.id}.bin"
        image_url = upload.imageUrl

        if upload.fileBytes is not None:
            object_path = f"{upload.id}/{safe_name}"
            await self._request(
                "POST",
                f"/storage/v1/object/{self._settings.supabase_storage_bucket}/{object_path}",
                content=upload.fileBytes,
                content_type=upload.contentType or "application/octet-stream",
                extra_headers={"x-upsert": "true" if upsert else "false"},
            )
            image_url = await self._create_signed_url(object_path)
            original_file_path = object_path
        else:
            original_file_path = f"sample://{upload.sampleKey or 'rx_handwritten'}/{safe_name}"

        patient_id = str(uuid4())
        await self._request(
            "POST",
            f"/rest/v1/{self._settings.supabase_patients_table}",
            json_body={
                "id": patient_id,
                "display_name": (upload.patientName or "Uploaded Patient Record").strip(),
                "preferred_language": upload.preferredLanguage,
                "accessibility_mode": "both",
            },
            prefer="resolution=merge-duplicates",
        )

        await self._request(
            "POST",
            f"/rest/v1/{self._settings.supabase_prescriptions_table}",
            json_body={
                "id": upload.id,
                "patient_id": patient_id,
                "original_file_path": original_file_path,
                "extraction_status": "pending",
                "verification_status": "pending_verification",
            },
            prefer="resolution=merge-duplicates",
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
        return stored

    async def get_upload(self, prescription_id: str) -> UploadRecord | None:
        cached = self._upload_cache.get(prescription_id)
        if cached is not None:
            return cached

        row = await self._fetch_prescription_row(prescription_id)
        if row is None:
            return None

        original_file_path = str(row.get("original_file_path") or "")
        patient = await self._fetch_patient_row(
            str(row["patient_id"]) if row.get("patient_id") else None
        )
        preferred_lang = str((patient or {}).get("preferred_language") or "ta")
        if preferred_lang not in {"en", "ta", "hi", "bn", "te"}:
            preferred_lang = "ta"
        patient_name = (patient or {}).get("display_name")

        sample_key: SampleKey | None = None
        file_bytes: bytes | None = None
        file_name = Path(original_file_path).name or "prescription.jpg"
        content_type = self._guess_content_type(file_name)

        if original_file_path.startswith("sample://"):
            sample_key = "rx_discharge" if "rx_discharge" in original_file_path else "rx_handwritten"
            image_url = (
                SAMPLE_RX_IMAGE_DISCHARGE
                if sample_key == "rx_discharge"
                else SAMPLE_RX_IMAGE_HANDWRITTEN
            )
        else:
            resp = await self._request(
                "GET",
                f"/storage/v1/object/{self._settings.supabase_storage_bucket}/{original_file_path}",
            )
            file_bytes = resp.content
            content_type = resp.headers.get("content-type", content_type).split(";")[0].strip()
            image_url = await self._create_signed_url(original_file_path)

        reconstructed = UploadRecord(
            id=prescription_id,
            fileName=file_name,
            imageUrl=image_url,
            preferredLanguage=preferred_lang,  # type: ignore[arg-type]
            patientName=str(patient_name) if patient_name else None,
            sampleKey=sample_key,
            contentType=content_type,
            uploadedAt=str(row.get("created_at") or "")[:16].replace("T", " "),
            fileBytes=file_bytes,
        )
        self._upload_cache[prescription_id] = reconstructed
        return reconstructed

    async def save_original_extraction(
        self, extraction: OriginalExtractionRecord
    ) -> PrescriptionRecord:
        current_row = await self._fetch_prescription_row(extraction.prescriptionId)
        if current_row is None:
            raise PrescriptionNotFoundError(
                f'Prescription "{extraction.prescriptionId}" not found.'
            )
        if current_row.get("verified_json"):
            raise InvalidPrescriptionStateError(
                "Cannot re-extract an already verified prescription."
            )

        normalized = extraction.normalizedPrescription.model_copy(
            deep=True,
            update={
                "patientId": str(current_row.get("patient_id") or extraction.normalizedPrescription.patientId),
                "verified": False,
                "status": "pending_verification",
                "verifiedBy": None,
                "verifiedAt": None,
                "reviewerNotes": None,
            },
        )

        # Preserve immutable extracted_json if already recorded; otherwise persist it.
        if not current_row.get("extracted_json"):
            extraction_to_store = extraction.model_copy(
                deep=True,
                update={"normalizedPrescription": normalized},
            )
            await self._request(
                "PATCH",
                f"/rest/v1/{self._settings.supabase_prescriptions_table}",
                params={"id": f"eq.{extraction.prescriptionId}"},
                json_body={
                    "extraction_status": "extracted",
                    "verification_status": "pending_verification",
                    "extracted_json": extraction_to_store.model_dump(mode="json"),
                },
            )
            await self._sync_medicines(
                extraction.prescriptionId,
                normalized.medications,
                needs_verification=True,
            )
            return normalized

        existing_extracted = OriginalExtractionRecord.model_validate(current_row["extracted_json"])
        original_file_path = str(current_row.get("original_file_path") or "")
        image_url = await self._resolve_image_url(
            original_file_path, existing_extracted.normalizedPrescription.imageUrl
        )
        return existing_extracted.normalizedPrescription.model_copy(
            deep=True,
            update={"imageUrl": image_url},
        )

    async def get_original_extraction(
        self, prescription_id: str
    ) -> OriginalExtractionRecord | None:
        row = await self._fetch_prescription_row(prescription_id)
        if row is None or not row.get("extracted_json"):
            return None
        return OriginalExtractionRecord.model_validate(row["extracted_json"])

    async def _row_to_prescription(
        self,
        row: dict[str, object],
        patient: dict[str, object] | None = None,
    ) -> PrescriptionRecord:
        original_file_path = str(row.get("original_file_path") or "")
        try:
            image_url = await self._resolve_image_url(original_file_path)
        except RepositoryError:
            image_url = ""

        patient_lang = (patient or {}).get("preferred_language")
        preferred_lang_override: LanguageCode | None = (
            patient_lang if patient_lang in {"en", "ta", "hi", "bn", "te"} else None  # type: ignore[assignment]
        )

        if row.get("verified_json"):
            verified = VerifiedPrescriptionRecord.model_validate(row["verified_json"])
            updates: dict[str, object] = {
                "imageUrl": image_url or verified.prescriptionSnapshot.imageUrl,
            }
            if preferred_lang_override is not None:
                updates["preferredLanguage"] = preferred_lang_override
            return verified.prescriptionSnapshot.model_copy(deep=True, update=updates)

        if row.get("extracted_json"):
            extracted = OriginalExtractionRecord.model_validate(row["extracted_json"])
            updates = {
                "imageUrl": image_url or extracted.normalizedPrescription.imageUrl,
            }
            if preferred_lang_override is not None:
                updates["preferredLanguage"] = preferred_lang_override
            return extracted.normalizedPrescription.model_copy(deep=True, update=updates)

        if patient is None and row.get("patient_id"):
            patient = await self._fetch_patient_row(str(row["patient_id"]))
            patient_lang = (patient or {}).get("preferred_language")
            preferred_lang_override = (
                patient_lang if patient_lang in {"en", "ta", "hi", "bn", "te"} else None  # type: ignore[assignment]
            )

        preferred_lang: LanguageCode = preferred_lang_override or "ta"
        verification_status = str(row.get("verification_status") or "pending_verification")
        if verification_status not in {"pending_verification", "verified", "needs_clarification"}:
            verification_status = "pending_verification"
        created_at = str(row.get("created_at") or datetime.now(timezone.utc).isoformat())

        return PrescriptionRecord(
            id=str(row["id"]),
            patientId=str(row.get("patient_id") or f"pat-{row['id']}"),
            patientName=str((patient or {}).get("display_name") or "Uploaded Patient Record"),
            patientAge=0,
            preferredLanguage=preferred_lang,
            prescriptionDate=created_at[:10],
            uploadedAt=created_at[:16].replace("T", " "),
            imageUrl=image_url,
            imageLabel=Path(original_file_path).name or "prescription.jpg",
            verified=False,
            status=verification_status,  # type: ignore[arg-type]
            medications=[],
            isDemo=original_file_path.startswith("sample://"),
        )

    async def get_prescription(self, prescription_id: str) -> PrescriptionRecord | None:
        row = await self._fetch_prescription_row(prescription_id)
        if row is None:
            return None
        patient = await self._fetch_patient_row(
            str(row["patient_id"]) if row.get("patient_id") else None
        )
        return await self._row_to_prescription(row, patient)

    async def list_prescriptions(self) -> list[PrescriptionRecord]:
        rx_resp = await self._request(
            "GET",
            f"/rest/v1/{self._settings.supabase_prescriptions_table}",
            params={"select": "*", "order": "created_at.desc"},
        )
        pt_resp = await self._request(
            "GET",
            f"/rest/v1/{self._settings.supabase_patients_table}",
            params={"select": "*"},
        )
        rx_rows = rx_resp.json()
        pt_rows = pt_resp.json()
        patients_by_id = {
            str(p["id"]): p for p in pt_rows if isinstance(p, dict) and p.get("id")
        }
        records: list[PrescriptionRecord] = []
        for row in rx_rows:
            if not isinstance(row, dict):
                continue
            pid = str(row.get("patient_id") or "")
            records.append(await self._row_to_prescription(row, patients_by_id.get(pid)))
        return records

    async def list_patients(
        self, prescriptions: list[PrescriptionRecord] | None = None
    ) -> list[CaregiverPatientRecord]:
        rx_list = prescriptions if prescriptions is not None else await self.list_prescriptions()
        pt_resp = await self._request(
            "GET",
            f"/rest/v1/{self._settings.supabase_patients_table}",
            params={"select": "*", "order": "created_at.desc"},
        )
        pt_rows = pt_resp.json()

        rx_by_patient: dict[str, list[PrescriptionRecord]] = {}
        for rx in rx_list:
            rx_by_patient.setdefault(rx.patientId, []).append(rx)

        patients: list[CaregiverPatientRecord] = []
        seen_ids: set[str] = set()
        for row in pt_rows:
            if not isinstance(row, dict) or not row.get("id"):
                continue
            pid = str(row["id"])
            matched_rxs = rx_by_patient.get(pid, [])
            if not matched_rxs:
                # Only surface patients linked to stored prescriptions
                continue
            seen_ids.add(pid)
            raw_lang = str(row.get("preferred_language") or matched_rxs[0].preferredLanguage or "ta")
            lang: LanguageCode = (
                raw_lang if raw_lang in {"en", "ta", "hi", "bn", "te"} else "ta"  # type: ignore[assignment]
            )
            patients.append(
                CaregiverPatientRecord(
                    id=pid,
                    name=str(row.get("display_name") or matched_rxs[0].patientName),
                    age=matched_rxs[0].patientAge,
                    relationLabel="Synthetic Demo Patient" if matched_rxs[0].isDemo else "Stored Patient",
                    preferredLanguage=lang,
                    caregiverName="Assigned Caregiver",
                    prescriptionIds=[rx.id for rx in matched_rxs],
                    lastVisitDate=matched_rxs[0].prescriptionDate,
                )
            )

        for pid, matched_rxs in rx_by_patient.items():
            if pid in seen_ids:
                continue
            first = matched_rxs[0]
            patients.append(
                CaregiverPatientRecord(
                    id=pid,
                    name=first.patientName,
                    age=first.patientAge,
                    relationLabel="Synthetic Demo Patient" if first.isDemo else "Stored Patient",
                    preferredLanguage=first.preferredLanguage,
                    caregiverName="Assigned Caregiver",
                    prescriptionIds=[rx.id for rx in matched_rxs],
                    lastVisitDate=first.prescriptionDate,
                )
            )
        return patients

    async def update_preferred_language(
        self, prescription_id: str, language: LanguageCode
    ) -> PrescriptionRecord:
        row = await self._fetch_prescription_row(prescription_id)
        if row is None:
            raise PrescriptionNotFoundError(
                f'Prescription "{prescription_id}" not found.'
            )

        patient_id = str(row.get("patient_id") or "")
        if patient_id and self._is_valid_uuid(patient_id):
            await self._request(
                "PATCH",
                f"/rest/v1/{self._settings.supabase_patients_table}",
                params={"id": f"eq.{patient_id}"},
                json_body={"preferred_language": language},
            )

        patch_body: dict[str, object] = {}
        if row.get("verified_json"):
            verified = VerifiedPrescriptionRecord.model_validate(row["verified_json"])
            updated_snapshot = verified.prescriptionSnapshot.model_copy(
                deep=True, update={"preferredLanguage": language}
            )
            updated_verified = verified.model_copy(
                deep=True, update={"prescriptionSnapshot": updated_snapshot}
            )
            patch_body["verified_json"] = updated_verified.model_dump(mode="json")

        if row.get("extracted_json"):
            extracted = OriginalExtractionRecord.model_validate(row["extracted_json"])
            updated_norm = extracted.normalizedPrescription.model_copy(
                deep=True, update={"preferredLanguage": language}
            )
            updated_extracted = extracted.model_copy(
                deep=True, update={"normalizedPrescription": updated_norm}
            )
            patch_body["extracted_json"] = updated_extracted.model_dump(mode="json")

        if patch_body:
            await self._request(
                "PATCH",
                f"/rest/v1/{self._settings.supabase_prescriptions_table}",
                params={"id": f"eq.{prescription_id}"},
                json_body=patch_body,
            )

        updated = await self.get_prescription(prescription_id)
        if updated is None:
            raise PrescriptionNotFoundError(f'Prescription "{prescription_id}" not found.')
        return updated

    async def save_verification(
        self, verified_record: VerifiedPrescriptionRecord
    ) -> PrescriptionRecord:
        current_row = await self._fetch_prescription_row(verified_record.prescriptionId)
        if current_row is None:
            raise PrescriptionNotFoundError(
                f'Prescription "{verified_record.prescriptionId}" not found.'
            )
        if not current_row.get("extracted_json"):
            raise InvalidPrescriptionStateError(
                "Prescription must be extracted before clinician verification."
            )

        verified_payload = verified_record.model_dump(mode="json")
        await self._request(
            "POST",
            f"/rest/v1/{self._settings.supabase_verification_logs_table}",
            json_body={
                "id": str(uuid4()),
                "prescription_id": verified_record.prescriptionId,
                "reviewer_id": verified_record.verifiedBy,
                "previous_data": current_row.get("verified_json") or current_row.get("extracted_json"),
                "corrected_data": verified_payload,
                "verification_status": "verified",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )
        await self._request(
            "PATCH",
            f"/rest/v1/{self._settings.supabase_prescriptions_table}",
            params={"id": f"eq.{verified_record.prescriptionId}"},
            json_body={
                "verification_status": "verified",
                "verified_json": verified_payload,
                "verified_by": verified_record.verifiedBy,
                "verified_at": datetime.now(timezone.utc).isoformat(),
            },
        )
        await self._sync_medicines(
            verified_record.prescriptionId,
            verified_record.medications,
            needs_verification=False,
        )
        return verified_record.prescriptionSnapshot

    async def get_verified_data(
        self, prescription_id: str
    ) -> VerifiedPrescriptionRecord | None:
        row = await self._fetch_prescription_row(prescription_id)
        if row is None or not row.get("verified_json"):
            return None
        return VerifiedPrescriptionRecord.model_validate(row["verified_json"])

    async def update_localized_medications(
        self,
        prescription_id: str,
        medications: list[MedicationItem],
    ) -> PrescriptionRecord:
        row = await self._fetch_prescription_row(prescription_id)
        if row is None:
            raise PrescriptionNotFoundError(
                f'Prescription "{prescription_id}" not found.'
            )
        if not row.get("verified_json"):
            raise InvalidPrescriptionStateError(
                "Translations can only be stored for verified prescriptions."
            )

        verified = VerifiedPrescriptionRecord.model_validate(row["verified_json"])
        copied_meds = [m.model_copy(deep=True) for m in medications]
        updated_snapshot = verified.prescriptionSnapshot.model_copy(
            deep=True,
            update={"medications": copied_meds},
        )
        updated_verified = verified.model_copy(
            deep=True,
            update={
                "medications": copied_meds,
                "prescriptionSnapshot": updated_snapshot,
            },
        )
        await self._request(
            "PATCH",
            f"/rest/v1/{self._settings.supabase_prescriptions_table}",
            params={"id": f"eq.{prescription_id}"},
            json_body={"verified_json": updated_verified.model_dump(mode="json")},
        )

        # Persist localized instructions in translations table as well.
        translation_rows = []
        for med in copied_meds:
            med_uuid = self._medicine_uuid(prescription_id, med.id)
            for lang, localized in med.localized.items():
                translation_rows.append(
                    {
                        "id": str(uuid5(NAMESPACE_URL, f"pillsathi:tr:{prescription_id}:{med.id}:{lang}")),
                        "prescription_id": prescription_id,
                        "medicine_id": med_uuid,
                        "target_language": lang,
                        "translated_text": localized.instructionLine,
                        "review_status": "verified",
                    }
                )
        if translation_rows:
            await self._request(
                "POST",
                f"/rest/v1/{self._settings.supabase_translations_table}",
                json_body=translation_rows,
                prefer="resolution=merge-duplicates",
            )

        return updated_snapshot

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
