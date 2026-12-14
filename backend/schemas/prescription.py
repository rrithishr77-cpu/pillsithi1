"""Pydantic v2 request, response, and domain schemas matching the PillSathi frontend."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

LanguageCode = Literal["en", "ta", "hi", "bn", "te"]
VerificationStatus = Literal["pending_verification", "verified", "needs_clarification"]
ConfidenceLevel = Literal["high", "uncertain", "missing"]
FoodInstruction = Literal[
    "before_food",
    "after_food",
    "with_food",
    "empty_stomach",
    "any_time",
    "unspecified",
]
PillShape = Literal["round", "oval", "capsule"]
SampleKey = Literal["rx_handwritten", "rx_discharge"]


class SlotDosage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    pillCount: int = Field(default=0, ge=0, le=20)
    label: str = ""


class MedicationSchedule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    morning: SlotDosage = Field(default_factory=SlotDosage)
    afternoon: SlotDosage = Field(default_factory=SlotDosage)
    night: SlotDosage = Field(default_factory=SlotDosage)


class FieldUncertaintyInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    level: ConfidenceLevel = "uncertain"
    note: Optional[str] = None


class FieldUncertaintyMap(BaseModel):
    model_config = ConfigDict(extra="forbid")

    medicineName: Optional[FieldUncertaintyInfo] = None
    strength: Optional[FieldUncertaintyInfo] = None
    dosage: Optional[FieldUncertaintyInfo] = None
    frequency: Optional[FieldUncertaintyInfo] = None
    timing: Optional[FieldUncertaintyInfo] = None
    foodInstruction: Optional[FieldUncertaintyInfo] = None
    durationDays: Optional[FieldUncertaintyInfo] = None
    specialInstructions: Optional[FieldUncertaintyInfo] = None


class LocalizedMedContent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instructionLine: str = Field(..., min_length=1)
    foodLabel: str = Field(..., min_length=1)
    spokenScript: str = Field(..., min_length=1)


class MedicationItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., min_length=1)
    medicineName: str = Field(..., min_length=1)
    strength: str = ""
    dosage: str = Field(..., min_length=1)
    frequency: str = ""
    timing: str = ""
    schedule: MedicationSchedule
    foodInstruction: FoodInstruction = "unspecified"
    durationDays: Optional[int] = Field(default=None, ge=1, le=365)
    specialInstructions: str = ""
    pillShape: PillShape = "round"
    pillColor: str = "#FFFFFF"
    uncertainty: FieldUncertaintyMap = Field(default_factory=FieldUncertaintyMap)
    localized: dict[LanguageCode, LocalizedMedContent] = Field(default_factory=dict)

    @field_validator("medicineName", "dosage")
    @classmethod
    def _require_non_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be empty or whitespace.")
        return cleaned


class PrescriptionRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., min_length=1)
    patientId: str = Field(..., min_length=1)
    patientName: str = Field(..., min_length=1)
    patientAge: int = Field(default=0, ge=0, le=130)
    preferredLanguage: LanguageCode = "ta"
    prescribedBy: str = ""
    clinicName: str = ""
    prescriptionDate: str = ""
    uploadedAt: str = ""
    imageUrl: str = ""
    imageLabel: str = ""
    verified: bool = False
    status: VerificationStatus = "pending_verification"
    verifiedBy: Optional[str] = None
    verifiedAt: Optional[str] = None
    reviewerNotes: Optional[str] = None
    medications: list[MedicationItem] = Field(default_factory=list)
    isDemo: Optional[bool] = None

    @model_validator(mode="after")
    def _enforce_verification_consistency(self) -> "PrescriptionRecord":
        if self.verified and self.status != "verified":
            raise ValueError("verified=True requires status='verified'.")
        if self.status == "verified" and not self.verified:
            raise ValueError("status='verified' requires verified=True.")
        return self


class OriginalExtractionRecord(BaseModel):
    """Immutable snapshot of raw + normalized AI/synthetic extraction before human edits."""

    model_config = ConfigDict(extra="forbid")

    prescriptionId: str = Field(..., min_length=1)
    extractedAt: str = Field(..., min_length=1)
    provider: str = Field(..., min_length=1)
    rawPayload: dict[str, object] = Field(default_factory=dict)
    normalizedPrescription: PrescriptionRecord


class VerifiedPrescriptionRecord(BaseModel):
    """Separate immutable audit record for clinician-verified medication data."""

    model_config = ConfigDict(extra="forbid")

    prescriptionId: str = Field(..., min_length=1)
    verifiedAt: str = Field(..., min_length=1)
    verifiedBy: str = Field(..., min_length=1)
    reviewerNotes: str = ""
    confirmed: Literal[True] = True
    medications: list[MedicationItem] = Field(..., min_length=1)
    prescriptionSnapshot: PrescriptionRecord


class ProviderDiagnostics(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vision: str
    translation: str
    voice: str


class HealthCheckResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "degraded"] = "ok"
    service: str = "pillsathi-api"
    mode: Literal["api", "demo"] = "api"
    timestamp: str
    supabaseConfigured: bool = False
    databaseConnected: bool = True
    storageBucketAccessible: Optional[bool] = None
    repository: Literal["supabase", "in_memory"] = "in_memory"
    providers: Optional[ProviderDiagnostics] = None
    corsOrigins: list[str] = Field(default_factory=list)


class CaregiverPatientRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    age: int = Field(default=0, ge=0, le=130)
    relationLabel: str = "Outpatient Record"
    preferredLanguage: LanguageCode = "ta"
    caregiverName: str = "Assigned Caregiver"
    prescriptionIds: list[str] = Field(default_factory=list)
    lastVisitDate: str = ""


class CaregiverOverviewResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patients: list[CaregiverPatientRecord] = Field(default_factory=list)
    prescriptions: list[PrescriptionRecord] = Field(default_factory=list)


class UpdateLanguageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    language: LanguageCode


class UploadPrescriptionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    fileName: str
    imageUrl: str
    preferredLanguage: LanguageCode
    patientName: Optional[str] = None
    verified: Literal[False] = False
    status: Literal["pending_verification"] = "pending_verification"
    sampleKey: Optional[SampleKey] = None


class VerificationConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    medications: list[MedicationItem] = Field(..., min_length=1)
    verifiedBy: str = Field(..., min_length=1)
    reviewerNotes: str = ""
    confirmed: bool

    @field_validator("verifiedBy")
    @classmethod
    def _validate_reviewer_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Reviewer name or role is required for verification.")
        return cleaned

    @field_validator("confirmed")
    @classmethod
    def _require_explicit_confirmation(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError(
                "Explicit human confirmation (confirmed=true) is required before verification."
            )
        return value


class TranslatePrescriptionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    language: LanguageCode


class TranslatedPlanResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prescriptionId: str
    language: LanguageCode
    verified: Literal[True] = True
    status: Literal["verified"] = "verified"
    medications: list[MedicationItem]


class GenerateAudioRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    language: LanguageCode
    languageCode: Optional[str] = None
    medicationId: Optional[str] = None
    text: Optional[str] = None

    @field_validator("language", mode="before")
    @classmethod
    def _normalize_language_code(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            bcp47_map = {
                "en-in": "en",
                "ta-in": "ta",
                "hi-in": "hi",
                "bn-in": "bn",
                "te-in": "te",
            }
            lowered = cleaned.lower()
            if lowered in bcp47_map:
                return bcp47_map[lowered]
            return lowered
        return value


class AudioGuidanceResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prescriptionId: str
    medicationId: Optional[str] = None
    language: LanguageCode
    languageCode: Optional[str] = None
    transcript: str
    audioUrl: Optional[str] = None
    streamUrl: Optional[str] = None
    isPlaceholderAudio: bool = True
    provider: Optional[str] = None
    model: Optional[str] = None
    durationMs: Optional[float] = None
    requestId: Optional[str] = None
    cached: bool = False
    success: bool = True


def is_prescription_approved(record: PrescriptionRecord | None) -> bool:
    """Single canonical safety gate matching frontend `isPrescriptionApproved`."""
    return bool(
        record is not None
        and record.verified is True
        and record.status == "verified"
    )
