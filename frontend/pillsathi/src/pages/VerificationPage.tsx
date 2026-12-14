import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Eye,
  Loader2,
  RefreshCw,
  ShieldCheck,
  ZoomIn,
} from 'lucide-react';
import { Button } from '@/src/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/src/components/ui/card';
import { Checkbox } from '@/src/components/ui/checkbox';
import { Input } from '@/src/components/ui/input';
import { Label } from '@/src/components/ui/label';
import { Textarea } from '@/src/components/ui/textarea';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/src/components/ui/select';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/src/components/ui/dialog';
import { VerificationBadge } from '@/src/components/shared/VerificationBadge';
import { SafeImage } from '@/src/components/shared/SafeImage';
import { usePrescriptions } from '@/src/context/PrescriptionContext';
import {
  extractPrescription,
  fetchPrescription,
  verifyPrescription,
} from '@/src/services/api';
import {
  BackendFieldError,
  parseApiError,
  validateVerificationForm,
} from '@/src/lib/validation';
import {
  FoodInstruction,
  MedicationFieldKey,
  MedicationItem,
  PrescriptionRecord,
  TimeSlotKey,
  isPrescriptionApproved,
} from '@/src/types/prescription';
import { cn } from '@/src/lib/utils';

const FOOD_OPTIONS: { value: FoodInstruction; label: string }[] = [
  { value: 'before_food', label: 'Before food' },
  { value: 'after_food', label: 'After food' },
  { value: 'with_food', label: 'With food' },
  { value: 'empty_stomach', label: 'Empty stomach' },
  { value: 'any_time', label: 'Any time' },
  { value: 'unspecified', label: 'Unspecified (verify on Rx)' },
];

