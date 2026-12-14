import axios from 'axios';
import { DEMO_CONFIG } from '@/src/config/demoConfig';
import { ApiServiceError, parseApiError } from '@/src/lib/validation';
import {
  AudioGuidanceResponse,
  GenerateAudioRequest,
  HealthCheckResponse,
  LanguageCode,
  MedicationItem,
  PrescriptionRecord,
  TranslatedPlanResponse,
  UploadPrescriptionRequest,
  UploadPrescriptionResponse,
  VerificationConfirmRequest,
  isPrescriptionApproved,
} from '@/src/types/prescription';
import {
  DEMO_SYNTHETIC_PRESCRIPTION,
  INITIAL_PRESCRIPTIONS,
  SAMPLE_RX_IMAGE_DISCHARGE,
  SAMPLE_RX_IMAGE_HANDWRITTEN,
} from '@/src/data/mockPrescriptions';
import { getLocalizedMedicationContent } from '@/src/data/translations';

/**
 * Single typed Axios API client configured via VITE_API_BASE_URL.
 * Exact planned FastAPI routes:
 *  - GET  /api/health
 *  - POST /api/prescriptions/upload
 *  - POST /api/prescriptions/{id}/extract
 *  - GET  /api/prescriptions/{id}
 *  - POST /api/prescriptions/{id}/verify
 *  - POST /api/prescriptions/{id}/translate
 *  - POST /api/prescriptions/{id}/audio
 *  - GET  /api/prescriptions/{id}/plan
 *
 * No Gemini, Sarvam, or ElevenLabs API keys are ever referenced in frontend code.
 */
export const apiClient = axios.create({
  baseURL: DEMO_CONFIG.apiBaseUrl,
  timeout: 20000,
  headers: {
    'Content-Type': 'application/json',
  },
});

const delay = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

// In-memory demo store for explicit demo mode uploads before verification
const demoUploadRegistry = new Map<string, UploadPrescriptionRequest>();

/**
 * 1. Health Check — GET /api/health
 */
export async function checkHealth(): Promise<HealthCheckResponse> {
  if (!DEMO_CONFIG.isExplicitDemoEnabled) {
    try {
      const response = await apiClient.get<HealthCheckResponse>('/api/health');
      return response.data;
    } catch (error) {
      throw parseApiError(error);
    }
  }

  await delay(80);
  return {
    status: 'ok',
    service: 'pillsathi-demo-mode',
    mode: 'demo',
    timestamp: new Date().toISOString(),
  };
}

/**
 * 2. Prescription Upload — POST /api/prescriptions/upload
 */
export async function uploadPrescription(
  payload: UploadPrescriptionRequest,
  onProgress?: (percent: number) => void
): Promise<UploadPrescriptionResponse> {
  if (!DEMO_CONFIG.isExplicitDemoEnabled) {
    try {
      const formData = new FormData();
      if (payload.file) {
        formData.append('file', payload.file);
      }
      formData.append('file_name', payload.fileName);
      formData.append('preferred_language', payload.preferredLanguage);
      if (payload.patientName?.trim()) {
        formData.append('patient_name', payload.patientName.trim());
      }
      if (payload.sampleKey) {
        formData.append('sample_key', payload.sampleKey);
      }

      const response = await apiClient.post<UploadPrescriptionResponse>(
        '/api/prescriptions/upload',
        formData,
        {
          headers: { 'Content-Type': 'multipart/form-data' },
          onUploadProgress: (evt) => {
            if (evt.total && onProgress) {
              onProgress(Math.round((evt.loaded / evt.total) * 100));
            }
          },
        }
      );

      return {
        ...response.data,
        verified: false,
        status: 'pending_verification',
      };
    } catch (error) {
      throw parseApiError(error);
    }
  }

  // Explicit demo mode upload simulation
  for (const pct of [25, 60, 100]) {
    await delay(140);
    onProgress?.(pct);
  }

  const id = `rx-upload-${Date.now().toString().slice(-5)}`;
  demoUploadRegistry.set(id, payload);

  return {
    id,
    fileName: payload.fileName,
    imageUrl: payload.previewUrl,
    preferredLanguage: payload.preferredLanguage,
    patientName: payload.patientName,
    verified: false,
    status: 'pending_verification',
    sampleKey: payload.sampleKey,
  };
}

