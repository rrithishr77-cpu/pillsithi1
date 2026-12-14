import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Languages,
  Loader2,
  Lock,
  ShieldAlert,
} from 'lucide-react';
import { Button } from '@/src/components/ui/button';
import { Card, CardContent } from '@/src/components/ui/card';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/src/components/ui/select';
import { VerificationBadge } from '@/src/components/shared/VerificationBadge';
import { AudioPlayerButton } from '@/src/components/shared/AudioPlayerButton';
import {
  DurationCalendarStrip,
  FoodTimingPictogram,
  TimeOfDayPictogram,
} from '@/src/components/shared/MedicationPictograms';
import {
  PATIENT_PLAN_TRANSLATIONS,
  SUPPORTED_LANGUAGES,
  getLocalizedMedicationContent,
} from '@/src/data/translations';
import { usePrescriptions } from '@/src/context/PrescriptionContext';
import {
  fetchPatientMedicationPlan,
  generateAudio,
  translatePrescription,
} from '@/src/services/api';
import { DEMO_CONFIG } from '@/src/config/demoConfig';
import { parseApiError } from '@/src/lib/validation';
import {
  LanguageCode,
  PrescriptionRecord,
  isPrescriptionApproved,
} from '@/src/types/prescription';

export function PatientPlanPage() {
  const { id } = useParams<{ id?: string }>();
  const navigate = useNavigate();
  const {
    prescriptions,
    activePrescriptionId,
    addOrUpdatePrescription,
    updateLanguagePreference,
  } = usePrescriptions();

  const defaultVerified =
    prescriptions.find((p) => isPrescriptionApproved(p)) || prescriptions[0];
  const contextRecord =
    (id
      ? prescriptions.find((p) => p.id === id)
      : prescriptions.find((p) => p.id === activePrescriptionId)) ||
    defaultVerified;

  const [record, setRecord] = useState<PrescriptionRecord | undefined>(
    contextRecord
  );
  const [selectedLang, setSelectedLang] = useState<LanguageCode>(
    contextRecord?.preferredLanguage || 'ta'
  );
  const [isLoadingPlan, setIsLoadingPlan] = useState(false);
  const [isTranslating, setIsTranslating] = useState(false);
  const [apiError, setApiError] = useState<string | null>(null);

  useEffect(() => {
    setRecord(contextRecord);
    if (contextRecord) {
      setSelectedLang(contextRecord.preferredLanguage);
    }
  }, [contextRecord]);

  useEffect(() => {
    const targetId = id || contextRecord?.id;
    if (!targetId) return;

    if (!DEMO_CONFIG.isExplicitDemoEnabled) {
      let cancelled = false;
      setIsLoadingPlan(true);
      setApiError(null);

      fetchPatientMedicationPlan(targetId)
        .then((planRecord) => {
          if (cancelled) return;
          setRecord(planRecord);
          setSelectedLang(planRecord.preferredLanguage);
          addOrUpdatePrescription(planRecord);
        })
        .catch((err) => {
          if (cancelled) return;
          setApiError(parseApiError(err).message);
        })
        .finally(() => {
          if (!cancelled) setIsLoadingPlan(false);
        });

      return () => {
        cancelled = true;
      };
    }
  }, [id]);

  if (isLoadingPlan) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16 flex flex-col items-center gap-3 text-center">
        <Loader2 className="h-8 w-8 animate-spin text-[#0D7377]" aria-hidden="true" />
        <p className="text-base font-medium text-[#0F2744]">
          Loading verified medication plan...
        </p>
      </div>
    );
  }

  if (apiError && !DEMO_CONFIG.isExplicitDemoEnabled) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
        <Card className="border-[#FECACA] bg-[#FEF2F2]">
          <CardContent className="p-8 space-y-4">
            <div className="flex items-start gap-3">
              <AlertCircle
                className="mt-0.5 h-6 w-6 shrink-0 text-[#B91C1C]"
                aria-hidden="true"
              />
              <div className="space-y-1">
                <h1 className="font-display text-xl font-bold text-[#B91C1C]">
                  Medication Plan Unavailable
                </h1>
                <p className="text-sm text-[#0F2744]">{apiError}</p>
              </div>
            </div>
            <div className="flex flex-wrap gap-3">
              {id && (
                <Button
                  variant="default"
                  onClick={() => navigate(`/verify/${id}`)}
                >
                  Open Verification Dashboard
                </Button>
              )}
              <Button variant="outline" onClick={() => navigate('/caregiver')}>
                Back to Caregiver Directory
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (!record) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16 text-center">
        <h1 className="font-display text-2xl font-bold text-[#0F2744]">
          No Medication Plan Available
        </h1>
        <p className="mt-2 text-base text-[#475569]">
          Upload and verify a prescription first to generate a visual plan.
        </p>
        <Button
          variant="teal"
          size="lg"
          className="mt-6"
          onClick={() => navigate('/upload')}
        >
          Upload Prescription
        </Button>
      </div>
    );
  }

  const activeLanguage = record.preferredLanguage || selectedLang;
  const strings = PATIENT_PLAN_TRANSLATIONS[activeLanguage];

  const handleLanguageChange = async (lang: LanguageCode) => {
    setApiError(null);
    setSelectedLang(lang);
    updateLanguagePreference(record.id, lang);

    if (!isPrescriptionApproved(record)) return;

    setIsTranslating(true);
    try {
      const translated = await translatePrescription(record.id, lang, record);
      const updatedRecord: PrescriptionRecord = {
        ...record,
        preferredLanguage: lang,
        medications: translated.medications,
      };
      setRecord(updatedRecord);
      addOrUpdatePrescription(updatedRecord);
    } catch (err) {
      setApiError(parseApiError(err).message);
    } finally {
      setIsTranslating(false);
    }
  };

  // STRICT SAFETY GATE: Unverified instructions must NEVER be presented unless verified === true && status === 'verified'
  if (!isPrescriptionApproved(record)) {
    const verifiedRecords = prescriptions.filter((p) =>
      isPrescriptionApproved(p)
    );

    return (
      <div className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
        <Card className="border-[#FDE68A] bg-white">
          <CardContent className="p-8 space-y-6">
            <div className="flex items-start gap-4">
              <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-[#FFFBEB] text-[#B45309] border border-[#FDE68A]">
                <Lock className="h-6 w-6" aria-hidden="true" />
              </div>
              <div className="space-y-2">
                <VerificationBadge status={record.status} />
                <h1 className="font-display text-2xl font-bold text-[#0F2744]">
                  Medication Plan Locked Until Human Verification
                </h1>
                <p className="text-base leading-relaxed text-[#475569]">
                  The prescription for{' '}
                  <strong className="text-[#0F2744]">{record.patientName}</strong>{' '}
                  has <span className="font-mono-tabular">verified=false</span>{' '}
                  and status{' '}
                  <span className="font-mono-tabular">&ldquo;{record.status}&rdquo;</span>.
                  For patient safety, PillSathi never presents unverified
                  extractions as an approved medication plan.
                </p>
              </div>
            </div>

            <div className="rounded-xl border border-[#E2DDD3] bg-[#FAF9F6] p-4 flex items-start gap-3 text-sm text-[#475569]">
              <ShieldAlert
                className="mt-0.5 h-5 w-5 shrink-0 text-[#B45309]"
                aria-hidden="true"
              />
              <span>
                Compare extracted dosages, timing, and food rules against the
                original prescription image and confirm verification to unlock
                this plan.
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <Button
                variant="default"
                size="lg"
                onClick={() => navigate(`/verify/${record.id}`)}
              >
                Review &amp; Verify Now
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>

              {verifiedRecords[0] && (
                <Button
                  variant="outline"
                  size="lg"
                  onClick={() => navigate(`/plan/${verifiedRecords[0].id}`)}
                >
                  View Verified Sample ({verifiedRecords[0].patientName})
                </Button>
              )}
            </div>
          </CardContent>
        </Card>
      </div>
    );
  }

  const fullPlanAudioScript = record.medications
    .map(
      (med, idx) =>
        `${idx + 1}. ${getLocalizedMedicationContent(med, activeLanguage).spokenScript}`
    )
    .join(' ');

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8">
      {/* Accessible High-Contrast Patient Header */}
      <div className="mb-8 rounded-2xl border-2 border-[#0F2744]/15 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-2">
            <div className="inline-flex items-center gap-2 rounded-md border border-[#BBF7D0] bg-[#ECFDF5] px-3 py-1 text-sm font-bold text-[#15803D]">
              <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{strings.verifiedSeal}</span>
            </div>
            <h1 className="font-display text-2xl font-bold tracking-tight text-[#0F2744] sm:text-3xl">
              {strings.pageHeading}
            </h1>
            <p className="text-base font-medium text-[#475569]">
              {record.patientName} · {record.verifiedBy}
            </p>
          </div>

          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <div className="min-w-[210px]">
              <label htmlFor="patient-plan-lang" className="sr-only">
                Language Selector
              </label>
              <Select
                value={activeLanguage}
                disabled={isTranslating}
                onValueChange={(val) =>
                  handleLanguageChange(val as LanguageCode)
                }
              >
                <SelectTrigger
                  id="patient-plan-lang"
                  className="min-h-[48px] text-base font-semibold border-2 border-[#0F2744]/25"
                >
                  <div className="flex items-center gap-2">
                    {isTranslating ? (
                      <Loader2 className="h-5 w-5 animate-spin text-[#0D7377]" aria-hidden="true" />
                    ) : (
                      <Languages
                        className="h-5 w-5 text-[#0D7377]"
                        aria-hidden="true"
                      />
                    )}
                    <SelectValue />
                  </div>
                </SelectTrigger>
                <SelectContent>
                  {SUPPORTED_LANGUAGES.map((lang) => (
                    <SelectItem
                      key={lang.code}
                      value={lang.code}
                      className="text-base py-3"
                    >
                      {lang.nativeName} ({lang.name})
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>
        </div>

        {apiError && (
          <div
            role="alert"
            className="mt-4 flex items-start gap-2 rounded-lg border border-[#FECACA] bg-[#FEF2F2] p-3 text-sm text-[#B91C1C]"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{apiError}</span>
          </div>
        )}

        {/* Play Full Medication Plan Audio Button */}
        <div className="mt-6 border-t border-[#E2DDD3] pt-5">
          <AudioPlayerButton
            textToSpeak={fullPlanAudioScript}
            language={activeLanguage}
            playLabel={strings.playAllAudio}
            stopLabel={strings.stopAudio}
            playingLabel={strings.playingAudio}
            onRequestAudio={() =>
              generateAudio(
                record.id,
                { language: activeLanguage, text: fullPlanAudioScript },
                record
              )
            }
            size="xl"
            variant="default"
          />
        </div>
      </div>

      {/* Simple High-Contrast Medicine Cards */}
      <div className="space-y-6">
        {record.medications.map((med, idx) => {
          const localized = getLocalizedMedicationContent(med, activeLanguage);

          return (
            <Card
              key={med.id}
              className="overflow-hidden border-2 border-[#D5CFC2] bg-white"
            >
              <CardContent className="p-6 sm:p-8 space-y-6">
                {/* Medicine Title & Strength */}
                <div className="flex flex-col gap-3 border-b border-[#E2DDD3] pb-5 sm:flex-row sm:items-center sm:justify-between">
                  <div className="space-y-1">
                    <p className="font-mono-tabular text-sm font-bold text-[#0D7377]">
                      {String(idx + 1).padStart(2, '0')}
                    </p>
                    <h2 className="font-display text-2xl font-bold text-[#0F2744] sm:text-3xl">
                      {med.medicineName}{' '}
                      <span className="font-mono-tabular text-[#0D7377]">
                        {med.strength}
                      </span>
                    </h2>
                  </div>

                  <div className="w-full sm:w-56">
                    <AudioPlayerButton
                      textToSpeak={localized.spokenScript}
                      language={activeLanguage}
                      playLabel={strings.playAudio}
                      stopLabel={strings.stopAudio}
                      playingLabel={strings.playingAudio}
                      onRequestAudio={() =>
                        generateAudio(
                          record.id,
                          {
                            language: activeLanguage,
                            medicationId: med.id,
                            text: localized.spokenScript,
                          },
                          record
                        )
                      }
                      size="lg"
                      variant="teal"
                      showTranscriptOnPlay={false}
                    />
                  </div>
                </div>

                {/* Short Plain Instruction in Patient Language */}
                <p className="text-lg font-semibold leading-relaxed text-[#0F2744] sm:text-xl">
                  {localized.instructionLine}
                </p>

                {/* 3 Large Time-of-Day Pictograms */}
                <div className="grid grid-cols-3 gap-3 sm:gap-4">
                  <TimeOfDayPictogram
                    slot="morning"
                    active={med.schedule.morning.enabled}
                    label={strings.morning}
                    pillCount={med.schedule.morning.pillCount}
                    pillShape={med.pillShape}
                  />
                  <TimeOfDayPictogram
                    slot="afternoon"
                    active={med.schedule.afternoon.enabled}
                    label={strings.afternoon}
                    pillCount={med.schedule.afternoon.pillCount}
                    pillShape={med.pillShape}
                  />
                  <TimeOfDayPictogram
                    slot="night"
                    active={med.schedule.night.enabled}
                    label={strings.night}
                    pillCount={med.schedule.night.pillCount}
                    pillShape={med.pillShape}
                  />
                </div>

                {/* Food Timing & Duration Calendar */}
                <div className="grid gap-4 md:grid-cols-2">
                  <FoodTimingPictogram
                    instruction={med.foodInstruction}
                    label={localized.foodLabel}
                  />
                  <DurationCalendarStrip
                    durationDays={med.durationDays}
                    daysWord={strings.daysWord}
                    unclearText={strings.durationUnclear}
                    title={strings.dailyScheduleTitle}
                  />
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
