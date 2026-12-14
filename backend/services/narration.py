"""Structured medication narration preparation and validation for TTS."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass

from backend.exceptions import NarrationValidationError, PrescriptionNotFoundError
from backend.schemas.prescription import (
    FoodInstruction,
    LanguageCode,
    MedicationItem,
    PrescriptionRecord,
)

_TAMIL_CHAR_RE = re.compile(r"[\u0B80-\u0BFF]")
_ANY_WORD_LETTER_RE = re.compile(r"[A-Za-z\u0900-\u0DFF]")
_NUMBERS_ONLY_RE = re.compile(r"^[\d\s.,:/\-+#*()]+$")

_SARVAM_BCP47: dict[LanguageCode, str] = {
    "en": "en-IN",
    "ta": "ta-IN",
    "hi": "hi-IN",
    "bn": "bn-IN",
    "te": "te-IN",
}

_TAMIL_ORDINALS: dict[int, str] = {
    1: "முதல் மருந்து",
    2: "இரண்டாவது மருந்து",
    3: "மூன்றாவது மருந்து",
    4: "நான்காவது மருந்து",
    5: "ஐந்தாவது மருந்து",
    6: "ஆறாவது மருந்து",
    7: "ஏழாவது மருந்து",
    8: "எட்டாவது மருந்து",
    9: "ஒன்பதாவது மருந்து",
    10: "பத்தாவது மருந்து",
}

_TAMIL_SMALL_COUNTS: dict[int, str] = {
    1: "ஒரு",
    2: "இரண்டு",
    3: "மூன்று",
    4: "நான்கு",
    5: "ஐந்து",
    6: "ஆறு",
}

_TAMIL_FOOD_PHRASES: dict[FoodInstruction, str] = {
    "before_food": "உணவுக்கு முன்",
    "after_food": "உணவுக்குப் பிறகு",
    "with_food": "உணவுடன்",
    "empty_stomach": "வெறும் வயிற்றில்",
    "any_time": "உணவுக்கு முன் அல்லது பின் எப்போது வேண்டுமானாலும்",
    "unspecified": "உணவு நேரத்தை மருத்துவரிடம் அல்லது மருந்தாளரிடம் உறுதிப்படுத்திய பின்",
}

_TAMIL_MEDICINE_NAMES: dict[str, str] = {
    "metformin": "மெட்ஃபார்மின்",
    "amlodipine": "அம்லோடிபைன்",
    "pantoprazole": "பான்டோபிரசோல்",
    "amoxicillin": "அமாக்சிசிலின்",
    "paracetamol": "பாராசிட்டமால்",
    "acetaminophen": "அசெட்டமினோஃபென்",
    "atorvastatin": "அடோர்வாஸ்டாடின்",
    "aspirin": "ஆஸ்பிரின்",
    "glimepiride": "கிளிமெபிரைடு",
    "azithromycin": "அசித்ரோமைசின்",
    "cetirizine": "செட்டிரிசைன்",
    "levocetirizine": "லெவோசெட்டிரிசைன்",
    "losartan": "லோசார்டன்",
    "omeprazole": "ஓமேபிரசோல்",
    "rabeprazole": "ரபேபிரசோல்",
    "clopidogrel": "குளோபிடோக்ரெல்",
    "rosuvastatin": "ரோசுவாஸ்டாடின்",
    "telmisartan": "டெல்மிசார்டன்",
    "montelukast": "மாண்டெலுகாஸ்ட்",
    "ibuprofen": "இபுப்ரோஃபென்",
    "insulin": "இன்சுலின்",
}

# Ordered longest/most-specific patterns first to map common clinical warnings cleanly to Tamil.
_TAMIL_WARNING_PHRASES: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"take with morning and evening meals to reduce stomach upset\.?", re.I),
        "வயிற்று உபாதையைத் தவிர்க்க காலை மற்றும் இரவு உணவுடன் எடுத்துக்கொள்ளவும்.",
    ),
    (
        re.compile(r"for blood pressure\.?\s*stand up slowly if feeling dizzy\.?", re.I),
        "இரத்த அழுத்தத்திற்கான மருந்து. தலைசுற்றல் ஏற்பட்டால் மெதுவாக எழுந்திருக்கவும்.",
    ),
    (
        re.compile(r"swallow whole 30 minutes before breakfast\.?", re.I),
        "காலை உணவுக்கு 30 நிமிடங்களுக்கு முன்பு முழுதாக விழுங்கவும்.",
    ),
    (
        re.compile(r"complete (?:the )?full(?:\s+\d+-day)?\s+(?:course of antibiotics|antibiotic course)\.?.*", re.I),
        "மருத்துவர் கூறிய முழு கால அளவிற்கும் இந்த ஆன்டிபயாடிக் மருந்தைத் தவறாமல் எடுத்துக்கொள்ளவும்.",
    ),
    (
        re.compile(r"maximum\s+(\d+)\s*(?:grams|gm|g)\s+in\s+24\s+hours\.?\s*(?:do not exceed\s+(\d+)\s+tablets\s+per\s+day\.?)?", re.I),
        "24 மணி நேரத்தில் அதிகபட்சம் \\1 கிராமுக்கு மேல் எடுத்துக்கொள்ளக் கூடாது.",
    ),
    (
        re.compile(r"do not crush or chew\.?", re.I),
        "மாத்திரையை உடைக்கவோ மெல்லவோ கூடாது.",
    ),
    (
        re.compile(r"if fever|for fever or pain", re.I),
        "காய்ச்சல் அல்லது வலி இருக்கும்போது மட்டும் எடுத்துக்கொள்ளவும்.",
    ),
]


@dataclass(frozen=True)
class PreparedNarration:
    """Validated spoken narration ready for TTS synthesis."""

    transcript: str
    narration_hash: str
    language: LanguageCode
    language_code: str
    expected_med_names: tuple[str, ...]
    medication_count: int


def compute_narration_hash(text: str) -> str:
    """Return a stable SHA-256 digest for cache keying."""
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


def _format_tamil_medicine_name(medicine_name: str) -> str:
    """Keep drug names recognizable in Tamil while safely preserving mixed/brand tokens."""
    cleaned = " ".join(medicine_name.strip().split())
    if not cleaned:
        return ""

    tokens = cleaned.split()
    base = tokens[0].lower()
    if base in _TAMIL_MEDICINE_NAMES:
        tamil_base = _TAMIL_MEDICINE_NAMES[base]
        if len(tokens) == 1:
            return tamil_base
        suffix = " ".join(tokens[1:])
        return f"{tamil_base} {suffix}".strip()

    # Preserve unknown/compound/brand names in English so they are never distorted.
    return cleaned


def normalize_units_for_tamil_speech(text: str) -> str:
    """Normalize clinical units, abbreviations, and symbols into Tamil speech-friendly forms."""
    out = text.strip()
    if not out:
        return ""

    # Replace clinical punctuation that harms TTS prosody.
    out = out.replace("·", ", ").replace("—", ", ").replace("–", ", ")
    out = re.sub(r"#\s*(\d+)", r"மொத்தம் \1", out)

    # Units attached to numbers -> spoken Tamil units.
    out = re.sub(r"(\d+(?:\.\d+)?)\s*mcg\b", r"\1 மைக்ரோகிராம்", out, flags=re.I)
    out = re.sub(r"(\d+(?:\.\d+)?)\s*ug\b", r"\1 மைக்ரோகிராம்", out, flags=re.I)
    out = re.sub(r"(\d+(?:\.\d+)?)\s*mg\b", r"\1 மில்லிகிராம்", out, flags=re.I)
    out = re.sub(r"(\d+(?:\.\d+)?)\s*ml\b", r"\1 மில்லிலிட்டர்", out, flags=re.I)
    out = re.sub(r"(\d+(?:\.\d+)?)\s*(?:grams|gram|gms|gm|g)\b", r"\1 கிராம்", out, flags=re.I)
    out = re.sub(r"(\d+(?:\.\d+)?)\s*iu\b", r"\1 ஐயூ", out, flags=re.I)
    out = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"\1 சதவீதம்", out)

    # Common dosage nouns in mixed instructions.
    out = re.sub(r"\btablets?\b", "மாத்திரை", out, flags=re.I)
    out = re.sub(r"\bcapsules?\b", "கேப்சூல்", out, flags=re.I)
    out = re.sub(r"\bdays?\b", "நாட்கள்", out, flags=re.I)

    out = re.sub(r"\s{2,}", " ", out)
    out = re.sub(r"\s+([,.])", r"\1", out)
    return out.strip()


def normalize_units_for_english_speech(text: str) -> str:
    """Normalize clinical units into speech-friendly English forms."""
    out = text.strip()
    if not out:
        return ""
    out = out.replace("·", ", ").replace("—", ", ").replace("–", ", ")
    out = re.sub(r"(\d+(?:\.\d+)?)\s*mcg\b", r"\1 microgram", out, flags=re.I)
    out = re.sub(r"(\d+(?:\.\d+)?)\s*mg\b", r"\1 milligram", out, flags=re.I)
    out = re.sub(r"(\d+(?:\.\d+)?)\s*ml\b", r"\1 milliliter", out, flags=re.I)
    out = re.sub(r"(\d+(?:\.\d+)?)\s*(?:gm|g)\b", r"\1 gram", out, flags=re.I)
    out = re.sub(r"\s{2,}", " ", out)
    return out.strip()


def _tamil_quantity_phrase(count: int, pill_shape: str) -> str:
    qty = _TAMIL_SMALL_COUNTS.get(count, str(count))
    if pill_shape == "capsule":
        noun = "கேப்சூல்" if count == 1 else "கேப்சூல்கள்"
    else:
        noun = "மாத்திரை" if count == 1 else "மாத்திரைகள்"
    return f"{qty} {noun}"


def _tamil_dosage_phrase(med: MedicationItem) -> str:
    """Convert free-text dosage like '1 tablet' or '5 ml' into natural Tamil."""
    dosage = med.dosage.strip()
    match = re.match(r"^(\d+)\s*(tablet|tablets|capsule|capsules)\b", dosage, flags=re.I)
    if match:
        count = int(match.group(1))
        shape = "capsule" if "capsule" in match.group(2).lower() else "tablet"
        return _tamil_quantity_phrase(count, shape)
    normalized = normalize_units_for_tamil_speech(dosage)
    return normalized or _tamil_quantity_phrase(1, med.pillShape)


def _translate_special_instructions_to_tamil(med: MedicationItem) -> str:
    """Translate or safely frame important clinical warnings in Tamil."""
    raw = " ".join(med.specialInstructions.strip().split())
    if not raw:
        return ""

    # Skip purely administrative count annotations already conveyed in duration/dosage.
    cleaned = re.sub(r"\(#\d+\s+total\s+(?:tablets|capsules)\)\.?", "", raw, flags=re.I).strip()
    cleaned = re.sub(r"\(#\d+\s+(?:tablets|capsules)\)\.?", "", cleaned, flags=re.I).strip()
    if not cleaned:
        return ""

    for pattern, template in _TAMIL_WARNING_PHRASES:
        match = pattern.search(cleaned)
        if match:
            if "\\1" in template and match.lastindex:
                return template.replace("\\1", match.group(1))
            return template

    # If a verified Tamil localized script already includes extra note, prefer normalized text.
    normalized = normalize_units_for_tamil_speech(cleaned)
    if _TAMIL_CHAR_RE.search(normalized):
        return f"முக்கிய குறிப்பு: {normalized.rstrip('.')}."
    return f"முக்கிய குறிப்பு: {normalized.rstrip('.')}."


def prepare_tamil_medication_narration(
    med: MedicationItem,
    *,
    ordinal_index: int | None = None,
) -> str:
    """Build complete, natural spoken Tamil instructions for a single MedicationItem."""
    med_label = _format_tamil_medicine_name(med.medicineName)
    strength_spoken = normalize_units_for_tamil_speech(med.strength)
    header_core = f"{med_label} {strength_spoken}".strip()

    if ordinal_index is not None:
        ordinal_label = _TAMIL_ORDINALS.get(ordinal_index, f"மருந்து {ordinal_index}")
        intro = f"{ordinal_label}: {header_core}."
    else:
        intro = f"{header_core}."

    slot_clauses: list[str] = []
    if med.schedule.morning.enabled:
        qty_phrase = _tamil_quantity_phrase(med.schedule.morning.pillCount, med.pillShape)
        slot_clauses.append(f"காலையில் {qty_phrase}")
    if med.schedule.afternoon.enabled:
        qty_phrase = _tamil_quantity_phrase(med.schedule.afternoon.pillCount, med.pillShape)
        slot_clauses.append(f"மதியம் {qty_phrase}")
    if med.schedule.night.enabled:
        qty_phrase = _tamil_quantity_phrase(med.schedule.night.pillCount, med.pillShape)
        slot_clauses.append(f"இரவில் {qty_phrase}")

    food_phrase = _TAMIL_FOOD_PHRASES[med.foodInstruction]

    if slot_clauses:
        if len(slot_clauses) == 1:
            schedule_text = slot_clauses[0]
        elif len(slot_clauses) == 2:
            schedule_text = f"{slot_clauses[0]} மற்றும் {slot_clauses[1]}"
        else:
            schedule_text = f"{slot_clauses[0]}, {slot_clauses[1]} மற்றும் {slot_clauses[2]}"

        if med.frequency and "every" in med.frequency.lower() and "hours" in med.frequency.lower():
            freq_note = normalize_units_for_tamil_speech(med.frequency)
            freq_match = re.search(r"(\d+)\s*hours", med.frequency, flags=re.I)
            freq_prefix = (
                f"ஒவ்வொரு {freq_match.group(1)} மணி நேரத்திற்கும் ஒரு முறை, "
                if freq_match
                else ""
            )
            schedule_sentence = f"{freq_prefix}{schedule_text}, {food_phrase} எடுத்துக்கொள்ளவும்."
        else:
            schedule_sentence = f"தினமும் {schedule_text}, {food_phrase} எடுத்துக்கொள்ளவும்."
    else:
        dosage_phrase = _tamil_dosage_phrase(med)
        schedule_sentence = (
            f"தேவைப்படும்போது மட்டும் {dosage_phrase}, {food_phrase} எடுத்துக்கொள்ளவும்."
        )

    if med.durationDays is not None:
        duration_sentence = f"மொத்தம் {med.durationDays} நாட்களுக்குத் தொடர்ந்து எடுத்துக்கொள்ளவும்."
    else:
        duration_sentence = "மருத்துவர் கூறிய காலம் வரை எடுத்துக்கொள்ளவும்."

    warning_sentence = _translate_special_instructions_to_tamil(med)

    parts = [intro, schedule_sentence, duration_sentence]
    if warning_sentence:
        parts.append(warning_sentence)

    return " ".join(part.strip() for part in parts if part and part.strip())


def prepare_english_medication_narration(
    med: MedicationItem,
    *,
    ordinal_index: int | None = None,
) -> str:
    """Build clean spoken English instructions from a MedicationItem."""
    strength_spoken = normalize_units_for_english_speech(med.strength)
    header_core = f"{med.medicineName} {strength_spoken}".strip()
    intro = f"Medicine {ordinal_index}: {header_core}." if ordinal_index is not None else f"{header_core}."

    form = "capsule" if med.pillShape == "capsule" else "tablet"
    slot_clauses: list[str] = []
    for slot_name, slot in (
        ("in the morning", med.schedule.morning),
        ("in the afternoon", med.schedule.afternoon),
        ("at night", med.schedule.night),
    ):
        if slot.enabled:
            noun = form if slot.pillCount == 1 else f"{form}s"
            slot_clauses.append(f"{slot.pillCount} {noun} {slot_name}")

    food_labels: dict[FoodInstruction, str] = {
        "before_food": "before food",
        "after_food": "after food",
        "with_food": "with food",
        "empty_stomach": "on an empty stomach",
        "any_time": "with or without food",
        "unspecified": "after confirming food timing with your pharmacist",
    }
    food_text = food_labels[med.foodInstruction]

    if slot_clauses:
        schedule_sentence = f"Take {', '.join(slot_clauses)}, {food_text}."
    else:
        schedule_sentence = f"Take {med.dosage} only when needed, {food_text}."

    duration_sentence = (
        f"Continue for {med.durationDays} days."
        if med.durationDays is not None
        else "Continue as advised by your doctor."
    )
    warning_sentence = normalize_units_for_english_speech(med.specialInstructions)
    parts = [intro, schedule_sentence, duration_sentence]
    if warning_sentence:
        parts.append(warning_sentence.rstrip(".") + ".")
    return " ".join(parts)


def validate_narration(
    transcript: str,
    *,
    language: LanguageCode,
    expected_meds: list[MedicationItem] | None = None,
) -> str:
    """Ensure narration is non-empty, not JSON, not numbers-only, and complete."""
    cleaned = " ".join(transcript.strip().split())
    if not cleaned:
        raise NarrationValidationError(
            "Prepared medication narration is empty and cannot be synthesized."
        )

    # Reject accidental JSON payloads sent to TTS.
    if (cleaned.startswith("{") and cleaned.endswith("}")) or (
        cleaned.startswith("[") and cleaned.endswith("]")
    ):
        try:
            json.loads(cleaned)
            raise NarrationValidationError(
                "Structured JSON cannot be sent directly to text-to-speech."
            )
        except json.JSONDecodeError:
            pass
    if '"medicineName"' in cleaned or '"spokenScript"' in cleaned:
        raise NarrationValidationError(
            "Raw medication JSON keys detected in TTS narration payload."
        )

    if _NUMBERS_ONLY_RE.match(cleaned) or not _ANY_WORD_LETTER_RE.search(cleaned):
        raise NarrationValidationError(
            "Narration contains only numbers or symbols without spoken instructions."
        )

    if language == "ta":
        tamil_chars = _TAMIL_CHAR_RE.findall(cleaned)
        min_tamil_chars = 10 if expected_meds else 3
        if len(tamil_chars) < min_tamil_chars:
            raise NarrationValidationError(
                "Tamil narration is incomplete or lacks sufficient Tamil script instructions."
            )

    if expected_meds:
        from backend.services.translation import _MEDICINE_TRANSLITERATIONS

        lowered_cleaned = cleaned.lower()
        for med in expected_meds:
            raw_name = med.medicineName.strip().lower()
            tamil_name = _format_tamil_medicine_name(med.medicineName).lower()
            base_token = raw_name.split()[0] if raw_name else ""
            localized_variants = {raw_name, tamil_name}
            if base_token:
                localized_variants.add(base_token)
                for key, lang_map in _MEDICINE_TRANSLITERATIONS.items():
                    if key in raw_name:
                        localized_variants.update(v.lower() for v in lang_map.values())
            if not any(variant and variant in lowered_cleaned for variant in localized_variants):
                raise NarrationValidationError(
                    f'Narration validation failed: missing medication "{med.medicineName}".'
                )

    return cleaned


def sanitize_custom_narration(text: str, language: LanguageCode) -> str:
    """Normalize and validate an explicit text narration input."""
    if language == "ta":
        normalized = normalize_units_for_tamil_speech(text)
    elif language == "en":
        normalized = normalize_units_for_english_speech(text)
    else:
        normalized = text.replace("·", ", ").replace("—", ", ").strip()
    return validate_narration(normalized, language=language, expected_meds=None)


def prepare_medication_narration(
    record: PrescriptionRecord,
    *,
    language: LanguageCode,
    medication_id: str | None = None,
    custom_text: str | None = None,
) -> PreparedNarration:
    """Prepare and validate complete spoken narration from a verified prescription."""
    target_meds = record.medications
    if medication_id:
        med = next((m for m in record.medications if m.id == medication_id), None)
        if med is None:
            raise PrescriptionNotFoundError(
                f'Medication "{medication_id}" not found on prescription "{record.id}".'
            )
        target_meds = [med]

    if custom_text and custom_text.strip():
        validated = sanitize_custom_narration(custom_text, language)
        return PreparedNarration(
            transcript=validated,
            narration_hash=compute_narration_hash(validated),
            language=language,
            language_code=_SARVAM_BCP47[language],
            expected_med_names=tuple(m.medicineName for m in target_meds),
            medication_count=len(target_meds),
        )

    if not target_meds:
        raise NarrationValidationError(
            "Prescription has no medications to narrate."
        )

    use_ordinals = len(target_meds) > 1
    if language == "ta":
        clauses = [
            prepare_tamil_medication_narration(
                med,
                ordinal_index=(idx if use_ordinals else None),
            )
            for idx, med in enumerate(target_meds, start=1)
        ]
        if len(target_meds) > 1:
            transcript = (
                "வணக்கம். உங்கள் மருந்து விவரங்கள்: "
                + " ".join(clauses)
            )
        else:
            transcript = clauses[0]
    elif language == "en":
        clauses = [
            prepare_english_medication_narration(
                med,
                ordinal_index=(idx if use_ordinals else None),
            )
            for idx, med in enumerate(target_meds, start=1)
        ]
        transcript = " ".join(clauses)
    else:
        # Other Indian languages (hi, bn, te): use verified localized spokenScript or deterministic builder.
        from backend.services.translation import build_deterministic_localized_content

        clauses = []
        for idx, med in enumerate(target_meds, start=1):
            localized = med.localized.get(language) or build_deterministic_localized_content(
                med, language
            )
            prefix = f"{idx}. " if use_ordinals else ""
            clauses.append(f"{prefix}{localized.spokenScript}".strip())
        transcript = " ".join(clauses)

    validated = validate_narration(
        transcript,
        language=language,
        expected_meds=target_meds,
    )
    return PreparedNarration(
        transcript=validated,
        narration_hash=compute_narration_hash(validated),
        language=language,
        language_code=_SARVAM_BCP47[language],
        expected_med_names=tuple(m.medicineName for m in target_meds),
        medication_count=len(target_meds),
    )
