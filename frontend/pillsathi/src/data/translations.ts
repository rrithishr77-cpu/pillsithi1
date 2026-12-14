import {
  FoodInstruction,
  LanguageCode,
  LanguageOption,
  LocalizedMedContent,
  MedicationItem,
} from '@/src/types/prescription';

export const SUPPORTED_LANGUAGES: LanguageOption[] = [
  {
    code: 'ta',
    name: 'Tamil',
    nativeName: 'தமிழ்',
    bcp47: 'ta-IN',
    samplePhrase: 'காலை உணவுக்குப் பிறகு 1 மாத்திரை',
    regionLabel: 'Tamil Nadu & Puducherry',
  },
  {
    code: 'hi',
    name: 'Hindi',
    nativeName: 'हिन्दी',
    bcp47: 'hi-IN',
    samplePhrase: 'सुबह नाश्ते के बाद 1 गोली',
    regionLabel: 'North & Central India',
  },
  {
    code: 'bn',
    name: 'Bengali',
    nativeName: 'বাংলা',
    bcp47: 'bn-IN',
    samplePhrase: 'সকালে খাবারের পরে ১টি ট্যাবলেট',
    regionLabel: 'West Bengal & Tripura',
  },
  {
    code: 'te',
    name: 'Telugu',
    nativeName: 'తెలుగు',
    bcp47: 'te-IN',
    samplePhrase: 'ఉదయం భోజనం తర్వాత 1 మాత్ర',
    regionLabel: 'Andhra Pradesh & Telangana',
  },
  {
    code: 'en',
    name: 'English',
    nativeName: 'English',
    bcp47: 'en-IN',
    samplePhrase: 'Take 1 tablet after morning meal',
    regionLabel: 'Universal Clinical Plain English',
  },
];

export interface PatientPlanStrings {
  pageHeading: string;
  verifiedSeal: string;
  morning: string;
  afternoon: string;
  night: string;
  playAudio: string;
  stopAudio: string;
  playingAudio: string;
  playAllAudio: string;
  tabletWord: string;
  capsuleWord: string;
  daysWord: string;
  dailyScheduleTitle: string;
  durationUnclear: string;
  takeVerb: string;
  forDaysPrefix: string;
  asNeededPhrase: string;
  foodLabels: Record<FoodInstruction, string>;
}

