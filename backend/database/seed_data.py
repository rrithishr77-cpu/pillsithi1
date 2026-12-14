"""Synthetic demo prescription fixtures aligned with frontend demo records."""

from __future__ import annotations

from backend.schemas.prescription import (
    OriginalExtractionRecord,
    PrescriptionRecord,
    VerifiedPrescriptionRecord,
)

SAMPLE_RX_IMAGE_HANDWRITTEN = "/src/assets/images/sample_prescription_rx_1797177782972.jpg"
SAMPLE_RX_IMAGE_DISCHARGE = "/src/assets/images/sample_prescription_discharge_1797177784550.jpg"


def get_seed_prescriptions() -> list[PrescriptionRecord]:
    """Return synthetic demo prescriptions for initial local verification/demo workflows."""
    return [
        PrescriptionRecord.model_validate(
            {
                "id": "rx-lakshmi-01",
                "patientId": "pat-lakshmi",
                "patientName": "Lakshmi Narayanan",
                "patientAge": 67,
                "preferredLanguage": "ta",
                "prescribedBy": "Dr. Elizabeth Harper, MD",
                "clinicName": "Oakwood Medical Clinic",
                "prescriptionDate": "2026-12-10",
                "uploadedAt": "2026-12-10 09:42",
                "imageUrl": SAMPLE_RX_IMAGE_HANDWRITTEN,
                "imageLabel": "Handwritten Clinic Prescription",
                "verified": True,
                "status": "verified",
                "verifiedBy": "K. Raghavan, Clinical Pharmacist",
                "verifiedAt": "2026-12-10 10:05",
                "reviewerNotes": (
                    "All three chronic medications confirmed against clinic sheet. "
                    "Pantoprazole scheduled strictly before breakfast."
                ),
                "isDemo": True,
                "medications": [
                    {
                        "id": "med-metformin-1",
                        "medicineName": "Metformin",
                        "strength": "500 mg",
                        "dosage": "1 tablet",
                        "frequency": "Twice daily",
                        "timing": "Morning and Night",
                        "schedule": {
                            "morning": {"enabled": True, "pillCount": 1, "label": "1 tablet"},
                            "afternoon": {"enabled": False, "pillCount": 0, "label": ""},
                            "night": {"enabled": True, "pillCount": 1, "label": "1 tablet"},
                        },
                        "foodInstruction": "with_food",
                        "durationDays": 30,
                        "specialInstructions": "Take with morning and evening meals to reduce stomach upset.",
                        "pillShape": "oval",
                        "pillColor": "#FFFFFF",
                        "uncertainty": {
                            "medicineName": {"level": "high"},
                            "strength": {"level": "high"},
                            "dosage": {"level": "high"},
                            "frequency": {"level": "high"},
                            "timing": {"level": "high"},
                            "foodInstruction": {"level": "high"},
                            "durationDays": {"level": "high"},
                        },
                        "localized": {
                            "en": {
                                "instructionLine": "Take 1 tablet in the morning and 1 tablet at night with meals.",
                                "foodLabel": "With food",
                                "spokenScript": (
                                    "Metformin 500 milligram. Take 1 tablet in the morning with breakfast, "
                                    "and 1 tablet at night with dinner, for 30 days."
                                ),
                            },
                            "ta": {
                                "instructionLine": "காலை உணவோடு 1 மாத்திரை, இரவு உணவோடு 1 மாத்திரை எடுத்துக்கொள்ளவும்.",
                                "foodLabel": "உணவுடன்",
                                "spokenScript": (
                                    "மெட்ஃபார்மின் 500 மில்லிகிராம். காலை உணவோடு 1 மாத்திரை மற்றும் "
                                    "இரவு உணவோடு 1 மாத்திரை என 30 நாட்களுக்கு எடுத்துக்கொள்ளவும்."
                                ),
                            },
                        },
                    },
                    {
                        "id": "med-amlodipine-2",
                        "medicineName": "Amlodipine",
                        "strength": "5 mg",
                        "dosage": "1 tablet",
                        "frequency": "Once daily",
                        "timing": "Morning",
                        "schedule": {
                            "morning": {"enabled": True, "pillCount": 1, "label": "1 tablet"},
                            "afternoon": {"enabled": False, "pillCount": 0, "label": ""},
                            "night": {"enabled": False, "pillCount": 0, "label": ""},
                        },
                        "foodInstruction": "after_food",
                        "durationDays": 30,
                        "specialInstructions": "For blood pressure. Stand up slowly if feeling dizzy.",
                        "pillShape": "round",
                        "pillColor": "#FDE68A",
                        "uncertainty": {
                            "medicineName": {"level": "high"},
                            "strength": {"level": "high"},
                            "dosage": {"level": "high"},
                            "frequency": {"level": "high"},
                            "timing": {"level": "high"},
                            "foodInstruction": {"level": "high"},
                            "durationDays": {"level": "high"},
                        },
                        "localized": {
                            "en": {
                                "instructionLine": "Take 1 tablet every morning after breakfast.",
                                "foodLabel": "After food",
                                "spokenScript": (
                                    "Amlodipine 5 milligram. Take 1 tablet every morning after breakfast for 30 days."
                                ),
                            },
                            "ta": {
                                "instructionLine": "தினமும் காலை உணவுக்குப் பிறகு 1 மாத்திரை எடுத்துக்கொள்ளவும்.",
                                "foodLabel": "உணவுக்குப் பின்",
                                "spokenScript": (
                                    "அம்லோடிபைன் 5 மில்லிகிராம். தினமும் காலை உணவுக்குப் பிறகு 1 மாத்திரை "
                                    "30 நாட்களுக்கு எடுத்துக்கொள்ளவும்."
                                ),
                            },
                        },
                    },
                    {
                        "id": "med-pantoprazole-3",
                        "medicineName": "Pantoprazole",
                        "strength": "40 mg",
                        "dosage": "1 capsule",
                        "frequency": "Once daily",
                        "timing": "Early Morning",
                        "schedule": {
                            "morning": {"enabled": True, "pillCount": 1, "label": "1 capsule"},
                            "afternoon": {"enabled": False, "pillCount": 0, "label": ""},
                            "night": {"enabled": False, "pillCount": 0, "label": ""},
                        },
                        "foodInstruction": "before_food",
                        "durationDays": 30,
                        "specialInstructions": "Swallow whole 30 minutes before breakfast.",
                        "pillShape": "capsule",
                        "pillColor": "#BAE6FD",
                        "uncertainty": {
                            "medicineName": {"level": "high"},
                            "strength": {"level": "high"},
                            "dosage": {"level": "high"},
                            "frequency": {"level": "high"},
                            "timing": {"level": "high"},
                            "foodInstruction": {"level": "high"},
                            "durationDays": {"level": "high"},
                        },
                        "localized": {
                            "en": {
                                "instructionLine": "Take 1 capsule in the morning before breakfast.",
                                "foodLabel": "Before food",
                                "spokenScript": (
                                    "Pantoprazole 40 milligram. Swallow 1 capsule whole every morning "
                                    "30 minutes before breakfast for 30 days."
                                ),
                            },
                            "ta": {
                                "instructionLine": "காலை உணவுக்கு 30 நிமிடம் முன் 1 கேப்சூல் விழுங்கவும்.",
                                "foodLabel": "உணவுக்கு முன்",
                                "spokenScript": (
                                    "பான்டோபிரசோல் 40 மில்லிகிராம். தினமும் காலை உணவுக்கு 30 நிமிடம் முன் "
                                    "1 கேப்சூலை முழுதாக விழுங்கவும்."
                                ),
                            },
                        },
                    },
                ],
            }
        ),
        PrescriptionRecord.model_validate(
            {
                "id": "rx-ramesh-02",
                "patientId": "pat-ramesh",
                "patientName": "Ramesh Verma",
                "patientAge": 62,
                "preferredLanguage": "hi",
                "prescribedBy": "Dr. Emily R. Hayes",
                "clinicName": "Cityside Community Hospital",
                "prescriptionDate": "2026-12-12",
                "uploadedAt": "2026-12-12 16:15",
                "imageUrl": SAMPLE_RX_IMAGE_DISCHARGE,
                "imageLabel": "Printed Outpatient Pharmacy Sheet",
                "verified": False,
                "status": "pending_verification",
                "isDemo": True,
                "medications": [
                    {
                        "id": "med-amoxicillin-1",
                        "medicineName": "Amoxicillin",
                        "strength": "500 mg",
                        "dosage": "1 capsule",
                        "frequency": "Every 8 hours (3 times daily)",
                        "timing": "Morning, Afternoon, Night",
                        "schedule": {
                            "morning": {"enabled": True, "pillCount": 1, "label": "1 capsule"},
                            "afternoon": {"enabled": True, "pillCount": 1, "label": "1 capsule"},
                            "night": {"enabled": True, "pillCount": 1, "label": "1 capsule"},
                        },
                        "foodInstruction": "unspecified",
                        "durationDays": 7,
                        "specialInstructions": "Complete the full 7-day antibiotic course.",
                        "pillShape": "capsule",
                        "pillColor": "#FCA5A5",
                        "uncertainty": {
                            "medicineName": {"level": "high"},
                            "strength": {"level": "high"},
                            "dosage": {"level": "high"},
                            "frequency": {"level": "high"},
                            "timing": {"level": "high"},
                            "foodInstruction": {
                                "level": "uncertain",
                                "note": "Food timing is not printed on the pharmacy sheet. Confirm with prescriber or pharmacist.",
                            },
                            "durationDays": {"level": "high"},
                        },
                        "localized": {},
                    },
                    {
                        "id": "med-paracetamol-2",
                        "medicineName": "Paracetamol",
                        "strength": "650 mg",
                        "dosage": "1 tablet",
                        "frequency": "Every 4-6 hours as needed",
                        "timing": "As needed for fever or pain",
                        "schedule": {
                            "morning": {"enabled": True, "pillCount": 1, "label": "1 tablet (if fever)"},
                            "afternoon": {"enabled": True, "pillCount": 1, "label": "1 tablet (if fever)"},
                            "night": {"enabled": False, "pillCount": 0, "label": ""},
                        },
                        "foodInstruction": "after_food",
                        "durationDays": None,
                        "specialInstructions": "Maximum 4 grams in 24 hours. Do not exceed 6 tablets per day.",
                        "pillShape": "oval",
                        "pillColor": "#FFFFFF",
                        "uncertainty": {
                            "medicineName": {"level": "high"},
                            "strength": {"level": "high"},
                            "dosage": {"level": "high"},
                            "frequency": {
                                "level": "uncertain",
                                "note": "PRN (as-needed) schedule detected. Confirm maximum daily limit with caregiver.",
                            },
                            "timing": {
                                "level": "uncertain",
                                "note": "Confirm whether morning/afternoon/night reminders apply.",
                            },
                            "foodInstruction": {"level": "high"},
                            "durationDays": {
                                "level": "missing",
                                "note": "Duration not stated on prescription. Do not guess; verify with clinician.",
                            },
                        },
                        "localized": {},
                    },
                ],
            }
        ),
        PrescriptionRecord.model_validate(
            {
                "id": "rx-demo-tamil",
                "patientId": "pat-demo",
                "patientName": "Meenakshi Sundaram (Demo Patient)",
                "patientAge": 64,
                "preferredLanguage": "ta",
                "prescribedBy": "Dr. Elizabeth Harper, MD",
                "clinicName": "Oakwood Medical Clinic (Synthetic Demo)",
                "prescriptionDate": "2026-12-13",
                "uploadedAt": "2026-12-13 08:00",
                "imageUrl": SAMPLE_RX_IMAGE_HANDWRITTEN,
                "imageLabel": "Synthetic Clinic Prescription Sample",
                "verified": False,
                "status": "pending_verification",
                "isDemo": True,
                "medications": [
                    {
                        "id": "demo-med-1",
                        "medicineName": "Metformin",
                        "strength": "500 mg",
                        "dosage": "1 tablet",
                        "frequency": "Twice daily (bid)",
                        "timing": "Morning and Night",
                        "schedule": {
                            "morning": {"enabled": True, "pillCount": 1, "label": "1 tablet"},
                            "afternoon": {"enabled": False, "pillCount": 0, "label": ""},
                            "night": {"enabled": True, "pillCount": 1, "label": "1 tablet"},
                        },
                        "foodInstruction": "with_food",
                        "durationDays": 30,
                        "specialInstructions": "Take with breakfast and dinner (#60 total tablets).",
                        "pillShape": "oval",
                        "pillColor": "#FFFFFF",
                        "uncertainty": {
                            "medicineName": {"level": "high"},
                            "strength": {"level": "high"},
                            "dosage": {"level": "high"},
                            "frequency": {
                                "level": "uncertain",
                                "note": 'Abbreviation "bid" extracted as twice daily — clinician to confirm Morning + Night split.',
                            },
                            "timing": {"level": "high"},
                            "foodInstruction": {"level": "high"},
                            "durationDays": {"level": "high"},
                        },
                        "localized": {},
                    },
                    {
                        "id": "demo-med-2",
                        "medicineName": "Amlodipine",
                        "strength": "5 mg",
                        "dosage": "1 tablet",
                        "frequency": "Once daily",
                        "timing": "Morning (am)",
                        "schedule": {
                            "morning": {"enabled": True, "pillCount": 1, "label": "1 tablet"},
                            "afternoon": {"enabled": False, "pillCount": 0, "label": ""},
                            "night": {"enabled": False, "pillCount": 0, "label": ""},
                        },
                        "foodInstruction": "after_food",
                        "durationDays": 30,
                        "specialInstructions": "Take each morning (#30 tablets).",
                        "pillShape": "round",
                        "pillColor": "#FDE68A",
                        "uncertainty": {
                            "medicineName": {"level": "high"},
                            "strength": {"level": "high"},
                            "dosage": {"level": "high"},
                            "frequency": {"level": "high"},
                            "timing": {"level": "high"},
                            "foodInstruction": {
                                "level": "uncertain",
                                "note": 'Prescription says "daily am" without specifying food. Confirm with pharmacist.',
                            },
                            "durationDays": {"level": "high"},
                        },
                        "localized": {},
                    },
                    {
                        "id": "demo-med-3",
                        "medicineName": "Pantoprazole",
                        "strength": "40 mg",
                        "dosage": "1 capsule",
                        "frequency": "Once daily",
                        "timing": "Before breakfast",
                        "schedule": {
                            "morning": {"enabled": True, "pillCount": 1, "label": "1 capsule"},
                            "afternoon": {"enabled": False, "pillCount": 0, "label": ""},
                            "night": {"enabled": False, "pillCount": 0, "label": ""},
                        },
                        "foodInstruction": "before_food",
                        "durationDays": 30,
                        "specialInstructions": "Take 1 capsule daily before breakfast (#30 capsules).",
                        "pillShape": "capsule",
                        "pillColor": "#BAE6FD",
                        "uncertainty": {
                            "medicineName": {"level": "high"},
                            "strength": {"level": "high"},
                            "dosage": {"level": "high"},
                            "frequency": {"level": "high"},
                            "timing": {"level": "high"},
                            "foodInstruction": {"level": "high"},
                            "durationDays": {"level": "high"},
                        },
                        "localized": {},
                    },
                ],
            }
        ),
    ]


