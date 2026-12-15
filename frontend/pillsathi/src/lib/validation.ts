import axios from 'axios';
import {
  AudioGuidanceResponse,
  CaregiverOverviewResponse,
  CaregiverPatientRecord,
  ConfidenceLevel,
  FoodInstruction,
  HealthCheckResponse,
  LanguageCode,
  LocalizedMedContent,
  MedicationFieldKey,
  MedicationItem,
  PrescriptionRecord,
  SlotDosage,
  TimeSlotKey,
  TranslatedPlanResponse,
  UploadPrescriptionResponse,
  VerificationStatus,
} from '@/src/types/prescription';

/**
 * FRONTEND VALIDATION
 * Immediate client-side UX validation before sending requests to FastAPI.
 * Backend FastAPI schema and clinical verification rules remain separate on the server.
 */

export const ALLOWED_IMAGE_MIME_TYPES = [
  'image/jpeg',
  'image/png',
  'image/webp',
  'image/jpg',
] as const;

export const MIN_IMAGE_SIZE_BYTES = 1024;
export const MAX_IMAGE_SIZE_BYTES = 10 * 1024 * 1024; // 10 MB

export interface ClientValidationResult {
  valid: boolean;
  error?: string;
}

export function validatePrescriptionFile(file: File): ClientValidationResult {
  if (
    !ALLOWED_IMAGE_MIME_TYPES.includes(
      file.type as (typeof ALLOWED_IMAGE_MIME_TYPES)[number]
    )
  ) {
    return {
      valid: false,
      error: `Unsupported file format (${file.type || 'unknown'}). Please upload a JPG, PNG, or WebP prescription image.`,
    };
  }

  if (file.size > MAX_IMAGE_SIZE_BYTES) {
    return {
      valid: false,
      error: `File exceeds 10 MB limit (${(file.size / (1024 * 1024)).toFixed(1)} MB). Please choose a smaller photo.`,
    };
  }

  if (file.size < MIN_IMAGE_SIZE_BYTES) {
    return {
      valid: false,
      error:
        'Image file appears empty or unreadable. Please select a clear prescription photo.',
    };
  }

  return { valid: true };
}

export function validateVerificationForm(
  draft: PrescriptionRecord,
  reviewerName: string,
  confirmedChecked: boolean
): ClientValidationResult {
  if (!confirmedChecked) {
    return {
      valid: false,
      error:
        'You must check the confirmation box after comparing fields against the original prescription.',
    };
  }

  if (!reviewerName.trim()) {
    return {
      valid: false,
      error:
        'Please enter the name or role of the reviewing clinician or caregiver.',
    };
  }

  const hasMissingEssential = draft.medications.some(
    (m) => !m.medicineName.trim() || !m.dosage.trim()
  );

  if (hasMissingEssential) {
    return {
      valid: false,
      error:
        'Every medication must have a non-empty medicine name and dosage before submission.',
    };
  }

  return { valid: true };
}

/**
 * BACKEND VALIDATION / API ERROR NORMALIZATION
 * Parses HTTP errors and FastAPI 422 validation payloads returned by the server
 * without masking failures or generating fake responses.
 */

export interface BackendFieldError {
  field: string;
  message: string;
}

export class ApiServiceError extends Error {
  public readonly statusCode: number | null;
  public readonly fieldErrors: BackendFieldError[];
  public readonly isNetworkError: boolean;

  constructor(
    message: string,
    options?: {
      statusCode?: number | null;
      fieldErrors?: BackendFieldError[];
      isNetworkError?: boolean;
    }
  ) {
    super(message);
    this.name = 'ApiServiceError';
    this.statusCode = options?.statusCode ?? null;
    this.fieldErrors = options?.fieldErrors ?? [];
    this.isNetworkError = options?.isNetworkError ?? false;
  }
}

interface FastApiValidationDetailItem {
  loc?: Array<string | number>;
  msg?: string;
}