export const PATIENT_PLAN_TRANSLATIONS: Record<LanguageCode, PatientPlanStrings> = {
  en: {
    pageHeading: 'Your Daily Medicine Plan',
    verifiedSeal: 'Verified by clinician',
    morning: 'Morning',
    afternoon: 'Afternoon',
    night: 'Night',
    playAudio: 'Listen',
    stopAudio: 'Stop',
    playingAudio: 'Speaking...',
    playAllAudio: 'Listen to Full Plan',
    tabletWord: 'tablet',
    capsuleWord: 'capsule',
    daysWord: 'days',
    dailyScheduleTitle: 'Days of Treatment',
    durationUnclear: 'Ask pharmacist',
    takeVerb: 'Take',
    forDaysPrefix: 'for',
    asNeededPhrase: 'Take only when needed',
    foodLabels: {
      before_food: 'Before food',
      after_food: 'After food',
      with_food: 'With food',
      empty_stomach: 'Empty stomach',
      any_time: 'With or without food',
      unspecified: 'Check food timing',
    },
  },
  ta: {
    pageHeading: 'உங்கள் தினசரி மருந்து அட்டவணை',
    verifiedSeal: 'மருத்துவரால் சரிபார்க்கப்பட்டது',
    morning: 'காலை',
    afternoon: 'மதியம்',
    night: 'இரவு',
    playAudio: 'கேளுங்கள்',
    stopAudio: 'நிறுத்து',
    playingAudio: 'ஒலிக்கிறது...',
    playAllAudio: 'முழு அட்டவணையைக் கேளுங்கள்',
    tabletWord: 'மாத்திரை',
    capsuleWord: 'கேப்சூல்',
    daysWord: 'நாட்கள்',
    dailyScheduleTitle: 'மருந்து எடுக்கும் நாட்கள்',
    durationUnclear: 'மருந்தாளரிடம் கேட்கவும்',
    takeVerb: 'எடுத்துக்கொள்ளவும்',
    forDaysPrefix: 'மொத்தம்',
    asNeededPhrase: 'தேவைப்படும்போது மட்டும் எடுத்துக்கொள்ளவும்',
    foodLabels: {
      before_food: 'உணவுக்கு முன்',
      after_food: 'உணவுக்குப் பின்',
      with_food: 'உணவுடன்',
      empty_stomach: 'வெறும் வயிற்றில்',
      any_time: 'எப்போது வேண்டுமானாலும்',
      unspecified: 'உணவு நேரத்தைக் கேட்கவும்',
    },
  },
  hi: {
    pageHeading: 'आपकी दैनिक दवा योजना',
    verifiedSeal: 'चिकित्सक द्वारा सत्यापित',
    morning: 'सुबह',
    afternoon: 'दोपहर',
    night: 'रात',
    playAudio: 'सुनें',
    stopAudio: 'रोकें',
    playingAudio: 'बोल रहा है...',
    playAllAudio: 'पूरी योजना सुनें',
    tabletWord: 'गोली',
    capsuleWord: 'कैप्सूल',
    daysWord: 'दिन',
    dailyScheduleTitle: 'दवा के दिन',
    durationUnclear: 'फार्मासिस्ट से पूछें',
    takeVerb: 'लें',
    forDaysPrefix: 'कुल',
    asNeededPhrase: 'केवल आवश्यकता पड़ने पर लें',
    foodLabels: {
      before_food: 'खाने से पहले',
      after_food: 'खाने के बाद',
      with_food: 'खाने के साथ',
      empty_stomach: 'खाली पेट',
      any_time: 'खाने से पहले या बाद में',
      unspecified: 'खाने का समय पूछें',
    },
  },
  bn: {
    pageHeading: 'আপনার দৈনিক ওষুধের তালিকা',
    verifiedSeal: 'চিকিৎসক দ্বারা যাচাইকৃত',
    morning: 'সকাল',
    afternoon: 'দুপুর',
    night: 'রাত',
    playAudio: 'শুনুন',
    stopAudio: 'থামান',
    playingAudio: 'শোনানো হচ্ছে...',
    playAllAudio: 'সম্পূর্ণ তালিকা শুনুন',
    tabletWord: 'ট্যাবলেট',
    capsuleWord: 'ক্যাপসুল',
    daysWord: 'দিন',
    dailyScheduleTitle: 'ওষুধ খাওয়ার দিন',
    durationUnclear: 'ফার্মাসিস্টকে জিজ্ঞাসা করুন',
    takeVerb: 'খাবেন',
    forDaysPrefix: 'মোট',
    asNeededPhrase: 'প্রয়োজন হলে তবেই খাবেন',
    foodLabels: {
      before_food: 'খাবারের আগে',
      after_food: 'খাবারের পরে',
      with_food: 'খাবারের সাথে',
      empty_stomach: 'খালি পেটে',
      any_time: 'যেকোনো সময়',
      unspecified: 'খাবারের সময় যাচাই করুন',
    },
  },
  te: {
    pageHeading: 'మీ రోజువారీ మందుల ప్రణాళిక',
    verifiedSeal: 'వైద్యులచే ధృవీకరించబడింది',
    morning: 'ఉదయం',
    afternoon: 'మధ్యాహ్నం',
    night: 'రాత్రి',
    playAudio: 'వినండి',
    stopAudio: 'ఆపండి',
    playingAudio: 'వినిపిస్తోంది...',
    playAllAudio: 'పూర్తి ప్రణాళిక వినండి',
    tabletWord: 'మాత్ర',
    capsuleWord: 'క్యాప్సూల్',
    daysWord: 'రోజులు',
    dailyScheduleTitle: 'మందులు వాడాల్సిన రోజులు',
    durationUnclear: 'ఫార్మసిస్ట్‌ను అడగండి',
    takeVerb: 'వేసుకోండి',
    forDaysPrefix: 'మొత్తం',
    asNeededPhrase: 'అవసరమైనప్పుడు మాత్రమే వేసుకోండి',
    foodLabels: {
      before_food: 'భోజనానికి ముందు',
      after_food: 'భోజనం తర్వాత',
      with_food: 'భోజనంతో పాటు',
      empty_stomach: 'ఖాళీ కడుపుతో',
      any_time: 'ఎప్పుడైనా',
      unspecified: 'భోజన సమయం అడగండి',
    },
  },
};

const MEDICINE_TRANSLITERATIONS: Record<
  string,
  Partial<Record<LanguageCode, string>>
