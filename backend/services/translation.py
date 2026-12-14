"""Translation service interfaces and Sarvam / deterministic clinical phrasebook providers."""

from __future__ import annotations

import json
import logging
from typing import Protocol

import httpx

from backend.config import Settings
from backend.exceptions import ProviderUnavailableError, VerificationRequiredError
from backend.schemas.prescription import (
    FoodInstruction,
    LanguageCode,
    LocalizedMedContent,
    MedicationItem,
    PrescriptionRecord,
    is_prescription_approved,
)

logger = logging.getLogger(__name__)

_SARVAM_LANG_CODES: dict[LanguageCode, str] = {
    "en": "en-IN",
    "ta": "ta-IN",
    "hi": "hi-IN",
    "bn": "bn-IN",
    "te": "te-IN",
}

_LANGUAGE_STRINGS: dict[LanguageCode, dict[str, object]] = {
    "en": {
        "morning": "Morning",
        "afternoon": "Afternoon",
        "night": "Night",
        "tablet": "tablet",
        "capsule": "capsule",
        "days": "days",
        "take": "Take",
        "for_prefix": "for",
        "as_needed": "Take only when needed",
        "food": {
            "before_food": "Before food",
            "after_food": "After food",
            "with_food": "With food",
            "empty_stomach": "Empty stomach",
            "any_time": "With or without food",
            "unspecified": "Check food timing",
        },
    },
    "ta": {
        "morning": "காலை",
        "afternoon": "மதியம்",
        "night": "இரவு",
        "tablet": "மாத்திரை",
        "capsule": "கேப்சூல்",
        "days": "நாட்கள்",
        "take": "எடுத்துக்கொள்ளவும்",
        "for_prefix": "மொத்தம்",
        "as_needed": "தேவைப்படும்போது மட்டும் எடுத்துக்கொள்ளவும்",
        "food": {
            "before_food": "உணவுக்கு முன்",
            "after_food": "உணவுக்குப் பின்",
            "with_food": "உணவுடன்",
            "empty_stomach": "வெறும் வயிற்றில்",
            "any_time": "எப்போது வேண்டுமானாலும்",
            "unspecified": "உணவு நேரத்தைக் கேட்கவும்",
        },
    },
    "hi": {
        "morning": "सुबह",
        "afternoon": "दोपहर",
        "night": "रात",
        "tablet": "गोली",
        "capsule": "कैप्सूल",
        "days": "दिन",
        "take": "लें",
        "for_prefix": "कुल",
        "as_needed": "केवल आवश्यकता पड़ने पर लें",
        "food": {
            "before_food": "खाने से पहले",
            "after_food": "खाने के बाद",
            "with_food": "खाने के साथ",
            "empty_stomach": "खाली पेट",
            "any_time": "खाने से पहले या बाद में",
            "unspecified": "खाने का समय पूछें",
        },
    },
    "bn": {
        "morning": "সকাল",
        "afternoon": "দুপুর",
        "night": "রাত",
        "tablet": "ট্যাবলেট",
        "capsule": "ক্যাপসুল",
        "days": "দিন",
        "take": "খাবেন",
        "for_prefix": "মোট",
        "as_needed": "প্রয়োজন হলে তবেই খাবেন",
        "food": {
            "before_food": "খাবারের আগে",
            "after_food": "খাবারের পরে",
            "with_food": "খাবারের সাথে",
            "empty_stomach": "খালি পেটে",
            "any_time": "যেকোনো সময়",
            "unspecified": "খাবারের সময় যাচাই করুন",
        },
    },
    "te": {
        "morning": "ఉదయం",
        "afternoon": "మధ్యాహ్నం",
        "night": "రాత్రి",
        "tablet": "మాత్ర",
        "capsule": "క్యాప్సూల్",
        "days": "రోజులు",
        "take": "వేసుకోండి",
        "for_prefix": "మొత్తం",
        "as_needed": "అవసరమైనప్పుడు మాత్రమే వేసుకోండి",
        "food": {
            "before_food": "భోజనానికి ముందు",
            "after_food": "భోజనం తర్వాత",
            "with_food": "భోజనంతో పాటు",
            "empty_stomach": "ఖాళీ కడుపుతో",
            "any_time": "ఎప్పుడైనా",
            "unspecified": "భోజన సమయం అడగండి",
        },
    },
}