/**
 * 3. Prescription Extraction — POST /api/prescriptions/{id}/extract
 */
export async function extractPrescription(
  prescriptionId: string
): Promise<PrescriptionRecord> {
  if (!DEMO_CONFIG.isExplicitDemoEnabled) {
    try {
      const response = await apiClient.post<PrescriptionRecord>(
        `/api/prescriptions/${encodeURIComponent(prescriptionId)}/extract`
      );
      return {
        ...response.data,
        verified: false,
        status: response.data.status || 'pending_verification',
      };
    } catch (error) {
      throw parseApiError(error);
    }
  }

  // Explicit demo mode extraction simulation
  await delay(420);
  const uploadPayload = demoUploadRegistry.get(prescriptionId);
  const fileName = uploadPayload?.fileName || 'Sample_Prescription.jpg';
  const isDischarge =
    uploadPayload?.sampleKey === 'rx_discharge' ||
    fileName.toLowerCase().includes('discharge');

  const nowStr = new Date().toISOString().slice(0, 16).replace('T', ' ');

  if (isDischarge) {
    return {
      id: prescriptionId,
      patientId: 'pat-new',
      patientName:
        uploadPayload?.patientName?.trim() || 'Uploaded Patient Record',
      patientAge: 62,
      preferredLanguage: uploadPayload?.preferredLanguage || 'ta',
      prescribedBy: 'Dr. Emily R. Hayes',
      clinicName: 'Cityside Community Hospital',
      prescriptionDate: new Date().toISOString().slice(0, 10),
      uploadedAt: nowStr,
      imageUrl: uploadPayload?.previewUrl || SAMPLE_RX_IMAGE_DISCHARGE,
      imageLabel: fileName,
      verified: false,
      status: 'pending_verification',
      medications: [
        {
          id: `${prescriptionId}-med-1`,
          medicineName: 'Amoxicillin',
          strength: '500 mg',
          dosage: '1 capsule',
          frequency: 'Every 8 hours (3 times daily)',
          timing: 'Morning, Afternoon, Night',
          schedule: {
            morning: { enabled: true, pillCount: 1, label: '1 capsule' },
            afternoon: { enabled: true, pillCount: 1, label: '1 capsule' },
            night: { enabled: true, pillCount: 1, label: '1 capsule' },
          },
          foodInstruction: 'unspecified',
          durationDays: 7,
          specialInstructions: 'Complete full course of antibiotics.',
          pillShape: 'capsule',
          pillColor: '#FCA5A5',
          uncertainty: {
            medicineName: { level: 'high' },
            strength: { level: 'high' },
            dosage: { level: 'high' },
            frequency: { level: 'high' },
            timing: { level: 'high' },
            foodInstruction: {
              level: 'uncertain',
              note: 'Food instruction was not printed. Pharmacist review required.',
            },
            durationDays: { level: 'high' },
          },
          localized: {},
        },
        {
          id: `${prescriptionId}-med-2`,
          medicineName: 'Paracetamol',
          strength: '650 mg',
          dosage: '1 tablet',
          frequency: 'Every 4–6 hours as needed',
          timing: 'As needed for fever or pain',
          schedule: {
            morning: { enabled: false, pillCount: 0, label: '' },
            afternoon: { enabled: false, pillCount: 0, label: '' },
            night: { enabled: false, pillCount: 0, label: '' },
          },
          foodInstruction: 'after_food',
          durationDays: null,
          specialInstructions: 'Maximum 4 grams in 24 hours.',
          pillShape: 'oval',
          pillColor: '#FFFFFF',
          uncertainty: {
            medicineName: { level: 'high' },
            strength: { level: 'high' },
            dosage: { level: 'high' },
            frequency: {
              level: 'uncertain',
              note: 'As-needed schedule. Confirm fixed vs. symptom-based timing.',
            },
            timing: {
              level: 'missing',
              note: 'No fixed time of day stated. Do not invent morning/night schedule.',
            },
            foodInstruction: { level: 'high' },
            durationDays: {
              level: 'missing',
              note: 'Duration omitted on original prescription.',
            },
          },
          localized: {},
        },
      ],
    };
  }

  return {
    id: prescriptionId,
    patientId: 'pat-new',
    patientName:
      uploadPayload?.patientName?.trim() || 'Uploaded Patient Record',
    patientAge: 64,
    preferredLanguage: uploadPayload?.preferredLanguage || 'ta',
    prescribedBy: 'Dr. Elizabeth Harper, MD',
    clinicName: 'Oakwood Medical Clinic',
    prescriptionDate: new Date().toISOString().slice(0, 10),
    uploadedAt: nowStr,
    imageUrl: uploadPayload?.previewUrl || SAMPLE_RX_IMAGE_HANDWRITTEN,
    imageLabel: fileName,
    verified: false,
    status: 'pending_verification',
    medications: structuredClone(DEMO_SYNTHETIC_PRESCRIPTION.medications).map(
      (med, idx) => ({
        ...med,
        id: `${prescriptionId}-med-${idx + 1}`,
      })
    ),
  };
}

