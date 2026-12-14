import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  RotateCcw,
  ShieldCheck,
  Volume2,
} from 'lucide-react';
import { Button } from '@/src/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/src/components/ui/card';
import { Checkbox } from '@/src/components/ui/checkbox';
import { VerificationBadge } from '@/src/components/shared/VerificationBadge';
import { SafeImage } from '@/src/components/shared/SafeImage';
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
import { DEMO_SYNTHETIC_PRESCRIPTION } from '@/src/data/mockPrescriptions';
import { buildSpokenSentence, verifyPrescription } from '@/src/services/api';
import { parseApiError } from '@/src/lib/validation';
import {
  LanguageCode,
  PrescriptionRecord,
  isPrescriptionApproved,
} from '@/src/types/prescription';
import { cn } from '@/src/lib/utils';

type DemoStep = 1 | 2 | 3 | 4;

export function DemoModePage() {
  const navigate = useNavigate();
  const {
    prescriptions,
    addOrUpdatePrescription,
    resetDemoPrescription,
    isDemoMode,
  } = usePrescriptions();

  const [localDemoRecord, setLocalDemoRecord] = useState<PrescriptionRecord>(() =>
    structuredClone(DEMO_SYNTHETIC_PRESCRIPTION)
  );

  const demoRecord =
    (isDemoMode
      ? prescriptions.find((p) => p.id === 'rx-demo-tamil')
      : undefined) || localDemoRecord;

  const isDemoVerified = isPrescriptionApproved(demoRecord);

  const [step, setStep] = useState<DemoStep>(isDemoVerified ? 4 : 1);
  const [confirmChecked, setConfirmChecked] = useState(isDemoVerified);
  const [demoLanguage, setDemoLanguage] = useState<LanguageCode>('ta');
  const [isVerifying, setIsVerifying] = useState(false);
  const [demoError, setDemoError] = useState<string | null>(null);

  const activeStrings = PATIENT_PLAN_TRANSLATIONS[demoLanguage];

  const handleVerifyDemo = async () => {
    if (!confirmChecked) return;
    setDemoError(null);
    setIsVerifying(true);
    try {
      const verified = await verifyPrescription(
        demoRecord.id,
        {
          medications: demoRecord.medications,
          verifiedBy: 'Dr. Anitha Subramanian, PharmD',
          reviewerNotes:
            'Demo verification completed: confirmed bid = morning + night with food, Amlodipine after breakfast.',
          confirmed: confirmChecked,
        },
        demoRecord,
        { forceDemo: true }
      );
      setLocalDemoRecord(verified);
      if (isDemoMode) {
        addOrUpdatePrescription(verified);
      }
      setStep(4);
    } catch (err) {
      setDemoError(parseApiError(err).message);
    } finally {
      setIsVerifying(false);
    }
  };

  const handleResetDemo = () => {
    const fresh = structuredClone(DEMO_SYNTHETIC_PRESCRIPTION);
    setLocalDemoRecord(fresh);
    if (isDemoMode) {
      resetDemoPrescription();
    }
    setConfirmChecked(false);
    setStep(1);
  };

  const stepsMeta: { num: DemoStep; title: string }[] = [
    { num: 1, title: '01. Synthetic Rx' },
    { num: 2, title: '02. Draft Extraction' },
    { num: 3, title: '03. Clinician Verify' },
    { num: 4, title: '04. Tamil Visual & Audio' },
  ];

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      {/* Header */}
      <div className="mb-8 flex flex-col gap-4 border-b border-[#E2DDD3] pb-6 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1.5">
          <p className="text-sm font-semibold text-[#0D7377]">
            Interactive Walkthrough · Synthetic Sample Data
          </p>
          <h1 className="font-display text-3xl font-bold tracking-tight text-[#0F2744]">
            PillSathi End-to-End Demo Mode
          </h1>
          <p className="max-w-2xl text-sm text-[#475569]">
            Walk through how PillSathi transforms a synthetic handwritten clinic
            prescription into a verified Tamil visual and spoken medication plan.
          </p>
        </div>

        <Button variant="outline" size="sm" onClick={handleResetDemo}>
          <RotateCcw className="h-4 w-4" aria-hidden="true" />
          Reset Demo
        </Button>
      </div>

      {/* Stepper Bar */}
      <div
        role="tablist"
        aria-label="Demo workflow steps"
        className="mb-8 grid gap-2 sm:grid-cols-4"
      >
        {stepsMeta.map((item) => {
          const isLockedStep4 = item.num === 4 && !isDemoVerified;
          const isActive = step === item.num;

          return (
            <button
              key={item.num}
              type="button"
              role="tab"
              aria-selected={isActive}
              disabled={isLockedStep4}
              onClick={() => setStep(item.num)}
              className={cn(
                'flex items-center justify-between rounded-xl border px-4 py-3 text-left text-sm font-semibold transition-colors cursor-pointer disabled:cursor-not-allowed disabled:opacity-50',
                isActive
                  ? 'border-[#0F2744] bg-[#0F2744] text-white'
                  : 'border-[#E2DDD3] bg-white text-[#0F2744] hover:bg-[#F2EFE9]'
              )}
            >
              <span>{item.title}</span>
              {item.num === 4 && isDemoVerified && (
                <CheckCircle2
                  className={cn(
                    'h-4 w-4 shrink-0',
                    isActive ? 'text-[#86EFAC]' : 'text-[#15803D]'
                  )}
                  aria-hidden="true"
                />
              )}
            </button>
          );
        })}
      </div>

      {/* Step 1: Synthetic Sample Prescription */}
      {step === 1 && (
        <div className="grid gap-8 lg:grid-cols-12 items-start">
          <div className="lg:col-span-5">
            <Card>
              <CardHeader>
                <CardTitle>Synthetic Clinic Prescription</CardTitle>
                <CardDescription>
                  Oakwood Medical Clinic · 3 prescribed chronic medications
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="overflow-hidden rounded-xl border border-[#E2DDD3] bg-[#F2EFE9]">
                  <SafeImage
                    src={demoRecord.imageUrl}
                    alt="Synthetic handwritten clinic prescription sample"
                    className="w-full object-contain"
                  />
                </div>
              </CardContent>
            </Card>
          </div>

          <div className="lg:col-span-7 space-y-6">
            <Card>
              <CardHeader>
                <CardTitle>Patient Context</CardTitle>
                <CardDescription>
                  Preloaded synthetic profile demonstrating low-literacy
                  accessibility in Tamil.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-2 rounded-xl border border-[#E2DDD3] bg-[#FAF9F6] p-4 text-sm">
                  <div>
                    <p className="text-xs text-[#64748B]">Patient Name</p>
                    <p className="font-semibold text-[#0F2744]">
                      {demoRecord.patientName}
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-[#64748B]">Preferred Language</p>
                    <p className="font-semibold text-[#0F2744]">
                      தமிழ் (Tamil)
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-[#64748B]">Prescriber</p>
                    <p className="font-semibold text-[#0F2744]">
                      {demoRecord.prescribedBy}
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-[#64748B]">Current Status</p>
                    <div className="mt-0.5">
                      <VerificationBadge status={demoRecord.status} />
                    </div>
                  </div>
                </div>

                <p className="text-sm leading-relaxed text-[#475569]">
                  The raw prescription uses Latin medical shorthand like{' '}
                  <span className="font-mono-tabular font-semibold text-[#0F2744]">
                    1 tab PO bid with food
                  </span>{' '}
                  and{' '}
                  <span className="font-mono-tabular font-semibold text-[#0F2744]">
                    1 tab PO daily am
                  </span>
                  . Let&apos;s inspect the extracted fields next.
                </p>

                <Button
                  variant="teal"
                  size="lg"
                  onClick={() => setStep(2)}
                >
                  Inspect Preloaded Extraction
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Button>
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {/* Step 2: Preloaded Sample Extraction & Uncertainty */}
      {step === 2 && (
        <div className="space-y-6">
          <div className="flex flex-col justify-between gap-4 rounded-xl border border-[#FDE68A] bg-[#FFFBEB] p-5 sm:flex-row sm:items-center">
            <div className="flex items-start gap-3">
              <AlertTriangle
                className="mt-0.5 h-5 w-5 shrink-0 text-[#B45309]"
                aria-hidden="true"
              />
              <div className="space-y-1 text-sm">
                <p className="font-semibold text-[#B45309]">
                  Draft Extraction Only — Unverified Instructions Cannot Be
                  Published
                </p>
                <p className="text-[#475569]">
                  Notice how PillSathi highlights low-confidence abbreviations
                  instead of hiding uncertainty. Clinician verification is
                  required before generating the Tamil patient plan.
                </p>
              </div>
            </div>
            <VerificationBadge status={demoRecord.status} />
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            {demoRecord.medications.map((med) => {
              const uncertainEntries = Object.entries(med.uncertainty).filter(
                ([, val]) => val && val.level !== 'high'
              );
              return (
                <Card key={med.id}>
                  <CardHeader className="border-b border-[#E2DDD3] pb-4">
                    <CardTitle className="text-lg">
                      {med.medicineName} {med.strength}
                    </CardTitle>
                    <CardDescription>
                      {med.dosage} · {med.frequency}
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-3 pt-4 text-sm">
                    <div className="space-y-1.5">
                      <p>
                        <span className="text-[#64748B]">Timing:</span>{' '}
                        <strong className="text-[#0F2744]">{med.timing}</strong>
                      </p>
                      <p>
                        <span className="text-[#64748B]">Food Rule:</span>{' '}
                        <strong className="text-[#0F2744]">
                          {med.foodInstruction.replace('_', ' ')}
                        </strong>
                      </p>
                      <p>
                        <span className="text-[#64748B]">Duration:</span>{' '}
                        <strong className="font-mono-tabular text-[#0F2744]">
                          {med.durationDays} days
                        </strong>
                      </p>
                    </div>

                    {uncertainEntries.length > 0 && (
                      <div className="rounded-lg border border-[#FDE68A] bg-[#FFFBEB] p-3 text-xs text-[#B45309] space-y-1">
                        <p className="font-semibold flex items-center gap-1.5">
                          <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                          Flagged for Review
                        </p>
                        {uncertainEntries.map(([field, info]) => (
                          <p key={field}>
                            <strong className="capitalize">{field}:</strong>{' '}
                            {info?.note}
                          </p>
                        ))}
                      </div>
                    )}
                  </CardContent>
                </Card>
              );
            })}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-4">
            <Button variant="outline" onClick={() => setStep(1)}>
              Back to Sample Rx
            </Button>
            <Button variant="teal" size="lg" onClick={() => setStep(3)}>
              Proceed to Verification Workflow
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Button>
          </div>
        </div>
      )}

      {/* Step 3: Verification Workflow */}
      {step === 3 && (
        <div className="grid gap-8 lg:grid-cols-12 items-start">
          <div className="lg:col-span-5">
            <Card>
              <CardHeader>
                <CardTitle>Original Rx Reference</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="overflow-hidden rounded-xl border border-[#E2DDD3]">
                  <SafeImage
                    src={demoRecord.imageUrl}
                    alt="Original demo prescription"
                    className="w-full object-contain"
                  />
                </div>
              </CardContent>
            </Card>
          </div>

          <div className="lg:col-span-7 space-y-6">
            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <ShieldCheck className="h-5 w-5 text-[#0D7377]" aria-hidden="true" />
                  <CardTitle>Clinician Verification Confirmation</CardTitle>
                </div>
                <CardDescription>
                  Simulate the pharmacist sign-off step or open the full editor
                  in the Verification Dashboard.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-5">
                <div className="space-y-3 rounded-xl border border-[#E2DDD3] bg-[#FAF9F6] p-4 text-sm">
                  <p className="font-semibold text-[#0F2744]">
                    Checklist Confirmed Against Rx Image:
                  </p>
                  <ul className="space-y-1.5 text-[#475569]">
                    <li>· Metformin 500 mg — 1 tablet morning &amp; night with food (30 days)</li>
                    <li>· Amlodipine 5 mg — 1 tablet morning after food (30 days)</li>
                    <li>· Pantoprazole 40 mg — 1 capsule morning before breakfast (30 days)</li>
                  </ul>
                </div>

                <label className="flex items-start gap-3 rounded-xl border border-[#E2DDD3] bg-white p-4 cursor-pointer">
                  <Checkbox
                    checked={confirmChecked}
                    onCheckedChange={(checked) =>
                      setConfirmChecked(Boolean(checked))
                    }
                    className="mt-0.5"
                  />
                  <span className="text-sm font-medium text-[#0F2744]">
                    I have verified all dosages, schedules, and Tamil guidance
                    against the original prescription and approve the patient
                    plan.
                  </span>
                </label>

                {demoError && (
                  <p role="alert" className="text-sm font-medium text-[#B91C1C]">
                    {demoError}
                  </p>
                )}

                <div className="flex flex-wrap items-center justify-between gap-3">
                  <Button
                    variant="outline"
                    onClick={() => navigate(`/verify/${demoRecord.id}`)}
                  >
                    Open Full Verification Editor
                  </Button>

                  <Button
                    variant="verified"
                    size="lg"
                    disabled={!confirmChecked || isVerifying}
                    onClick={handleVerifyDemo}
                  >
                    <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                    {isVerifying
                      ? 'Approving...'
                      : 'Verify & Unlock Tamil Patient Plan'}
                  </Button>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {/* Step 4: Final Tamil Visual & Audio Medication Plan */}
      {step === 4 && isDemoVerified && (
        <div className="space-y-6">
          <Card className="border-2 border-[#BBF7D0] bg-white">
            <CardContent className="p-6 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="space-y-1.5">
                <VerificationBadge status={demoRecord.status} />
                <h2 className="font-display text-2xl font-bold text-[#0F2744]">
                  {activeStrings.pageHeading}
                </h2>
                <p className="text-sm text-[#475569]">
                  {demoRecord.patientName} · Verified by{' '}
                  {demoRecord.verifiedBy || 'Clinical Pharmacist'}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <div
                  role="group"
                  aria-label="Demo language switcher"
                  className="inline-flex flex-wrap items-center gap-1 rounded-lg bg-[#EFECE5] p-1"
                >
                  {SUPPORTED_LANGUAGES.map((lang) => (
                    <button
                      key={lang.code}
                      type="button"
                      onClick={() => setDemoLanguage(lang.code)}
                      className={cn(
                        'rounded-md px-2.5 py-1.5 text-xs font-semibold transition-colors whitespace-nowrap shrink-0 cursor-pointer',
                        demoLanguage === lang.code
                          ? 'bg-white text-[#0F2744] shadow-sm'
                          : 'text-[#475569] hover:text-[#0F2744]'
                      )}
                    >
                      {lang.nativeName}
                    </button>
                  ))}
                </div>
                {isDemoMode && (
                  <Button
                    variant="outline"
                    onClick={() => navigate(`/plan/${demoRecord.id}`)}
                  >
                    Open Fullscreen Patient View
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Button>
                )}
              </div>
            </CardContent>
          </Card>

          {/* Spoken Audio Sample Preview */}
          <Card className="bg-[#FAF9F6]">
            <CardHeader>
              <div className="flex items-center gap-2">
                <Volume2 className="h-5 w-5 text-[#0D7377]" aria-hidden="true" />
                <CardTitle className="text-base">
                  Spoken Audio Sample ({activeStrings.pageHeading})
                </CardTitle>
              </div>
              <CardDescription>
                Tap below to hear the spoken medication summary using browser
                speech synthesis and acoustic playback confirmation.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <AudioPlayerButton
                textToSpeak={demoRecord.medications
                  .map((m) => buildSpokenSentence(m, demoLanguage))
                  .join(' ')}
                language={demoLanguage}
                playLabel={activeStrings.playAllAudio}
                stopLabel={activeStrings.stopAudio}
                playingLabel={activeStrings.playingAudio}
                size="xl"
                variant="teal"
              />
            </CardContent>
          </Card>

          {/* Visual Medicine Cards */}
          <div className="space-y-6">
            {demoRecord.medications.map((med) => {
              const localized = getLocalizedMedicationContent(med, demoLanguage);

              return (
                <Card key={med.id} className="border-2 border-[#D5CFC2]">
                  <CardContent className="p-6 space-y-5">
                    <div className="flex flex-col gap-3 border-b border-[#E2DDD3] pb-4 sm:flex-row sm:items-center sm:justify-between">
                      <div>
                        <h3 className="font-display text-2xl font-bold text-[#0F2744]">
                          {med.medicineName}{' '}
                          <span className="font-mono-tabular text-[#0D7377]">
                            {med.strength}
                          </span>
                        </h3>
                        <p className="mt-1 text-base font-semibold text-[#0F2744]">
                          {localized.instructionLine}
                        </p>
                      </div>

                      <div className="sm:w-52">
                        <AudioPlayerButton
                          textToSpeak={localized.spokenScript}
                          language={demoLanguage}
                          playLabel={activeStrings.playAudio}
                          stopLabel={activeStrings.stopAudio}
                          playingLabel={activeStrings.playingAudio}
                          size="lg"
                          variant="teal"
                          showTranscriptOnPlay={false}
                        />
                      </div>
                    </div>

                    <div className="grid grid-cols-3 gap-3">
                      <TimeOfDayPictogram
                        slot="morning"
                        active={med.schedule.morning.enabled}
                        label={activeStrings.morning}
                        pillCount={med.schedule.morning.pillCount}
                        pillShape={med.pillShape}
                      />
                      <TimeOfDayPictogram
                        slot="afternoon"
                        active={med.schedule.afternoon.enabled}
                        label={activeStrings.afternoon}
                        pillCount={med.schedule.afternoon.pillCount}
                        pillShape={med.pillShape}
                      />
                      <TimeOfDayPictogram
                        slot="night"
                        active={med.schedule.night.enabled}
                        label={activeStrings.night}
                        pillCount={med.schedule.night.pillCount}
                        pillShape={med.pillShape}
                      />
                    </div>

                    <div className="grid gap-4 md:grid-cols-2">
                      <FoodTimingPictogram
                        instruction={med.foodInstruction}
                        label={localized.foodLabel}
                      />
                      <DurationCalendarStrip
                        durationDays={med.durationDays}
                        daysWord={activeStrings.daysWord}
                        unclearText={activeStrings.durationUnclear}
                        title={activeStrings.dailyScheduleTitle}
                      />
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