> = {
  metformin: {
    ta: 'மெட்ஃபார்மின்',
    hi: 'मेटफॉर्मिन',
    bn: 'মেটফরমিন',
    te: 'మెట్‌ఫార్మిన్',
  },
  amlodipine: {
    ta: 'அம்லோடிபைன்',
    hi: 'एम्लोडिपाइन',
    bn: 'অ্যামলোডিপাইন',
    te: 'ఆమ్లోడిపైన్',
  },
  pantoprazole: {
    ta: 'பான்டோபிரசோல்',
    hi: 'पैंटोप्राजोल',
    bn: 'প্যান্টোপ্রাজল',
    te: 'పాంటోప్రజోల్',
  },
  amoxicillin: {
    ta: 'அமாக்சிசிலின்',
    hi: 'एमोक्सिसिलिन',
    bn: 'অ্যামোক্সিসিলিন',
    te: 'అమోక్సిసిలిన్',
  },
  paracetamol: {
    ta: 'பாராசிட்டமால்',
    hi: 'पैरासिटामोल',
    bn: 'প্যারাসিটামল',
    te: 'పారాసెటమాల్',
  },
  atorvastatin: {
    ta: 'அடோர்வாஸ்டாடின்',
    hi: 'एटोरवास्टेटिन',
    bn: 'অ্যাটোরভাস্ট্যাটিন',
    te: 'అటోర్వాస్టాటిన్',
  },
  aspirin: {
    ta: 'ஆஸ்பிரின்',
    hi: 'एस्पिरिन',
    bn: 'অ্যাসপিরিন',
    te: 'ఆస్పిరిన్',
  },
  glimepiride: {
    ta: 'கிளிமெபிரைடு',
    hi: 'ग्लिमेपिराइड',
    bn: 'গ্লিমেপিরাইড',
    te: 'గ్లిమెపిరైడ్',
  },
};

function getLocalizedMedicineName(
  medicineName: string,
  language: LanguageCode
): string {
  if (language === 'en') return medicineName;
  const normalized = medicineName.toLowerCase();
  const matchedKey = Object.keys(MEDICINE_TRANSLITERATIONS).find((key) =>
    normalized.includes(key)
  );
  return (
    (matchedKey && MEDICINE_TRANSLITERATIONS[matchedKey]?.[language]) ||
    medicineName
  );
}

/**
 * Generates localized patient instructions and spoken scripts dynamically from
 * the current (potentially edited) medication schedule, food instruction, and duration,
 * or uses curated localized mock copy when the prescription has not been altered.
 */
export function getLocalizedMedicationContent(
  med: MedicationItem,
  language: LanguageCode
): LocalizedMedContent {
  const existing = med.localized?.[language];
  if (existing) {
    return existing;
  }

  const t = PATIENT_PLAN_TRANSLATIONS[language];
  const formWord = med.pillShape === 'capsule' ? t.capsuleWord : t.tabletWord;
  const foodLabel = t.foodLabels[med.foodInstruction];
  const medLabel = getLocalizedMedicineName(med.medicineName, language);

  const slotParts: string[] = [];
  if (med.schedule.morning.enabled) {
    slotParts.push(`${t.morning}: ${med.schedule.morning.pillCount} ${formWord}`);
  }
  if (med.schedule.afternoon.enabled) {
    slotParts.push(
      `${t.afternoon}: ${med.schedule.afternoon.pillCount} ${formWord}`
    );
  }
  if (med.schedule.night.enabled) {
    slotParts.push(`${t.night}: ${med.schedule.night.pillCount} ${formWord}`);
  }

  const slotSentence =
    slotParts.length > 0 ? slotParts.join(' · ') : t.asNeededPhrase;

  const durationText = med.durationDays
    ? `${t.forDaysPrefix} ${med.durationDays} ${t.daysWord}`
    : '';

  const instructionLine =
    language === 'en'
      ? `${t.takeVerb} ${slotSentence} (${foodLabel})${
          durationText ? ` ${durationText}` : ''
        }.`
      : `${slotSentence} — ${foodLabel}${
          durationText ? ` (${durationText})` : ''
        } ${t.takeVerb}.`;

  const spokenScript = `${medLabel} ${med.strength}. ${instructionLine} ${
    med.specialInstructions && language === 'en' ? med.specialInstructions : ''
  }`.trim();

  return {
    instructionLine,
    foodLabel,
    spokenScript,
  };
}

export function getLanguageOption(code: LanguageCode): LanguageOption {
  return (
    SUPPORTED_LANGUAGES.find((lang) => lang.code === code) ||
    SUPPORTED_LANGUAGES[4]
  );
}