/**
 * 4. Fetch Prescription — GET /api/prescriptions/{id}
 */
export async function fetchPrescription(
  prescriptionId: string
): Promise<PrescriptionRecord> {
  if (!DEMO_CONFIG.isExplicitDemoEnabled) {
    try {
      const response = await apiClient.get<PrescriptionRecord>(
        `/api/prescriptions/${encodeURIComponent(prescriptionId)}`
      );
      return response.data;
    } catch (error) {
      throw parseApiError(error);
    }
  }

  await delay(140);
  const all = [...INITIAL_PRESCRIPTIONS, DEMO_SYNTHETIC_PRESCRIPTION];
  const found = all.find((rx) => rx.id === prescriptionId);
  if (!found) {
    throw new ApiServiceError(`Prescription "${prescriptionId}" not found.`, {
      statusCode: 404,
    });
  }
  return structuredClone(found);
}

/**
 * 5. Save Verification — POST /api/prescriptions/{id}/verify
 */
export async function verifyPrescription(
  prescriptionId: string,
  payload: VerificationConfirmRequest,
  demoBaseRecord?: PrescriptionRecord
): Promise<PrescriptionRecord> {
  if (!payload.confirmed) {
    throw new ApiServiceError(
      'Explicit human confirmation is required before marking a prescription as verified.',
      { statusCode: 400 }
    );
  }

  if (!DEMO_CONFIG.isExplicitDemoEnabled) {
    try {
      const response = await apiClient.post<PrescriptionRecord>(
        `/api/prescriptions/${encodeURIComponent(prescriptionId)}/verify`,
        payload
      );
      return response.data;
    } catch (error) {
      throw parseApiError(error);
    }
  }

  await delay(300);
  const base =
    demoBaseRecord ||
    [...INITIAL_PRESCRIPTIONS, DEMO_SYNTHETIC_PRESCRIPTION].find(
      (rx) => rx.id === prescriptionId
    );

  if (!base) {
    throw new ApiServiceError(`Prescription "${prescriptionId}" not found.`, {
      statusCode: 404,
    });
  }

  const resolvedMeds: MedicationItem[] = payload.medications.map((med) => ({
    ...med,
    uncertainty: {
      medicineName: { level: 'high' },
      strength: { level: 'high' },
      dosage: { level: 'high' },
      frequency: { level: 'high' },
      timing: { level: 'high' },
      foodInstruction: { level: 'high' },
      durationDays: med.durationDays
        ? { level: 'high' }
        : {
            level: 'missing',
            note: 'As needed / clinician confirmed open duration',
          },
    },
  }));

  return {
    ...base,
    verified: true,
    status: 'verified',
    verifiedBy: payload.verifiedBy.trim() || 'Clinical Reviewer',
    verifiedAt: new Date().toISOString().slice(0, 16).replace('T', ' '),
    reviewerNotes: payload.reviewerNotes.trim(),
    medications: resolvedMeds,
  };
}

/**
 * 6. Translate Verified Instructions — POST /api/prescriptions/{id}/translate
 */