export function parseApiError(error: unknown): ApiServiceError {
  if (error instanceof ApiServiceError) {
    return error;
  }

  if (axios.isAxiosError(error)) {
    const statusCode = error.response?.status ?? null;
    const data = error.response?.data as
      | { detail?: string | FastApiValidationDetailItem[]; message?: string }
      | undefined;

    if (!error.response) {
      const isTimeout =
        error.code === 'ECONNABORTED' ||
        error.message.toLowerCase().includes('timeout');
      return new ApiServiceError(
        isTimeout
          ? 'Timed out waiting for the PillSathi API server. Ensure the FastAPI backend is responsive and check server logs.'
          : 'Unable to reach the PillSathi API server. Verify VITE_API_BASE_URL and ensure the FastAPI backend is running.',
        { statusCode: null, isNetworkError: true }
      );
    }

    if (Array.isArray(data?.detail)) {
      const fieldErrors: BackendFieldError[] = data.detail.map((item) => ({
        field: item.loc ? item.loc.join('.') : 'request',
        message: item.msg || 'Invalid value',
      }));
      const summary =
        fieldErrors.map((f) => `${f.field}: ${f.message}`).join('; ') ||
        'Backend validation failed.';
      return new ApiServiceError(summary, { statusCode, fieldErrors });
    }

    const detailMessage =
      (typeof data?.detail === 'string' && data.detail) ||
      data?.message ||
      error.message ||
      `Request failed with status ${statusCode}`;

    return new ApiServiceError(detailMessage, { statusCode });
  }

  if (error instanceof Error) {
    return new ApiServiceError(error.message);
  }

  return new ApiServiceError('An unexpected error occurred while contacting the API.');
}

/**
 * RUNTIME API RESPONSE VALIDATORS
 * Validates server JSON payloads against frontend TypeScript interfaces
 * so contract mismatches fail loudly instead of causing silent UI corruption.
 */

const VALID_LANGUAGES: ReadonlySet<string> = new Set<LanguageCode>([
  'en',
  'ta',
  'hi',
  'bn',
  'te',
]);
const VALID_STATUSES: ReadonlySet<string> = new Set<VerificationStatus>([
  'pending_verification',
  'verified',
  'needs_clarification',
]);
const VALID_CONFIDENCE: ReadonlySet<string> = new Set<ConfidenceLevel>([
  'high',
  'uncertain',
  'missing',
]);
const VALID_FOOD_INSTRUCTIONS: ReadonlySet<string> = new Set<FoodInstruction>([
  'before_food',
  'after_food',
  'with_food',
  'empty_stomach',
  'any_time',
  'unspecified',
]);
const VALID_PILL_SHAPES: ReadonlySet<string> = new Set(['round', 'oval', 'capsule']);
const VALID_SLOTS: readonly TimeSlotKey[] = ['morning', 'afternoon', 'night'];
const VALID_MED_FIELDS: readonly MedicationFieldKey[] = [
  'medicineName',
  'strength',
  'dosage',
  'frequency',
  'timing',
  'foodInstruction',
  'durationDays',
  'specialInstructions',
];

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function assertString(value: unknown, path: string): string {
  if (typeof value !== 'string') {
    throw new ApiServiceError(`API contract error: "${path}" must be a string.`);
  }
  return value;
}

function optionalString(value: unknown, path: string): string | undefined {
  if (value === undefined || value === null) return undefined;
  if (typeof value !== 'string') {
    throw new ApiServiceError(`API contract error: "${path}" must be a string or null.`);
  }
  return value;
}

function assertBoolean(value: unknown, path: string): boolean {
  if (typeof value !== 'boolean') {
    throw new ApiServiceError(`API contract error: "${path}" must be a boolean.`);
  }
  return value;
}

function assertNumber(value: unknown, path: string): number {
  if (typeof value !== 'number' || Number.isNaN(value)) {
    throw new ApiServiceError(`API contract error: "${path}" must be a number.`);
  }
  return value;
}

function assertLanguage(value: unknown, path: string): LanguageCode {
  if (typeof value !== 'string' || !VALID_LANGUAGES.has(value)) {
    throw new ApiServiceError(`API contract error: "${path}" is not a valid LanguageCode.`);
  }
  return value as LanguageCode;
}

function assertVerificationStatus(value: unknown, path: string): VerificationStatus {
  if (typeof value !== 'string' || !VALID_STATUSES.has(value)) {
    throw new ApiServiceError(`API contract error: "${path}" is not a valid VerificationStatus.`);
  }
  return value as VerificationStatus;
}

function validateSlotDosage(value: unknown, path: string): SlotDosage {
  if (!isPlainObject(value)) {
    throw new ApiServiceError(`API contract error: "${path}" must be an object.`);
  }
  return {
    enabled: assertBoolean(value.enabled, `${path}.enabled`),
    pillCount: assertNumber(value.pillCount, `${path}.pillCount`),
    label: assertString(value.label ?? '', `${path}.label`),
  };
}

