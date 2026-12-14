"""Domain and provider exceptions for the PillSathi FastAPI backend."""

from __future__ import annotations

from fastapi import status


class PillSathiError(Exception):
    """Base application error mapped to structured HTTP responses."""

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code: str = "internal_error"

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        error_code: str | None = None,
        provider: str | None = None,
        upstream_status_code: int | None = None,
        request_id: str | None = None,
        retryable: bool | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code
        self.provider = provider
        self.upstream_status_code = upstream_status_code
        self.request_id = request_id
        self.retryable = retryable


class PrescriptionNotFoundError(PillSathiError):
    status_code = status.HTTP_404_NOT_FOUND
    error_code = "prescription_not_found"


class VerificationRequiredError(PillSathiError):
    """Raised when an unverified prescription attempts to release patient plans, translations, or audio."""

    status_code = status.HTTP_403_FORBIDDEN
    error_code = "verification_required"


class InvalidPrescriptionStateError(PillSathiError):
    """Raised when an operation is invalid for the prescription's current lifecycle state."""

    status_code = status.HTTP_409_CONFLICT
    error_code = "invalid_prescription_state"


class UploadValidationError(PillSathiError):
    """Raised when uploaded file metadata, format, or size violates server policy."""

    status_code = status.HTTP_400_BAD_REQUEST
    error_code = "upload_validation_error"


class ProviderUnavailableError(PillSathiError):
    """Raised when an external AI or TTS provider is unconfigured, unreachable, or returns an error."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code = "provider_unavailable"


class NarrationValidationError(PillSathiError):
    """Raised when generated or supplied TTS narration is empty, malformed, or unsafe to speak."""

    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    error_code = "narration_validation_error"


class StorageAuthorizationError(PillSathiError):
    """Raised when Supabase Storage/PostgREST rejects an operation due to RLS or invalid server credentials."""

    status_code = status.HTTP_403_FORBIDDEN
    error_code = "storage_authorization_error"


class StorageBucketNotFoundError(PillSathiError):
    """Raised when the configured private Supabase Storage bucket does not exist or is inaccessible."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code = "storage_bucket_not_found"


class RepositoryError(PillSathiError):
    """Raised when persistence or Supabase operations fail."""

    status_code = status.HTTP_502_BAD_GATEWAY
    error_code = "repository_error"