export async function translatePrescription(
  prescriptionId: string,
  language: LanguageCode,
  demoRecord?: PrescriptionRecord
): Promise<TranslatedPlanResponse> {
  if (!DEMO_CONFIG.isExplicitDemoEnabled) {
    try {
      const response = await apiClient.post<TranslatedPlanResponse>(
        `/api/prescriptions/${encodeURIComponent(prescriptionId)}/translate`,
        { language }
      );
      return response.data;
    } catch (error) {
      throw parseApiError(error);
    }
  }

  await delay(160);
  const target =
    demoRecord ||
    [...INITIAL_PRESCRIPTIONS, DEMO_SYNTHETIC_PRESCRIPTION].find(
      (rx) => rx.id === prescriptionId
    );

  if (!target) {
    throw new ApiServiceError(`Prescription "${prescriptionId}" not found.`, {
      statusCode: 404,
    });
  }

  if (!isPrescriptionApproved(target)) {
    throw new ApiServiceError(
      'Only verified prescriptions (verified=true, status="verified") can be translated into a patient plan.',
      { statusCode: 403 }
    );
  }

  const translatedMeds = target.medications.map((med) => ({
    ...med,
    localized: {
      ...med.localized,
      [language]: getLocalizedMedicationContent(med, language),
    },
  }));

  return {
    prescriptionId: target.id,
    language,
    verified: target.verified,
    status: target.status,
    medications: translatedMeds,
  };
}

/**
 * 7. Generate Audio — POST /api/prescriptions/{id}/audio
 */
export async function generateAudio(
  prescriptionId: string,
  payload: GenerateAudioRequest,
  demoRecord?: PrescriptionRecord
): Promise<AudioGuidanceResponse> {
  if (!DEMO_CONFIG.isExplicitDemoEnabled) {
    try {
      const response = await apiClient.post<AudioGuidanceResponse>(
        `/api/prescriptions/${encodeURIComponent(prescriptionId)}/audio`,
        payload
      );
      return response.data;
    } catch (error) {
      throw parseApiError(error);
    }
  }

  await delay(150);
  const target =
    demoRecord ||
    [...INITIAL_PRESCRIPTIONS, DEMO_SYNTHETIC_PRESCRIPTION].find(
      (rx) => rx.id === prescriptionId
    );

  if (!target) {
    throw new ApiServiceError(`Prescription "${prescriptionId}" not found.`, {
      statusCode: 404,
    });
  }

  if (!isPrescriptionApproved(target)) {
    throw new ApiServiceError(
      'Audio guidance can only be generated for verified medication plans.',
      { statusCode: 403 }
    );
  }

  const transcript =
    payload.text ||
    (payload.medicationId
      ? (() => {
          const med = target.medications.find(
            (m) => m.id === payload.medicationId
          );
          return med ? buildSpokenSentence(med, payload.language) : '';
        })()
      : target.medications
          .map(
            (m, idx) => `${idx + 1}. ${buildSpokenSentence(m, payload.language)}`
          )
          .join(' '));

  return {
    prescriptionId,
    medicationId: payload.medicationId,
    language: payload.language,
    transcript,
    audioUrl: null,
    isPlaceholderAudio: true,
  };
}

/**
 * 8. Fetch Patient Medication Plan — GET /api/prescriptions/{id}/plan
 */
export async function fetchPatientMedicationPlan(
  prescriptionId: string,
  demoRecord?: PrescriptionRecord
): Promise<PrescriptionRecord> {
  if (!DEMO_CONFIG.isExplicitDemoEnabled) {
    try {
      const response = await apiClient.get<PrescriptionRecord>(
        `/api/prescriptions/${encodeURIComponent(prescriptionId)}/plan`
      );
      if (!isPrescriptionApproved(response.data)) {
        throw new ApiServiceError(
          'Patient medication plan requires verified=true and status="verified".',
          { statusCode: 403 }
        );
      }
      return response.data;
    } catch (error) {
      throw parseApiError(error);
    }
  }

  await delay(140);
  const target =
    demoRecord ||
    [...INITIAL_PRESCRIPTIONS, DEMO_SYNTHETIC_PRESCRIPTION].find(
      (rx) => rx.id === prescriptionId
    );

  if (!target) {
    throw new ApiServiceError(`Prescription "${prescriptionId}" not found.`, {
      statusCode: 404,
    });
  }

  if (!isPrescriptionApproved(target)) {
    throw new ApiServiceError(
      'Medication plan requires verified=true and status="verified".',
      { statusCode: 403 }
    );
  }

  return target;
}

export function buildSpokenSentence(
  med: MedicationItem,
  language: LanguageCode
): string {
  return getLocalizedMedicationContent(med, language).spokenScript;
}