function validateMedicationItem(value: unknown, index: number): MedicationItem {
  const path = `medications[${index}]`;
  if (!isPlainObject(value)) {
    throw new ApiServiceError(`API contract error: "${path}" must be an object.`);
  }
  if (!isPlainObject(value.schedule)) {
    throw new ApiServiceError(`API contract error: "${path}.schedule" must be an object.`);
  }
  const schedule = {} as Record<TimeSlotKey, SlotDosage>;
  for (const slot of VALID_SLOTS) {
    schedule[slot] = validateSlotDosage(value.schedule[slot], `${path}.schedule.${slot}`);
  }

  const foodInstruction = assertString(value.foodInstruction, `${path}.foodInstruction`);
  if (!VALID_FOOD_INSTRUCTIONS.has(foodInstruction)) {
    throw new ApiServiceError(
      `API contract error: "${path}.foodInstruction" is invalid (${foodInstruction}).`
    );
  }

  const pillShape = assertString(value.pillShape, `${path}.pillShape`);
  if (!VALID_PILL_SHAPES.has(pillShape)) {
    throw new ApiServiceError(
      `API contract error: "${path}.pillShape" is invalid (${pillShape}).`
    );
  }

  const durationRaw = value.durationDays;
  let durationDays: number | null = null;
  if (durationRaw !== null && durationRaw !== undefined) {
    durationDays = assertNumber(durationRaw, `${path}.durationDays`);
  }

  const uncertainty: MedicationItem['uncertainty'] = {};
  if (value.uncertainty !== undefined && value.uncertainty !== null) {
    if (!isPlainObject(value.uncertainty)) {
      throw new ApiServiceError(`API contract error: "${path}.uncertainty" must be an object.`);
    }
    for (const key of VALID_MED_FIELDS) {
      const entry = value.uncertainty[key];
      if (entry === undefined || entry === null) continue;
      if (!isPlainObject(entry)) {
        throw new ApiServiceError(
          `API contract error: "${path}.uncertainty.${key}" must be an object.`
        );
      }
      const lvl = assertString(entry.level, `${path}.uncertainty.${key}.level`);
      if (!VALID_CONFIDENCE.has(lvl)) {
        throw new ApiServiceError(
          `API contract error: "${path}.uncertainty.${key}.level" is invalid.`
        );
      }
      uncertainty[key] = {
        level: lvl as ConfidenceLevel,
        note: optionalString(entry.note, `${path}.uncertainty.${key}.note`),
      };
    }
  }

  const localized: Partial<Record<LanguageCode, LocalizedMedContent>> = {};
  if (value.localized !== undefined && value.localized !== null) {
    if (!isPlainObject(value.localized)) {
      throw new ApiServiceError(`API contract error: "${path}.localized" must be an object.`);
    }
    for (const [langKey, content] of Object.entries(value.localized)) {
      if (!VALID_LANGUAGES.has(langKey) || !isPlainObject(content)) continue;
      localized[langKey as LanguageCode] = {
        instructionLine: assertString(
          content.instructionLine,
          `${path}.localized.${langKey}.instructionLine`
        ),
        foodLabel: assertString(content.foodLabel, `${path}.localized.${langKey}.foodLabel`),
        spokenScript: assertString(
          content.spokenScript,
          `${path}.localized.${langKey}.spokenScript`
        ),
      };
    }
  }

  return {
    id: assertString(value.id, `${path}.id`),
    medicineName: assertString(value.medicineName, `${path}.medicineName`),
    strength: assertString(value.strength ?? '', `${path}.strength`),
    dosage: assertString(value.dosage, `${path}.dosage`),
    frequency: assertString(value.frequency ?? '', `${path}.frequency`),
    timing: assertString(value.timing ?? '', `${path}.timing`),
    schedule,
    foodInstruction: foodInstruction as FoodInstruction,
    durationDays,
    specialInstructions: assertString(
      value.specialInstructions ?? '',
      `${path}.specialInstructions`
    ),
    pillShape: pillShape as MedicationItem['pillShape'],
    pillColor: assertString(value.pillColor ?? '#FFFFFF', `${path}.pillColor`),
    uncertainty,
    localized,
  };
}