_MEDICINE_TRANSLITERATIONS: dict[str, dict[LanguageCode, str]] = {
    "metformin": {
        "ta": "மெட்ஃபார்மின்",
        "hi": "मेटफॉर्मिन",
        "bn": "মেটফরমিন",
        "te": "మెట్‌ఫార్మిన్",
    },
    "amlodipine": {
        "ta": "அம்லோடிபைன்",
        "hi": "एम्लोडिपाइन",
        "bn": "অ্যামলোডিপাইন",
        "te": "ఆమ్లోడిపైన్",
    },
    "pantoprazole": {
        "ta": "பான்டோபிரசோல்",
        "hi": "पैंटोप्राजोल",
        "bn": "প্যান্টোপ্রাজল",
        "te": "పాంటోప్రజోల్",
    },
    "amoxicillin": {
        "ta": "அமாக்சிசிலின்",
        "hi": "एमोक्सिसिलिन",
        "bn": "অ্যামোক্সিসিলিন",
        "te": "అమోక్సిసిలిన్",
    },
    "paracetamol": {
        "ta": "பாராசிட்டமால்",
        "hi": "पैरासिटामोल",
        "bn": "প্যারাসিটামল",
        "te": "పారాసెటమాల్",
    },
    "atorvastatin": {
        "ta": "அடோர்வாஸ்டாடின்",
        "hi": "एटोरवास्टेटिन",
        "bn": "অ্যাটোরভাস্ট্যাটিন",
        "te": "అటోర్వాస్టాటిన్",
    },
    "aspirin": {
        "ta": "ஆஸ்பிரின்",
        "hi": "एस्पिरिन",
        "bn": "অ্যাসপিরিন",
        "te": "ఆస్పిరిన్",
    },
    "glimepiride": {
        "ta": "கிளிமெபிரைடு",
        "hi": "ग्लिमेपिराइड",
        "bn": "গ্লিমেপিরাইড",
        "te": "గ్లిమెపిరైడ్",
    },
}


def build_deterministic_localized_content(
    med: MedicationItem,
    language: LanguageCode,
) -> LocalizedMedContent:
    """Deterministic clinical phrasebook builder (used for English and synthetic demo data)."""
    strings = _LANGUAGE_STRINGS[language]
    food_map: dict[FoodInstruction, str] = strings["food"]  # type: ignore[assignment]
    food_label = food_map[med.foodInstruction]
    form_word = str(strings["capsule"] if med.pillShape == "capsule" else strings["tablet"])

    slot_parts: list[str] = []
    if med.schedule.morning.enabled:
        slot_parts.append(f"{strings['morning']}: {med.schedule.morning.pillCount} {form_word}")
    if med.schedule.afternoon.enabled:
        slot_parts.append(f"{strings['afternoon']}: {med.schedule.afternoon.pillCount} {form_word}")
    if med.schedule.night.enabled:
        slot_parts.append(f"{strings['night']}: {med.schedule.night.pillCount} {form_word}")

    slot_sentence = " · ".join(slot_parts) if slot_parts else str(strings["as_needed"])
    duration_text = (
        f"{strings['for_prefix']} {med.durationDays} {strings['days']}"
        if med.durationDays
        else ""
    )

    if language == "en":
        instruction_line = (
            f"{strings['take']} {slot_sentence} ({food_label})"
            f"{f' {duration_text}' if duration_text else ''}."
        )
        med_label = med.medicineName
    else:
        instruction_line = (
            f"{slot_sentence} — {food_label}"
            f"{f' ({duration_text})' if duration_text else ''} {strings['take']}."
        )
        lowered = med.medicineName.lower()
        matched_key = next((k for k in _MEDICINE_TRANSLITERATIONS if k in lowered), None)
        med_label = (
            _MEDICINE_TRANSLITERATIONS[matched_key].get(language, med.medicineName)
            if matched_key
            else med.medicineName
        )

    strength_prefix = f"{med_label} {med.strength}".strip()
    extra = f" {med.specialInstructions}" if (med.specialInstructions and language == "en") else ""
    if language == "ta":
        from backend.services.narration import prepare_tamil_medication_narration

        spoken_script = prepare_tamil_medication_narration(med)
    else:
        spoken_script = f"{strength_prefix}. {instruction_line}{extra}".strip()

    return LocalizedMedContent(
        instructionLine=instruction_line,
        foodLabel=food_label,
        spokenScript=spoken_script,
    )


class TranslationProvider(Protocol):
    """Interface for medication instruction localization providers."""

    provider_name: str

    async def translate_medication(
        self, med: MedicationItem, language: LanguageCode
    ) -> LocalizedMedContent: ...