def build_seed_extraction_and_verification(
    record: PrescriptionRecord,
) -> tuple[OriginalExtractionRecord, VerifiedPrescriptionRecord | None]:
    """Create initial extraction snapshot (and verification snapshot if pre-verified)."""
    unverified_copy = record.model_copy(
        deep=True,
        update={
            "verified": False,
            "status": "pending_verification",
            "verifiedBy": None,
            "verifiedAt": None,
            "reviewerNotes": None,
        },
    )
    original = OriginalExtractionRecord(
        prescriptionId=record.id,
        extractedAt=record.uploadedAt or "2026-12-13T08:00:00Z",
        provider="synthetic_demo",
        rawPayload={"source": "synthetic_seed", "prescriptionId": record.id},
        normalizedPrescription=unverified_copy,
    )
    if record.verified and record.status == "verified":
        verified = VerifiedPrescriptionRecord(
            prescriptionId=record.id,
            verifiedAt=record.verifiedAt or "2026-12-10T10:05:00Z",
            verifiedBy=record.verifiedBy or "Clinical Reviewer",
            reviewerNotes=record.reviewerNotes or "",
            confirmed=True,
            medications=record.model_copy(deep=True).medications,
            prescriptionSnapshot=record.model_copy(deep=True),
        )
        return original, verified
    return original, None