export function validateHealthCheckResponse(data: unknown): HealthCheckResponse {
  if (!isPlainObject(data)) {
    throw new ApiServiceError('API contract error: health response must be an object.');
  }
  const mode = assertString(data.mode, 'health.mode');
  if (mode !== 'api' && mode !== 'demo') {
    throw new ApiServiceError('API contract error: health.mode must be "api" or "demo".');
  }
  return {
    status: assertString(data.status, 'health.status'),
    service: assertString(data.service, 'health.service'),
    mode,
    timestamp: optionalString(data.timestamp, 'health.timestamp'),
    supabaseConfigured:
      data.supabaseConfigured !== undefined
        ? assertBoolean(data.supabaseConfigured, 'health.supabaseConfigured')
        : undefined,
    databaseConnected:
      data.databaseConnected !== undefined
        ? assertBoolean(data.databaseConnected, 'health.databaseConnected')
        : undefined,
    storageBucketAccessible:
      data.storageBucketAccessible === null || data.storageBucketAccessible === undefined
        ? (data.storageBucketAccessible as null | undefined)
        : assertBoolean(data.storageBucketAccessible, 'health.storageBucketAccessible'),
    repository: optionalString(data.repository, 'health.repository'),
    providers: isPlainObject(data.providers)
      ? {
          vision: assertString(data.providers.vision, 'health.providers.vision'),
          translation: assertString(data.providers.translation, 'health.providers.translation'),
          voice: assertString(data.providers.voice, 'health.providers.voice'),
        }
      : undefined,
    corsOrigins: Array.isArray(data.corsOrigins)
      ? data.corsOrigins.map((item, i) => assertString(item, `health.corsOrigins[${i}]`))
      : undefined,
  };
}

export function validateUploadPrescriptionResponse(
  data: unknown
): UploadPrescriptionResponse {
  if (!isPlainObject(data)) {
    throw new ApiServiceError('API contract error: upload response must be an object.');
  }
  const verified = assertBoolean(data.verified, 'upload.verified');
  const status = assertVerificationStatus(data.status, 'upload.status');
  if (verified !== false || status !== 'pending_verification') {
    throw new ApiServiceError(
      'Safety contract violation: newly uploaded prescription must be pending_verification and unverified.'
    );
  }
  const sampleKeyRaw = optionalString(data.sampleKey, 'upload.sampleKey');
  const sampleKey =
    sampleKeyRaw === 'rx_handwritten' || sampleKeyRaw === 'rx_discharge'
      ? sampleKeyRaw
      : undefined;

  return {
    id: assertString(data.id, 'upload.id'),
    fileName: assertString(data.fileName, 'upload.fileName'),
    imageUrl: assertString(data.imageUrl, 'upload.imageUrl'),
    preferredLanguage: assertLanguage(data.preferredLanguage, 'upload.preferredLanguage'),
    patientName: optionalString(data.patientName, 'upload.patientName'),
    verified: false,
    status: 'pending_verification',
    sampleKey,
  };
}

export function validatePrescriptionRecord(data: unknown): PrescriptionRecord {
  if (!isPlainObject(data)) {
    throw new ApiServiceError('API contract error: prescription response must be an object.');
  }
  if (!Array.isArray(data.medications)) {
    throw new ApiServiceError('API contract error: prescription.medications must be an array.');
  }
  const verified = assertBoolean(data.verified, 'prescription.verified');
  const status = assertVerificationStatus(data.status, 'prescription.status');
  if (verified && status !== 'verified') {
    throw new ApiServiceError(
      'Safety contract violation: verified=true requires status="verified".'
    );
  }
  if (status === 'verified' && !verified) {
    throw new ApiServiceError(
      'Safety contract violation: status="verified" requires verified=true.'
    );
  }

  return {
    id: assertString(data.id, 'prescription.id'),
    patientId: assertString(data.patientId, 'prescription.patientId'),
    patientName: assertString(data.patientName, 'prescription.patientName'),
    patientAge: assertNumber(data.patientAge ?? 0, 'prescription.patientAge'),
    preferredLanguage: assertLanguage(data.preferredLanguage, 'prescription.preferredLanguage'),
    prescribedBy: assertString(data.prescribedBy ?? '', 'prescription.prescribedBy'),
    clinicName: assertString(data.clinicName ?? '', 'prescription.clinicName'),
    prescriptionDate: assertString(data.prescriptionDate ?? '', 'prescription.prescriptionDate'),
    uploadedAt: assertString(data.uploadedAt ?? '', 'prescription.uploadedAt'),
    imageUrl: assertString(data.imageUrl ?? '', 'prescription.imageUrl'),
    imageLabel: assertString(data.imageLabel ?? '', 'prescription.imageLabel'),
    verified,
    status,
    verifiedBy: optionalString(data.verifiedBy, 'prescription.verifiedBy'),
    verifiedAt: optionalString(data.verifiedAt, 'prescription.verifiedAt'),
    reviewerNotes: optionalString(data.reviewerNotes, 'prescription.reviewerNotes'),
    medications: data.medications.map((med, idx) => validateMedicationItem(med, idx)),
    isDemo:
      data.isDemo !== undefined && data.isDemo !== null
        ? assertBoolean(data.isDemo, 'prescription.isDemo')
        : undefined,
  };
}