class SarvamTranslationProvider:
    """Calls Sarvam AI Translate API via HTTPX. Never fabricates translations on failure."""

    provider_name = "sarvam"

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._client = client

    async def _translate_text(self, text: str, target_language: LanguageCode) -> str:
        if target_language == "en":
            return text

        endpoint = f"{self._settings.sarvam_base_url}/translate"
        payload = {
            "input": text,
            "source_language_code": "en-IN",
            "target_language_code": _SARVAM_LANG_CODES[target_language],
            "mode": "formal",
            "enable_preprocessing": True,
        }

        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=self._settings.ai_timeout_seconds)
        try:
            response = await client.post(
                endpoint,
                headers={
                    "Content-Type": "application/json",
                    "api-subscription-key": self._settings.sarvam_api_key,
                },
                json=payload,
            )
        except httpx.HTTPError as exc:
            logger.error("Sarvam translation transport error", extra={"error": str(exc)})
            raise ProviderUnavailableError(
                f"Translation provider (Sarvam) request failed: {exc}",
                provider=self.provider_name,
            ) from exc
        finally:
            if owns_client:
                await client.aclose()

        if response.status_code >= 400:
            logger.error(
                "Sarvam translation returned error HTTP status",
                extra={"status_code": response.status_code},
            )
            raise ProviderUnavailableError(
                f"Translation provider (Sarvam) returned HTTP {response.status_code}.",
                provider=self.provider_name,
            )

        try:
            data = response.json()
            translated = str(data["translated_text"]).strip()
            if not translated:
                raise ValueError("Empty translated_text")
            return translated
        except (KeyError, TypeError, ValueError) as exc:
            raise ProviderUnavailableError(
                "Translation provider (Sarvam) returned an invalid response payload.",
                provider=self.provider_name,
            ) from exc

    async def translate_medication(
        self, med: MedicationItem, language: LanguageCode
    ) -> LocalizedMedContent:
        if not self._settings.sarvam_api_key:
            raise ProviderUnavailableError(
                "Translation provider (Sarvam) is unavailable: SARVAM_API_KEY is not configured.",
                provider=self.provider_name,
            )

        english = build_deterministic_localized_content(med, "en")
        if language == "en":
            return english

        instruction_line = await self._translate_text(english.instructionLine, language)
        food_label = await self._translate_text(english.foodLabel, language)
        spoken_script = await self._translate_text(english.spokenScript, language)

        return LocalizedMedContent(
            instructionLine=instruction_line,
            foodLabel=food_label,
            spokenScript=spoken_script,
        )


class GeminiTranslationProvider:
    """Translates verified English medication guidance into Indian languages via Gemini."""

    provider_name = "gemini"

    _LANGUAGE_NAMES: dict[LanguageCode, str] = {
        "en": "English",
        "ta": "Tamil",
        "hi": "Hindi",
        "bn": "Bengali",
        "te": "Telugu",
    }

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._client = client

    async def translate_medication(
        self, med: MedicationItem, language: LanguageCode
    ) -> LocalizedMedContent:
        english = build_deterministic_localized_content(med, "en")
        if language == "en":
            return english
        if not self._settings.gemini_api_key:
            raise ProviderUnavailableError(
                "Translation provider (Gemini) is unavailable: GEMINI_API_KEY is not configured.",
                provider=self.provider_name,
            )

        target_name = self._LANGUAGE_NAMES[language]
        prompt = (
            f"Translate the following verified patient medication instructions from English into "
            f"simple, natural, patient-friendly {target_name} for a low-literacy patient. "
            "Preserve all numbers, dosages, and medicine strengths accurately. "
            "Return ONLY a JSON object with keys instructionLine, foodLabel, and spokenScript.\n\n"
            f"Medicine: {med.medicineName} {med.strength}\n"
            f"instructionLine: {english.instructionLine}\n"
            f"foodLabel: {english.foodLabel}\n"
            f"spokenScript: {english.spokenScript}"
        )
        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._settings.gemini_model}:generateContent"
        )
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=self._settings.ai_timeout_seconds)
        try:
            response = await client.post(
                endpoint,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": self._settings.gemini_api_key,
                },
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "temperature": 0.1,
                        "responseMimeType": "application/json",
                    },
                },
            )
        except httpx.HTTPError as exc:
            logger.error("Gemini translation transport error", extra={"error": str(exc)})
            raise ProviderUnavailableError(
                f"Translation provider (Gemini) request failed: {exc}",
                provider=self.provider_name,
            ) from exc
        finally:
            if owns_client:
                await client.aclose()

        if response.status_code >= 400:
            raise ProviderUnavailableError(
                f"Translation provider (Gemini) returned HTTP {response.status_code}.",
                provider=self.provider_name,
            )

        try:
            payload = response.json()
            text = str(payload["candidates"][0]["content"]["parts"][0]["text"]).strip()
            if text.startswith("```"):
                lines = text.splitlines()
                if lines and lines[0].startswith("```"):
                    lines = lines[1:]
                if lines and lines[-1].strip() == "```":
                    lines = lines[:-1]
                text = "\n".join(lines).strip()
            data = json.loads(text)
            return LocalizedMedContent(
                instructionLine=str(data["instructionLine"]).strip(),
                foodLabel=str(data["foodLabel"]).strip(),
                spokenScript=str(data["spokenScript"]).strip(),
            )
        except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise ProviderUnavailableError(
                "Translation provider (Gemini) returned an invalid translation payload.",
                provider=self.provider_name,
            ) from exc


