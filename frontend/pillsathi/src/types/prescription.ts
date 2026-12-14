export type LanguageCode = 'en' | 'ta' | 'hi' | 'bn' | 'te';

export interface LanguageOption {
  code: LanguageCode;
  name: string;
  nativeName: string;
  bcp47: string;
  samplePhrase: string;
  regionLabel: string;
}

export type VerificationStatus =
  | 'pending_verification'
  | 'verified'
  | 'needs_clarification';

export type ConfidenceLevel = 'high' | 'uncertain' | 'missing';

export type FoodInstruction =
  | 'before_food'
  | 'after_food'
  | 'with_food'
  | 'empty_stomach'
  | 'any_time'
  | 'unspecified';

export type TimeSlotKey = 'morning' | 'afternoon' | 'night';

export interface SlotDosage {
  enabled: boolean;
  pillCount: number;
  label: string;
}

export type MedicationFieldKey =
  | 'medicineName'
  | 'strength'
  | 'dosage'
  | 'frequency'
  | 'timing'
  | 'foodInstruction'
  | 'durationDays'
  | 'specialInstructions';

export interface FieldUncertaintyInfo {
  level: ConfidenceLevel;
  note?: string;
}

export type FieldUncertaintyMap = Partial<
  Record<MedicationFieldKey, FieldUncertaintyInfo>
>;

export interface LocalizedMedContent {
  instructionLine: string;
  foodLabel: string;
  spokenScript: string;
}

export interface MedicationItem {
  id: string;
  medicineName: string;
  strength: string;
  dosage: string;
  frequency: string;
  timing: string;
  schedule: Record<TimeSlotKey, SlotDosage>;
  foodInstruction: FoodInstruction;
  durationDays: number | null;
  specialInstructions: string;
  pillShape: 'round' | 'oval' | 'capsule';
  pillColor: string;
  uncertainty: FieldUncertaintyMap;
  localized: Partial<Record<LanguageCode, LocalizedMedContent>>;
}

export interface PrescriptionRecord {
  id: string;
  patientId: string;
  patientName: string;
  patientAge: number;
  preferredLanguage: LanguageCode;
  prescribedBy: string;
  clinicName: string;
  prescriptionDate: string;
  uploadedAt: string;
  imageUrl: string;
  imageLabel: string;
  /** Explicit boolean verification gate — must be true alongside status === 'verified' */
  verified: boolean;
  /** Workflow status — patient plan unlocks only when status === 'verified' and verified === true */
  status: VerificationStatus;
  verifiedBy?: string;
  verifiedAt?: string;
  reviewerNotes?: string;
  medications: MedicationItem[];
  isDemo?: boolean;
}

/** Alias matching backend FastAPI prescription schema */
export type PrescriptionSchema = PrescriptionRecord;

export interface CaregiverPatientRecord {
  id: string;
  name: string;
  age: number;
  relationLabel: string;
  preferredLanguage: LanguageCode;
  caregiverName: string;
  prescriptionIds: string[];
  lastVisitDate: string;
}

export interface ProviderDiagnostics {
  vision: string;
  translation: string;
  voice: string;
}

export interface HealthCheckResponse {
  status: 'ok' | 'degraded' | string;
  service: string;
  mode: 'api' | 'demo';
  timestamp?: string;
  supabaseConfigured?: boolean;
  databaseConnected?: boolean;
  storageBucketAccessible?: boolean | null;
  repository?: 'supabase' | 'in_memory' | string;
  providers?: ProviderDiagnostics;
  corsOrigins?: string[];
}

export interface UploadPrescriptionRequest {
  file?: File;
  fileName: string;
  fileSizeBytes: number;
  previewUrl: string;
  preferredLanguage: LanguageCode;
  patientName?: string;
  sampleKey?: 'rx_handwritten' | 'rx_discharge';
}

export interface UploadPrescriptionResponse {
  id: string;
  fileName: string;
  imageUrl: string;
  preferredLanguage: LanguageCode;
  patientName?: string;
  verified: false;
  status: 'pending_verification';
  sampleKey?: 'rx_handwritten' | 'rx_discharge';
}

export interface VerificationConfirmRequest {
  medications: MedicationItem[];
  verifiedBy: string;
  reviewerNotes: string;
  confirmed: boolean;
}

export interface TranslatePrescriptionRequest {
  language: LanguageCode;
}

export interface TranslatedPlanResponse {
  prescriptionId: string;
  language: LanguageCode;
  verified: boolean;
  status: VerificationStatus;
  medications: MedicationItem[];
}

export interface GenerateAudioRequest {
  language: LanguageCode;
  languageCode?: string;
  medicationId?: string;
  text?: string;
}

export interface AudioGuidanceResponse {
  prescriptionId: string;
  medicationId?: string;
  language: LanguageCode;
  languageCode?: string;
  transcript: string;
  audioUrl: string | null;
  streamUrl?: string | null;
  isPlaceholderAudio: boolean;
  provider?: string;
  model?: string;
  durationMs?: number;
  requestId?: string;
  cached?: boolean;
  success?: boolean;
}

export interface CaregiverOverviewResponse {
  patients: CaregiverPatientRecord[];
  prescriptions: PrescriptionRecord[];
}

export function isPrescriptionApproved(
  record: Pick<PrescriptionRecord, 'verified' | 'status'> | null | undefined
): boolean {
  return Boolean(record && record.verified === true && record.status === 'verified');
}