export function VerificationPage() {
  const { id } = useParams<{ id?: string }>();
  const navigate = useNavigate();
  const {
    prescriptions,
    activePrescriptionId,
    setActivePrescriptionId,
    addOrUpdatePrescription,
    isDemoMode,
    isLoadingOverview,
  } = usePrescriptions();

  const targetId = id || activePrescriptionId || prescriptions[0]?.id;
  const sourceRecord =
    prescriptions.find((p) => p.id === targetId) || prescriptions[0];

  const [draft, setDraft] = useState<PrescriptionRecord | null>(
    sourceRecord ? structuredClone(sourceRecord) : null
  );
  const [reviewerName, setReviewerName] = useState('K. Raghavan, Clinical Pharmacist');
  const [reviewerNotes, setReviewerNotes] = useState('');
  const [confirmedChecked, setConfirmedChecked] = useState(false);
  const [isLoadingRecord, setIsLoadingRecord] = useState(false);
  const [isRunningExtraction, setIsRunningExtraction] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [backendFieldErrors, setBackendFieldErrors] = useState<BackendFieldError[]>([]);

  useEffect(() => {
    let cancelled = false;
    setLoadError(null);
    setErrorMsg(null);
    setBackendFieldErrors([]);

    if (!isDemoMode && targetId) {
      setIsLoadingRecord(true);
      fetchPrescription(targetId)
        .then((fetched) => {
          if (cancelled) return;
          setDraft(structuredClone(fetched));
          addOrUpdatePrescription(fetched);
          setConfirmedChecked(isPrescriptionApproved(fetched));
          setReviewerNotes(fetched.reviewerNotes || '');
          if (fetched.verifiedBy) {
            setReviewerName(fetched.verifiedBy);
          }
        })
        .catch((err) => {
          if (cancelled) return;
          setLoadError(parseApiError(err).message);
        })
        .finally(() => {
          if (!cancelled) setIsLoadingRecord(false);
        });
      return () => {
        cancelled = true;
      };
    }

    if (sourceRecord) {
      setDraft(structuredClone(sourceRecord));
      setActivePrescriptionId(sourceRecord.id);
      setConfirmedChecked(isPrescriptionApproved(sourceRecord));
      setReviewerNotes(sourceRecord.reviewerNotes || '');
      if (sourceRecord.verifiedBy) {
        setReviewerName(sourceRecord.verifiedBy);
      }
    } else {
      setDraft(null);
    }

    return () => {
      cancelled = true;
    };
  }, [id, targetId, isDemoMode, reloadTick]);

  if (isLoadingRecord || (!isDemoMode && !id && isLoadingOverview)) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-16 flex flex-col items-center gap-3 text-center">
        <Loader2 className="h-8 w-8 animate-spin text-[#0D7377]" aria-hidden="true" />
        <p className="text-base font-medium text-[#0F2744]">
          Loading prescription details from server...
        </p>
      </div>
    );
  }

  if (loadError) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12">
        <Card className="border-[#FECACA] bg-[#FEF2F2]">
          <CardContent className="p-6 space-y-4">
            <h1 className="font-display text-xl font-bold text-[#B91C1C]">
              Unable to Load Prescription
            </h1>
            <p className="text-sm text-[#0F2744]">{loadError}</p>
            <div className="flex flex-wrap gap-3">
              <Button variant="outline" onClick={() => setReloadTick((t) => t + 1)}>
                <RefreshCw className="h-4 w-4" aria-hidden="true" />
                Retry
              </Button>
              <Button variant="teal" onClick={() => navigate('/upload')}>
                Upload New Prescription
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (!draft) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-16 text-center">
        <h1 className="font-display text-2xl font-bold text-[#0F2744]">
          No Prescription Selected
        </h1>
        <p className="mt-2 text-sm text-[#475569]">
          Upload a prescription image to begin extraction and clinician review.
        </p>
        <Button
          variant="teal"
          className="mt-6"
          onClick={() => navigate('/upload')}
        >
          Upload Prescription
        </Button>
      </div>
    );
  }

  const updateMedicationField = <K extends keyof MedicationItem>(
    medId: string,
    field: K,
    value: MedicationItem[K],
    uncertaintyKey?: MedicationFieldKey
  ) => {
    setDraft((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        verified: false,
        status: 'pending_verification',
        medications: prev.medications.map((med) => {
          if (med.id !== medId) return med;
          const nextUncertainty = { ...med.uncertainty };
          if (uncertaintyKey) {
            nextUncertainty[uncertaintyKey] = { level: 'high' };
          }
          return {
            ...med,
            [field]: value,
            uncertainty: nextUncertainty,
            // Clear static localized copy so dynamic translations reflect the edited fields
            localized: {},
          };
        }),
      };
    });
    setConfirmedChecked(false);
  };

  const updateSlotSchedule = (
    medId: string,
    slot: TimeSlotKey,
    enabled: boolean,
    pillCount: number
  ) => {
    setDraft((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        verified: false,
        status: 'pending_verification',
        medications: prev.medications.map((med) => {
          if (med.id !== medId) return med;
          return {
            ...med,
            schedule: {
              ...med.schedule,
              [slot]: {
                enabled,
                pillCount: enabled ? Math.max(1, pillCount) : 0,
                label: enabled
                  ? `${Math.max(1, pillCount)} ${
                      med.pillShape === 'capsule' ? 'capsule' : 'tablet'
                    }`
                  : '',
              },
            },
            uncertainty: {
              ...med.uncertainty,
              timing: { level: 'high' },
            },
            localized: {},
          };
        }),
      };
    });
    setConfirmedChecked(false);
  };

  const handleRunExtraction = async () => {
    setErrorMsg(null);
    setBackendFieldErrors([]);
    setIsRunningExtraction(true);
    try {
      const extracted = await extractPrescription(draft.id);
      setDraft(structuredClone(extracted));
      addOrUpdatePrescription(extracted);
      setConfirmedChecked(false);
    } catch (err) {
      const apiErr = parseApiError(err);
      setErrorMsg(apiErr.message);
      setBackendFieldErrors(apiErr.fieldErrors);
    } finally {
      setIsRunningExtraction(false);
    }
  };

  const uncertainCount = draft.medications.reduce((acc, med) => {
    const flags = Object.values(med.uncertainty).filter(
      (u) => u && (u.level === 'uncertain' || u.level === 'missing')
    );
    return acc + flags.length;
  }, 0);

  const handleApprove = async () => {
    setErrorMsg(null);
    setBackendFieldErrors([]);

    // Frontend UX validation (kept separate from backend FastAPI validation)
    const clientCheck = validateVerificationForm(
      draft,
      reviewerName,
      confirmedChecked
    );
    if (!clientCheck.valid) {
      setErrorMsg(clientCheck.error || 'Please check required fields.');
      return;
    }

    setIsSubmitting(true);
    try {
      const verified = await verifyPrescription(
        draft.id,
        {
          medications: draft.medications,
          verifiedBy: reviewerName.trim(),
          reviewerNotes: reviewerNotes.trim(),
          confirmed: confirmedChecked,
        },
        draft
      );
      setDraft(verified);
      addOrUpdatePrescription(verified);
    } catch (err) {
      const apiErr = parseApiError(err);
      setErrorMsg(apiErr.message);
      setBackendFieldErrors(apiErr.fieldErrors);
    } finally {
      setIsSubmitting(false);
    }
  };

  const isVerified = isPrescriptionApproved(draft);

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      {/* Top Context Header */}
      <div className="mb-8 flex flex-col gap-4 border-b border-[#E2DDD3] pb-6 lg:flex-row lg:items-center lg:justify-between">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-3">
            <VerificationBadge status={draft.status} />
            <span className="text-xs font-medium text-[#475569]">
              {draft.patientName} · Age {draft.patientAge} · {draft.clinicName} ·{' '}
              {draft.prescriptionDate}
            </span>
          </div>
          <h1 className="font-display text-2xl font-bold tracking-tight text-[#0F2744] sm:text-3xl">
            Prescription Verification Dashboard
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="w-full sm:w-64">
            <Select
              value={draft.id}
              onValueChange={(newId) => navigate(`/verify/${newId}`)}
            >
              <SelectTrigger aria-label="Select prescription to review">
                <SelectValue placeholder="Switch prescription" />
              </SelectTrigger>
              <SelectContent>
                {prescriptions.map((rx) => (
                  <SelectItem key={rx.id} value={rx.id}>
                    {rx.patientName} (
                    {isPrescriptionApproved(rx) ? 'Verified' : 'Pending'})
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          {isVerified && (
            <Button
              variant="verified"
              onClick={() => navigate(`/plan/${draft.id}`)}
            >
              Open Patient Plan
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Button>
          )}
        </div>
      </div>

      {/* Status Banner */}
      {!isVerified ? (
        <div
          role="status"
          className="mb-6 flex flex-col justify-between gap-4 rounded-xl border border-[#FDE68A] bg-[#FFFBEB] p-4 sm:flex-row sm:items-center"
        >
          <div className="flex items-start gap-3">
            <AlertTriangle
              className="mt-0.5 h-5 w-5 shrink-0 text-[#B45309]"
              aria-hidden="true"
            />
            <div className="text-sm">
              <p className="font-semibold text-[#B45309]">
                Pending Human Verification — Patient Plan Locked
              </p>
              <p className="text-[#475569]">
                Extracted data is a draft only. Review{' '}
                {uncertainCount > 0 ? (
                  <strong className="text-[#0F2744]">
                    {uncertainCount} flagged uncertainty field
                    {uncertainCount > 1 ? 's' : ''}
                  </strong>
                ) : (
                  'all fields'
                )}{' '}
                against the original image before approving.
              </p>
            </div>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={() => navigate(`/plan/${draft.id}`)}
          >
            <Eye className="h-4 w-4" aria-hidden="true" />
            Preview Safety Gate
          </Button>
        </div>
      ) : (
        <div
          role="status"
          className="mb-6 flex flex-col justify-between gap-4 rounded-xl border border-[#BBF7D0] bg-[#ECFDF5] p-4 sm:flex-row sm:items-center"
        >
          <div className="flex items-start gap-3">
            <CheckCircle2
              className="mt-0.5 h-5 w-5 shrink-0 text-[#15803D]"
              aria-hidden="true"
            />
            <div className="text-sm">
              <p className="font-semibold text-[#15803D]">
                Verified by {draft.verifiedBy} · {draft.verifiedAt}
              </p>
              <p className="text-[#475569]">
                Approved for visual and spoken patient instructions. Editing any
                field below will return this record to Pending Verification.
              </p>
            </div>
          </div>
          <Button
            variant="verified"
            size="sm"
            onClick={() => navigate(`/plan/${draft.id}`)}
          >
            View Patient Plan
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>
      )}

      {/* Main Two-Column Review Workspace */}
      <div className="grid gap-8 lg:grid-cols-12">
        {/* Left: Original Prescription Preview */}
        <div className="lg:col-span-5">
          <div className="lg:sticky lg:top-24 space-y-4">
            <Card>
              <CardHeader className="pb-3">
                <div className="flex items-center justify-between gap-2">
                  <CardTitle className="text-base">
                    Original Prescription Image
                  </CardTitle>
                  <Dialog>
                    <DialogTrigger asChild>
                      <Button variant="outline" size="sm">
                        <ZoomIn className="h-4 w-4" aria-hidden="true" />
                        Zoom
                      </Button>
                    </DialogTrigger>
                    <DialogContent className="max-w-3xl">
                      <DialogHeader>
                        <DialogTitle>
                          {draft.patientName} — {draft.imageLabel}
                        </DialogTitle>
                      </DialogHeader>
                      <div className="max-h-[75vh] overflow-auto rounded-lg border border-[#E2DDD3] bg-[#F2EFE9]">
                        <SafeImage
                          src={draft.imageUrl}
                          alt={`Full prescription for ${draft.patientName}`}
                          className="w-full object-contain"
                        />
                      </div>
                    </DialogContent>
                  </Dialog>
                </div>
                <CardDescription>
                  Prescriber: {draft.prescribedBy} · {draft.imageLabel}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="overflow-hidden rounded-xl border border-[#E2DDD3] bg-[#F2EFE9]">
                  <SafeImage
                    src={draft.imageUrl}
                    alt={`Original prescription document for ${draft.patientName}`}
                    fallbackTitle={draft.imageLabel}
                    className="max-h-[540px] w-full object-contain"
                  />
                </div>
              </CardContent>
            </Card>
          </div>
        </div>

        {/* Right: Extracted Editable Medication Fields */}
        <div className="lg:col-span-7 space-y-6">
          {draft.medications.length === 0 && (
            <Card className="border-[#FDE68A] bg-[#FFFBEB]">
              <CardContent className="p-6 space-y-4">
                <div className="space-y-1">
                  <h2 className="font-display text-lg font-bold text-[#0F2744]">
                    Pending AI Extraction
                  </h2>
                  <p className="text-sm text-[#475569]">
                    This prescription image has been uploaded, but structured
                    medications have not been extracted yet. Run AI extraction
                    before completing clinician verification.
                  </p>
                </div>
                <Button
                  type="button"
                  variant="teal"
                  disabled={isRunningExtraction}
                  onClick={handleRunExtraction}
                >
                  {isRunningExtraction ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                      Running Extraction...
                    </>
                  ) : (
                    <>
                      Run AI Extraction
                      <ArrowRight className="h-4 w-4" aria-hidden="true" />
                    </>
                  )}
                </Button>
              </CardContent>
            </Card>
          )}

          {draft.medications.map((med, index) => {
            const renderUncertaintyNote = (key: MedicationFieldKey) => {
              const info = med.uncertainty[key];
              if (!info || info.level === 'high') return null;
              return (
                <p
                  className={cn(
                    'mt-1.5 flex items-start gap-1.5 text-xs font-medium',
                    info.level === 'missing' ? 'text-[#B91C1C]' : 'text-[#B45309]'
                  )}
                >
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  <span>
                    {info.level === 'missing' ? 'Missing on Rx: ' : 'Low OCR confidence: '}
                    {info.note || 'Please verify against original image.'}
                  </span>
                </p>
              );
            };

            const fieldBorder = (key: MedicationFieldKey) => {
              const lvl = med.uncertainty[key]?.level;
              if (lvl === 'missing') return 'border-[#DC2626] bg-[#FEF2F2]/40';
              if (lvl === 'uncertain') return 'border-[#D97706] bg-[#FFFBEB]/50';
              return '';
            };

            return (
              <Card key={med.id}>
                <CardHeader className="border-b border-[#E2DDD3] pb-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <CardTitle>
                      {String(index + 1).padStart(2, '0')}.{' '}
                      {med.medicineName || 'Unnamed Medicine'} {med.strength}
                    </CardTitle>
                    <span className="text-xs font-medium text-[#64748B]">
                      {Object.values(med.uncertainty).some(
                        (u) => u?.level === 'uncertain' || u?.level === 'missing'
                      )
                        ? 'Needs field check'
                        : 'Fields reviewed'}
                    </span>
                  </div>
                </CardHeader>

                <CardContent className="space-y-5 pt-5">
                  {/* Row 1: Medicine Name & Strength */}
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <Label htmlFor={`${med.id}-name`}>Medicine Name</Label>
                      <Input
                        id={`${med.id}-name`}
                        value={med.medicineName}
                        onChange={(e) =>
                          updateMedicationField(
                            med.id,
                            'medicineName',
                            e.target.value,
                            'medicineName'
                          )
                        }
                        className={cn('mt-1.5', fieldBorder('medicineName'))}
                      />
                      {renderUncertaintyNote('medicineName')}
                    </div>

                    <div>
                      <Label htmlFor={`${med.id}-strength`}>Strength</Label>
                      <Input
                        id={`${med.id}-strength`}
                        value={med.strength}
                        onChange={(e) =>
                          updateMedicationField(
                            med.id,
                            'strength',
                            e.target.value,
                            'strength'
                          )
                        }
                        className={cn('mt-1.5 font-mono-tabular', fieldBorder('strength'))}
                      />
                      {renderUncertaintyNote('strength')}
                    </div>
                  </div>

                  {/* Row 2: Dosage & Frequency */}
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <Label htmlFor={`${med.id}-dosage`}>Dosage</Label>
                      <Input
                        id={`${med.id}-dosage`}
                        value={med.dosage}
                        onChange={(e) =>
                          updateMedicationField(
                            med.id,
                            'dosage',
                            e.target.value,
                            'dosage'
                          )
                        }
                        className={cn('mt-1.5', fieldBorder('dosage'))}
                      />
                      {renderUncertaintyNote('dosage')}
                    </div>

                    <div>
                      <Label htmlFor={`${med.id}-frequency`}>Frequency</Label>
                      <Input
                        id={`${med.id}-frequency`}
                        value={med.frequency}
                        onChange={(e) =>
                          updateMedicationField(
                            med.id,
                            'frequency',
                            e.target.value,
                            'frequency'
                          )
                        }
                        className={cn('mt-1.5', fieldBorder('frequency'))}
                      />
                      {renderUncertaintyNote('frequency')}
                    </div>
                  </div>

                  {/* Row 3: Timing text & Visual Schedule Slots */}
                  <div className="space-y-3">
                    <div>
                      <Label htmlFor={`${med.id}-timing`}>Timing Summary</Label>
                      <Input
                        id={`${med.id}-timing`}
                        value={med.timing}
                        onChange={(e) =>
                          updateMedicationField(
                            med.id,
                            'timing',
                            e.target.value,
                            'timing'
                          )
                        }
                        className={cn('mt-1.5', fieldBorder('timing'))}
                      />
                      {renderUncertaintyNote('timing')}
                    </div>

                    <div className="grid gap-3 sm:grid-cols-3">
                      {(['morning', 'afternoon', 'night'] as TimeSlotKey[]).map(
                        (slotKey) => {
                          const slot = med.schedule[slotKey];
                          return (
                            <div
                              key={slotKey}
                              className={cn(
                                'rounded-lg border p-3 transition-colors',
                                slot.enabled
                                  ? 'border-[#0D7377] bg-[#F0FDFA]/60'
                                  : 'border-[#E2DDD3] bg-[#FAF9F6]'
                              )}
                            >
                              <div className="flex items-center justify-between gap-2">
                                <label className="flex items-center gap-2 text-xs font-semibold capitalize text-[#0F2744] cursor-pointer">
                                  <Checkbox
                                    checked={slot.enabled}
                                    onCheckedChange={(checked) =>
                                      updateSlotSchedule(
                                        med.id,
                                        slotKey,
                                        Boolean(checked),
                                        slot.pillCount || 1
                                      )
                                    }
                                  />
                                  {slotKey}
                                </label>
                                {slot.enabled && (
                                  <Input
                                    type="number"
                                    min={1}
                                    max={6}
                                    aria-label={`${med.medicineName} ${slotKey} pill count`}
                                    value={slot.pillCount}
                                    onChange={(e) =>
                                      updateSlotSchedule(
                                        med.id,
                                        slotKey,
                                        true,
                                        Number(e.target.value) || 1
                                      )
                                    }
                                    className="h-8 min-h-[32px] w-14 px-2 py-1 text-center font-mono-tabular text-xs"
                                  />
                                )}
                              </div>
                            </div>
                          );
                        }
                      )}
                    </div>
                  </div>

                  {/* Row 4: Food Instructions & Duration */}
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <Label htmlFor={`${med.id}-food`}>Food Instructions</Label>
                      <Select
                        value={med.foodInstruction}
                        onValueChange={(val) =>
                          updateMedicationField(
                            med.id,
                            'foodInstruction',
                            val as FoodInstruction,
                            'foodInstruction'
                          )
                        }
                      >
                        <SelectTrigger
                          id={`${med.id}-food`}
                          className={cn('mt-1.5', fieldBorder('foodInstruction'))}
                        >
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {FOOD_OPTIONS.map((opt) => (
                            <SelectItem key={opt.value} value={opt.value}>
                              {opt.label}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                      {renderUncertaintyNote('foodInstruction')}
                    </div>

                    <div>
                      <Label htmlFor={`${med.id}-duration`}>
                        Duration (Days)
                      </Label>
                      <Input
                        id={`${med.id}-duration`}
                        type="number"
                        min={1}
                        max={365}
                        placeholder="Not stated on Rx"
                        value={med.durationDays ?? ''}
                        onChange={(e) => {
                          const raw = e.target.value;
                          updateMedicationField(
                            med.id,
                            'durationDays',
                            raw === '' ? null : Math.max(1, Number(raw)),
                            'durationDays'
                          );
                        }}
                        className={cn(
                          'mt-1.5 font-mono-tabular',
                          fieldBorder('durationDays')
                        )}
                      />
                      {renderUncertaintyNote('durationDays')}
                    </div>
                  </div>

                  {/* Row 5: Special Instructions */}
                  <div>
                    <Label htmlFor={`${med.id}-special`}>
                      Special Instructions
                    </Label>
                    <Textarea
                      id={`${med.id}-special`}
                      value={med.specialInstructions}
                      onChange={(e) =>
                        updateMedicationField(
                          med.id,
                          'specialInstructions',
                          e.target.value,
                          'specialInstructions'
                        )
                      }
                      className={cn('mt-1.5', fieldBorder('specialInstructions'))}
                    />
                    {renderUncertaintyNote('specialInstructions')}
                  </div>
                </CardContent>
              </Card>
            );
          })}

          {/* Human Verification Sign-off Panel */}
          <Card className="border-[#0F2744]/25 bg-white">
            <CardHeader>
              <div className="flex items-center gap-2 text-[#0F2744]">
                <ShieldCheck className="h-5 w-5 text-[#0D7377]" aria-hidden="true" />
                <CardTitle>Human Verification Sign-Off</CardTitle>
              </div>
              <CardDescription>
                Approve this prescription only after confirming all medicine
                names, dosages, timings, and durations against the image.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-5">
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <Label htmlFor="reviewer-name">
                    Verified By (Clinician / Pharmacist / Caregiver)
                  </Label>
                  <Input
                    id="reviewer-name"
                    value={reviewerName}
                    onChange={(e) => setReviewerName(e.target.value)}
                    className="mt-1.5"
                  />
                </div>
                <div>
                  <Label htmlFor="reviewer-notes">
                    Verification Notes <span className="text-[#64748B]">(Optional)</span>
                  </Label>
                  <Input
                    id="reviewer-notes"
                    value={reviewerNotes}
                    onChange={(e) => setReviewerNotes(e.target.value)}
                    placeholder="e.g. Confirmed 500mg BD with clinic"
                    className="mt-1.5"
                  />
                </div>
              </div>

              <label className="flex items-start gap-3 rounded-xl border border-[#E2DDD3] bg-[#FAF9F6] p-4 cursor-pointer">
                <Checkbox
                  id="verification-confirm-checkbox"
                  checked={confirmedChecked}
                  onCheckedChange={(checked) =>
                    setConfirmedChecked(Boolean(checked))
                  }
                  className="mt-0.5"
                />
                <span className="text-sm font-medium leading-relaxed text-[#0F2744]">
                  I confirm that I have reviewed every medicine name, strength,
                  dosage, timing, food rule, and duration against the original
                  prescription image and approve this plan for patient display.
                </span>
              </label>

              {errorMsg && (
                <div
                  role="alert"
                  className="rounded-lg border border-[#FECACA] bg-[#FEF2F2] p-3 text-sm text-[#B91C1C] space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-medium">{errorMsg}</p>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={isSubmitting || isRunningExtraction}
                      onClick={
                        draft.medications.length === 0
                          ? handleRunExtraction
                          : handleApprove
                      }
                      className="border-[#FECACA] bg-white text-[#B91C1C] hover:bg-[#FEF2F2]"
                    >
                      <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                      Retry
                    </Button>
                  </div>
                  {backendFieldErrors.length > 0 && (
                    <ul className="list-disc pl-5 text-xs">
                      {backendFieldErrors.map((fe, i) => (
                        <li key={i}>
                          <strong>{fe.field}:</strong> {fe.message}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-4">
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => navigate('/upload')}
                >
                  Upload Different Rx
                </Button>

                <Button
                  type="button"
                  variant="verified"
                  size="lg"
                  disabled={!confirmedChecked || isSubmitting}
                  onClick={handleApprove}
                >
                  <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                  {isSubmitting
                    ? 'Saving Verification...'
                    : isVerified
                    ? 'Update Verified Approval'
                    : 'Verify and Approve Plan'}
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
