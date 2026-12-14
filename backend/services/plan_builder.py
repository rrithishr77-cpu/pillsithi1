"""Patient medication plan builder enforcing the clinician verification release gate."""

from __future__ import annotations

import logging

from backend.exceptions import VerificationRequiredError
from backend.schemas.prescription import (
    PrescriptionRecord,
    VerifiedPrescriptionRecord,
    is_prescription_approved,
)
from backend.services.translation import build_deterministic_localized_content

logger = logging.getLogger(__name__)


class PatientPlanBuilder:
    """Builds patient-facing medication plans strictly from verified records."""

    @staticmethod
    def build_plan(
        record: PrescriptionRecord,
        verified_record: VerifiedPrescriptionRecord | None,
    ) -> PrescriptionRecord:
        if not is_prescription_approved(record) or verified_record is None:
            logger.warning(
                "Blocked unverified patient plan release",
                extra={
                    "prescription_id": record.id,
                    "verified": record.verified,
                    "status": record.status,
                    "has_verified_record": verified_record is not None,
                },
            )
            raise VerificationRequiredError(
                'Patient medication plan requires verified=true and status="verified".'
            )

        # Build from the separated verified snapshot so unverified edits can never leak.
        plan_record = verified_record.prescriptionSnapshot.model_copy(deep=True)
        target_lang = record.preferredLanguage

        enriched_meds = []
        for med in plan_record.medications:
            localized_map = dict(med.localized)
            if target_lang not in localized_map:
                localized_map[target_lang] = build_deterministic_localized_content(
                    med, target_lang
                )
            if "en" not in localized_map:
                localized_map["en"] = build_deterministic_localized_content(med, "en")
            enriched_meds.append(med.model_copy(deep=True, update={"localized": localized_map}))

        return plan_record.model_copy(
            deep=True,
            update={
                "preferredLanguage": target_lang,
                "medications": enriched_meds,
            },
        )
