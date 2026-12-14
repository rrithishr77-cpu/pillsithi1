"""Normalization and verification snapshot builders for prescription records."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.schemas.prescription import (
    FieldUncertaintyInfo,
    FieldUncertaintyMap,
    FoodInstruction,
    LanguageCode,
    MedicationItem,
    MedicationSchedule,
    PillShape,
    PrescriptionRecord,
    SlotDosage,
    VerificationConfirmRequest,
    VerifiedPrescriptionRecord,
)

_FOOD_ALIASES: dict[str, FoodInstruction] = {
    "before_food": "before_food",
    "before food": "before_food",
    "before meal": "before_food",
    "before breakfast": "before_food",
    "ac": "before_food",
    "after_food": "after_food",
    "after food": "after_food",
    "after meal": "after_food",
    "pc": "after_food",
    "with_food": "with_food",
    "with food": "with_food",
    "with meal": "with_food",
    "with meals": "with_food",
    "empty_stomach": "empty_stomach",
    "empty stomach": "empty_stomach",
    "any_time": "any_time",
    "any time": "any_time",
    "unspecified": "unspecified",
}

_PILL_SHAPES: set[str] = {"round", "oval", "capsule"}


class PrescriptionNormalizer:
    """Normalizes raw extraction payloads into validated pending-verification records."""

    @staticmethod
    def _normalize_food_instruction(raw_value: Any) -> FoodInstruction:
        if not isinstance(raw_value, str):
            return "unspecified"
        return _FOOD_ALIASES.get(raw_value.strip().lower(), "unspecified")

    @staticmethod
    def _normalize_pill_shape(raw_value: Any, dosage: str) -> PillShape:
        if isinstance(raw_value, str) and raw_value.strip().lower() in _PILL_SHAPES:
            return raw_value.strip().lower()  # type: ignore[return-value]
        if "capsule" in dosage.lower():
            return "capsule"
        return "round"

    @staticmethod
    def _normalize_slot(raw_slot: Any, default_label: str) -> SlotDosage:
        if not isinstance(raw_slot, dict):
            return SlotDosage(enabled=False, pillCount=0, label="")
        enabled = bool(raw_slot.get("enabled", False))
        pill_count_raw = raw_slot.get("pillCount", 1 if enabled else 0)
        try:
            pill_count = max(0, min(20, int(pill_count_raw)))
        except (TypeError, ValueError):
            pill_count = 1 if enabled else 0
        if not enabled:
            return SlotDosage(enabled=False, pillCount=0, label="")
        label = str(raw_slot.get("label") or default_label).strip()
        return SlotDosage(enabled=True, pillCount=max(1, pill_count), label=label)

    @classmethod
    def _normalize_uncertainty(
        cls,
        raw_uncertainty: Any,
        *,
        food_instruction: FoodInstruction,
        duration_days: int | None,
        schedule: MedicationSchedule,
    ) -> FieldUncertaintyMap:
        data: dict[str, FieldUncertaintyInfo] = {}
        if isinstance(raw_uncertainty, dict):
            for key, info in raw_uncertainty.items():
                if isinstance(info, dict) and info.get("level") in {"high", "uncertain", "missing"}:
                    data[key] = FieldUncertaintyInfo(
                        level=info["level"],
                        note=info.get("note"),
                    )

        if food_instruction == "unspecified" and "foodInstruction" not in data:
            data["foodInstruction"] = FieldUncertaintyInfo(
                level="uncertain",
                note="Food timing not specified on prescription. Pharmacist review required.",
            )
        if duration_days is None and "durationDays" not in data:
            data["durationDays"] = FieldUncertaintyInfo(
                level="missing",
                note="Duration omitted on original prescription. Do not guess; verify with clinician.",
            )
        if (
            not schedule.morning.enabled
            and not schedule.afternoon.enabled
            and not schedule.night.enabled
            and "timing" not in data
        ):
            data["timing"] = FieldUncertaintyInfo(
                level="missing",
                note="No fixed morning/afternoon/night schedule detected. Confirm with clinician.",
            )

        return FieldUncertaintyMap(**data)

    @classmethod
    def normalize_extraction(
        cls,
        *,
        prescription_id: str,
        raw_payload: dict[str, Any],
        patient_name: str | None,
        preferred_language: LanguageCode,
        image_url: str,
        image_label: str,
        uploaded_at: str,
        is_demo: bool = False,
    ) -> PrescriptionRecord:
        """Convert raw vision output into an unverified PrescriptionRecord."""
        raw_meds = raw_payload.get("medications")
        if not isinstance(raw_meds, list):
            raw_meds = []

        normalized_meds: list[MedicationItem] = []
        for idx, item in enumerate(raw_meds, start=1):
            if not isinstance(item, dict):
                continue
            med_name = str(item.get("medicineName") or item.get("name") or "").strip()
            dosage = str(item.get("dosage") or item.get("sig") or "1 tablet").strip()
            if not med_name:
                continue

            raw_schedule = item.get("schedule") if isinstance(item.get("schedule"), dict) else {}
            schedule = MedicationSchedule(
                morning=cls._normalize_slot(raw_schedule.get("morning"), dosage),
                afternoon=cls._normalize_slot(raw_schedule.get("afternoon"), dosage),
                night=cls._normalize_slot(raw_schedule.get("night"), dosage),
            )
            food_instruction = cls._normalize_food_instruction(item.get("foodInstruction"))

            raw_duration = item.get("durationDays")
            duration_days: int | None = None
            if raw_duration is not None and str(raw_duration).strip() != "":
                try:
                    parsed_duration = int(raw_duration)
                    if 1 <= parsed_duration <= 365:
                        duration_days = parsed_duration
                except (TypeError, ValueError):
                    duration_days = None

            uncertainty = cls._normalize_uncertainty(
                item.get("uncertainty"),
                food_instruction=food_instruction,
                duration_days=duration_days,
                schedule=schedule,
            )

            normalized_meds.append(
                MedicationItem(
                    id=str(item.get("id") or f"{prescription_id}-med-{idx}"),
                    medicineName=med_name,
                    strength=str(item.get("strength") or "").strip(),
                    dosage=dosage,
                    frequency=str(item.get("frequency") or "").strip(),
                    timing=str(item.get("timing") or "").strip(),
                    schedule=schedule,
                    foodInstruction=food_instruction,
                    durationDays=duration_days,
                    specialInstructions=str(item.get("specialInstructions") or "").strip(),
                    pillShape=cls._normalize_pill_shape(item.get("pillShape"), dosage),
                    pillColor=str(item.get("pillColor") or "#FFFFFF").strip() or "#FFFFFF",
                    uncertainty=uncertainty,
                    localized={},
                )
            )

        raw_age = raw_payload.get("patientAge", 0)
        try:
            patient_age = max(0, min(130, int(raw_age)))
        except (TypeError, ValueError):
            patient_age = 0

        resolved_patient_name = (
            (patient_name or "").strip()
            or str(raw_payload.get("patientName") or "").strip()
            or "Uploaded Patient Record"
        )

        # Clinical safety invariant: newly extracted records are NEVER automatically verified.
        return PrescriptionRecord(
            id=prescription_id,
            patientId=str(raw_payload.get("patientId") or f"pat-{prescription_id}"),
            patientName=resolved_patient_name,
            patientAge=patient_age,
            preferredLanguage=preferred_language,
            prescribedBy=str(raw_payload.get("prescribedBy") or "").strip(),
            clinicName=str(raw_payload.get("clinicName") or "").strip(),
            prescriptionDate=str(
                raw_payload.get("prescriptionDate")
                or datetime.now(timezone.utc).date().isoformat()
            ),
            uploadedAt=uploaded_at,
            imageUrl=image_url,
            imageLabel=image_label,
            verified=False,
            status="pending_verification",
            verifiedBy=None,
            verifiedAt=None,
            reviewerNotes=None,
            medications=normalized_meds,
            isDemo=is_demo,
        )

    @staticmethod
    def build_verified_record(
        *,
        existing: PrescriptionRecord,
        request: VerificationConfirmRequest,
    ) -> VerifiedPrescriptionRecord:
        """Build separated verified snapshot after explicit human confirmation."""
        verified_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")

        resolved_meds: list[MedicationItem] = []
        for med in request.medications:
            duration_uncertainty = (
                FieldUncertaintyInfo(level="high")
                if med.durationDays is not None
                else FieldUncertaintyInfo(
                    level="missing",
                    note="As needed / clinician confirmed open duration",
                )
            )
            resolved_meds.append(
                med.model_copy(
                    deep=True,
                    update={
                        "uncertainty": FieldUncertaintyMap(
                            medicineName=FieldUncertaintyInfo(level="high"),
                            strength=FieldUncertaintyInfo(level="high"),
                            dosage=FieldUncertaintyInfo(level="high"),
                            frequency=FieldUncertaintyInfo(level="high"),
                            timing=FieldUncertaintyInfo(level="high"),
                            foodInstruction=FieldUncertaintyInfo(level="high"),
                            durationDays=duration_uncertainty,
                        ),
                        # Reset cached localization when clinician edits dosage/schedule
                        # so stale instructions are never served to the patient.
                        "localized": {},
                    },
                )
            )

        updated_prescription = existing.model_copy(
            deep=True,
            update={
                "verified": True,
                "status": "verified",
                "verifiedBy": request.verifiedBy.strip(),
                "verifiedAt": verified_at,
                "reviewerNotes": request.reviewerNotes.strip(),
                "medications": resolved_meds,
            },
        )

        return VerifiedPrescriptionRecord(
            prescriptionId=existing.id,
            verifiedAt=verified_at,
            verifiedBy=request.verifiedBy.strip(),
            reviewerNotes=request.reviewerNotes.strip(),
            confirmed=True,
            medications=resolved_meds,
            prescriptionSnapshot=updated_prescription,
        )
