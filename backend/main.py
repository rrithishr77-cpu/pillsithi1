"""FastAPI application entry point for the PillSathi backend."""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from pathlib import Path
import sys

# Ensure repository root is importable when running `uvicorn main:app` from `backend/`.
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.config import Settings, configure_logging, get_settings
from backend.dependencies import build_container
from backend.exceptions import PillSathiError
from backend.routes import (
    audio_router,
    prescriptions_router,
    translation_router,
    upload_router,
    verification_router,
)
from backend.schemas.prescription import HealthCheckResponse

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the PillSathi FastAPI application."""
    cfg = settings or get_settings()
    configure_logging(cfg)

    application = FastAPI(
        title="PillSathi Healthcare Accessibility API",
        version="0.1.0",
        description=(
            "Clinician-verified prescription extraction, localization, and spoken "
            "medication guidance backend."
        ),
    )

    application.state.container = build_container(cfg)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def structured_request_logging(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        logger.info(
            "HTTP request processed",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response

    @application.exception_handler(PillSathiError)
    async def handle_pillsathi_error(_request: Request, exc: PillSathiError) -> JSONResponse:
        logger.warning(
            "Domain error raised",
            extra={
                "error_code": exc.error_code,
                "status_code": exc.status_code,
                "provider": exc.provider,
                "detail": exc.message,
            },
        )
        content: dict[str, object] = {
            "detail": exc.message,
            "errorCode": exc.error_code,
        }
        if exc.provider:
            content["provider"] = exc.provider
        return JSONResponse(status_code=exc.status_code, content=content)

    @application.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server exception", extra={"error": str(exc)})
        return JSONResponse(
            status_code=500,
            content={
                "detail": "An unexpected internal server error occurred.",
                "errorCode": "internal_server_error",
            },
        )

    @application.get("/health", response_model=HealthCheckResponse, tags=["Health"])
    @application.get("/api/health", response_model=HealthCheckResponse, tags=["Health"])
    async def health_check(request: Request) -> HealthCheckResponse:
        container = request.app.state.container
        repo_ok = await container.repository.ping()
        return HealthCheckResponse(
            status="ok" if repo_ok else "degraded",
            service=container.settings.app_name,
            mode="api",
            timestamp=datetime.now(timezone.utc).isoformat(),
            supabaseConfigured=container.settings.supabase_enabled,
        )

    application.include_router(upload_router)
    application.include_router(prescriptions_router)
    application.include_router(verification_router)
    application.include_router(translation_router)
    application.include_router(audio_router)

    return application


app = create_app()