export function validateTranslatedPlanResponse(data: unknown): TranslatedPlanResponse {
  if (!isPlainObject(data)) {
    throw new ApiServiceError('API contract error: translation response must be an object.');
  }
  if (!Array.isArray(data.medications)) {
    throw new ApiServiceError('API contract error: translation.medications must be an array.');
  }
  const verified = assertBoolean(data.verified, 'translation.verified');
  const status = assertVerificationStatus(data.status, 'translation.status');
  if (!verified || status !== 'verified') {
    throw new ApiServiceError(
      'Safety contract violation: translated plan must be verified=true and status="verified".'
    );
  }

  return {
    prescriptionId: assertString(data.prescriptionId, 'translation.prescriptionId'),
    language: assertLanguage(data.language, 'translation.language'),
    verified,
    status,
    medications: data.medications.map((med, idx) => validateMedicationItem(med, idx)),
  };
}

export function validateAudioGuidanceResponse(data: unknown): AudioGuidanceResponse {
  if (!isPlainObject(data)) {
    throw new ApiServiceError('API contract error: audio response must be an object.');
  }
  const audioUrlRaw = data.audioUrl;
  let audioUrl: string | null = null;
  if (audioUrlRaw !== null && audioUrlRaw !== undefined) {
    audioUrl = assertString(audioUrlRaw, 'audio.audioUrl');
  }
  const streamUrl = optionalString(data.streamUrl, 'audio.streamUrl') ?? null;
  return {
    prescriptionId: assertString(data.prescriptionId, 'audio.prescriptionId'),
    medicationId: optionalString(data.medicationId, 'audio.medicationId'),
    language: assertLanguage(data.language, 'audio.language'),
    languageCode: optionalString(data.languageCode, 'audio.languageCode'),
    transcript: assertString(data.transcript, 'audio.transcript'),
    audioUrl,
    streamUrl,
    isPlaceholderAudio: assertBoolean(
      data.isPlaceholderAudio,
      'audio.isPlaceholderAudio'
    ),
    provider: optionalString(data.provider, 'audio.provider'),
    model: optionalString(data.model, 'audio.model'),
    durationMs:
      data.durationMs !== undefined && data.durationMs !== null
        ? assertNumber(data.durationMs, 'audio.durationMs')
        : undefined,
    requestId: optionalString(data.requestId, 'audio.requestId'),
    cached:
      data.cached !== undefined && data.cached !== null
        ? assertBoolean(data.cached, 'audio.cached')
        : undefined,
    success:
      data.success !== undefined && data.success !== null
        ? assertBoolean(data.success, 'audio.success')
        : undefined,
  };
}

export function validateCaregiverOverviewResponse(
  data: unknown
): CaregiverOverviewResponse {
  if (!isPlainObject(data)) {
    throw new ApiServiceError(
      'API contract error: caregiver overview response must be an object.'
    );
  }
  if (!Array.isArray(data.patients) || !Array.isArray(data.prescriptions)) {
    throw new ApiServiceError(
      'API contract error: caregiver overview must include patients and prescriptions arrays.'
    );
  }

  const patients: CaregiverPatientRecord[] = data.patients.map((item, idx) => {
    const p = `patients[${idx}]`;
    if (!isPlainObject(item)) {
      throw new ApiServiceError(`API contract error: "${p}" must be an object.`);
    }
    if (!Array.isArray(item.prescriptionIds)) {
      throw new ApiServiceError(
        `API contract error: "${p}.prescriptionIds" must be an array.`
      );
    }
    return {
      id: assertString(item.id, `${p}.id`),
      name: assertString(item.name, `${p}.name`),
      age: assertNumber(item.age ?? 0, `${p}.age`),
      relationLabel: assertString(item.relationLabel ?? '', `${p}.relationLabel`),
      preferredLanguage: assertLanguage(item.preferredLanguage, `${p}.preferredLanguage`),
      caregiverName: assertString(item.caregiverName ?? '', `${p}.caregiverName`),
      prescriptionIds: item.prescriptionIds.map((rxId, j) =>
        assertString(rxId, `${p}.prescriptionIds[${j}]`)
      ),
      lastVisitDate: assertString(item.lastVisitDate ?? '', `${p}.lastVisitDate`),
    };
  });

  const prescriptions = data.prescriptions.map((rx) => validatePrescriptionRecord(rx));
  return { patients, prescriptions };
}