class DeterministicTranslationProvider:
    """Offline clinical phrasebook translator used only for synthetic demo mode."""

    provider_name = "synthetic_demo"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def translate_medication(
        self, med: MedicationItem, language: LanguageCode
    ) -> LocalizedMedContent:
        if not self._settings.enable_synthetic_demo_data and language != "en":
            raise ProviderUnavailableError(
                "Translation provider is unavailable and synthetic localization is disabled.",
                provider=self.provider_name,
            )
        return build_deterministic_localized_content(med, language)


class TranslationService:
    """Enforces human verification before translating medication schedules."""

    def __init__(
        self,
        settings: Settings,
        *,
        sarvam_provider: TranslationProvider | None = None,
        gemini_provider: TranslationProvider | None = None,
        synthetic_provider: TranslationProvider | None = None,
    ) -> None:
        self._settings = settings
        self._sarvam = sarvam_provider or SarvamTranslationProvider(settings)
        self._gemini = gemini_provider or GeminiTranslationProvider(settings)
        self._synthetic = synthetic_provider or DeterministicTranslationProvider(settings)

    def _select_candidates(
        self, record: PrescriptionRecord, language: LanguageCode
    ) -> list[TranslationProvider]:
        mode = self._settings.translation_provider
        if mode == "sarvam":
            return [self._sarvam]
        if mode == "gemini":
            return [self._gemini]
        if mode == "synthetic_demo":
            return [self._synthetic]

        # mode == "auto":
        if language == "en":
            return [self._synthetic]

        candidates: list[TranslationProvider] = []
        if self._settings.sarvam_api_key:
            candidates.append(self._sarvam)
        if self._settings.gemini_api_key:
            candidates.append(self._gemini)
        if self._settings.enable_synthetic_demo_data or record.isDemo:
            candidates.append(self._synthetic)
        if not candidates:
            candidates.append(self._sarvam)
        return candidates

    async def translate_prescription(
        self,
        record: PrescriptionRecord,
        language: LanguageCode,
    ) -> list[MedicationItem]:
        if not is_prescription_approved(record):
            raise VerificationRequiredError(
                'Only verified prescriptions (verified=true, status="verified") '
                "can be translated into a patient plan."
            )

        candidates = self._select_candidates(record, language)
        translated_meds: list[MedicationItem] = []
        used_provider_name = candidates[0].provider_name

        for med in record.medications:
            existing = med.localized.get(language)
            if existing is not None:
                translated_meds.append(med.model_copy(deep=True))
                continue

            localized_entry: LocalizedMedContent | None = None
            for idx, provider in enumerate(candidates):
                try:
                    localized_entry = await provider.translate_medication(med, language)
                    used_provider_name = provider.provider_name
                    break
                except ProviderUnavailableError as exc:
                    if idx == len(candidates) - 1:
                        raise
                    logger.warning(
                        "Translation provider unavailable in auto mode; trying next fallback",
                        extra={"failed_provider": provider.provider_name, "error": exc.message},
                    )

            assert localized_entry is not None
            updated_localized = dict(med.localized)
            updated_localized[language] = localized_entry
            translated_meds.append(
                med.model_copy(deep=True, update={"localized": updated_localized})
            )

        logger.info(
            "Translated verified prescription",
            extra={
                "prescription_id": record.id,
                "language": language,
                "provider": used_provider_name,
                "medication_count": len(translated_meds),
            },
        )
        return translated_meds
