import axios from 'axios';
import { PrescriptionRecord } from '@/src/types/prescription';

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
      return new ApiServiceError(
        'Unable to reach the PillSathi API server. Verify VITE_API_BASE_URL and ensure the FastAPI backend is running.',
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
