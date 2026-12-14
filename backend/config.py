"""Centralized configuration and structured logging for the PillSathi backend."""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, Field

BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR / ".env", override=False)


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_csv(value: str | None, default: list[str]) -> list[str]:
    if not value or not value.strip():
        return default
    return [item.strip() for item in value.split(",") if item.strip()]


class Settings(BaseModel):
    """Typed, centralized application settings loaded from environment variables."""

    app_name: str = Field(default_factory=lambda: os.getenv("APP_NAME", "pillsathi-api"))
    app_env: str = Field(default_factory=lambda: os.getenv("APP_ENV", "development"))
    debug: bool = Field(default_factory=lambda: _parse_bool(os.getenv("DEBUG"), False))
    log_level: str = Field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO").upper())
    log_json: bool = Field(default_factory=lambda: _parse_bool(os.getenv("LOG_JSON"), True))
    host: str = Field(default_factory=lambda: os.getenv("HOST", "0.0.0.0"))
    port: int = Field(default_factory=lambda: int(os.getenv("PORT", "8000")))

    cors_origins: list[str] = Field(
        default_factory=lambda: _parse_csv(
            os.getenv("CORS_ORIGINS"),
            [
                "http://localhost:3000",
                "http://127.0.0.1:3000",
                "http://localhost:5173",
                "http://127.0.0.1:5173",
            ],
        )
    )

    max_upload_size_bytes: int = Field(
        default_factory=lambda: int(os.getenv("MAX_UPLOAD_SIZE_BYTES", str(10 * 1024 * 1024)))
    )
    min_upload_size_bytes: int = Field(
        default_factory=lambda: int(os.getenv("MIN_UPLOAD_SIZE_BYTES", "1024"))
    )
    local_upload_dir: Path = Field(
        default_factory=lambda: BACKEND_DIR / os.getenv("LOCAL_UPLOAD_DIR", "storage/uploads")
    )

    # Supabase (server-side only)
    supabase_url: str = Field(default_factory=lambda: os.getenv("SUPABASE_URL", "").strip().rstrip("/"))
    supabase_anon_key: str = Field(default_factory=lambda: os.getenv("SUPABASE_ANON_KEY", "").strip())
    supabase_service_role_key: str = Field(
        default_factory=lambda: os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    )
    supabase_storage_bucket: str = Field(
        default_factory=lambda: os.getenv("SUPABASE_STORAGE_BUCKET", "prescriptions").strip()
    )
    supabase_prescriptions_table: str = Field(
        default_factory=lambda: os.getenv("SUPABASE_PRESCRIPTIONS_TABLE", "prescriptions").strip()
    )
    supabase_extractions_table: str = Field(
        default_factory=lambda: os.getenv("SUPABASE_EXTRACTIONS_TABLE", "prescription_extractions").strip()
    )
    supabase_verifications_table: str = Field(
        default_factory=lambda: os.getenv("SUPABASE_VERIFICATIONS_TABLE", "prescription_verifications").strip()
    )

    # AI Provider Settings (strictly server-side)
    vision_provider: Literal["auto", "gemini", "synthetic_demo"] = Field(
        default_factory=lambda: os.getenv("VISION_PROVIDER", "auto").strip().lower()  # type: ignore[arg-type]
    )
    gemini_api_key: str = Field(default_factory=lambda: os.getenv("GEMINI_API_KEY", "").strip())
    gemini_model: str = Field(default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip())

    translation_provider: Literal["auto", "sarvam", "synthetic_demo"] = Field(
        default_factory=lambda: os.getenv("TRANSLATION_PROVIDER", "auto").strip().lower()  # type: ignore[arg-type]
    )
    sarvam_api_key: str = Field(default_factory=lambda: os.getenv("SARVAM_API_KEY", "").strip())
    sarvam_base_url: str = Field(
        default_factory=lambda: os.getenv("SARVAM_BASE_URL", "https://api.sarvam.ai").strip().rstrip("/")
    )

    voice_provider: Literal["auto", "elevenlabs", "sarvam", "placeholder"] = Field(
        default_factory=lambda: os.getenv("VOICE_PROVIDER", "auto").strip().lower()  # type: ignore[arg-type]
    )
    elevenlabs_api_key: str = Field(default_factory=lambda: os.getenv("ELEVENLABS_API_KEY", "").strip())
    elevenlabs_voice_id: str = Field(default_factory=lambda: os.getenv("ELEVENLABS_VOICE_ID", "").strip())
    elevenlabs_base_url: str = Field(
        default_factory=lambda: os.getenv("ELEVENLABS_BASE_URL", "https://api.elevenlabs.io").strip().rstrip("/")
    )

    enable_synthetic_demo_data: bool = Field(
        default_factory=lambda: _parse_bool(os.getenv("ENABLE_SYNTHETIC_DEMO_DATA"), True)
    )
    ai_timeout_seconds: float = Field(
        default_factory=lambda: float(os.getenv("AI_TIMEOUT_SECONDS", "30.0"))
    )

    @property
    def supabase_enabled(self) -> bool:
        return bool(self.supabase_url and (self.supabase_service_role_key or self.supabase_anon_key))

    @property
    def supabase_api_key(self) -> str:
        return self.supabase_service_role_key or self.supabase_anon_key


class StructuredJsonFormatter(logging.Formatter):
    """Formats log records as single-line JSON for observability."""

    _RESERVED_KEYS = {
        "args",
        "asctime",
        "created",
        "exc_info",
        "exc_text",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "module",
        "msecs",
        "message",
        "msg",
        "name",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "stack_info",
        "thread",
        "threadName",
        "taskName",
    }

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key not in self._RESERVED_KEYS and not key.startswith("_"):
                payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str, ensure_ascii=False)


def configure_logging(settings: Settings | None = None) -> None:
    """Configure root logger once using application settings."""
    cfg = settings or get_settings()
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, cfg.log_level, logging.INFO))

    handler = logging.StreamHandler(sys.stdout)
    if cfg.log_json:
        handler.setFormatter(StructuredJsonFormatter())
    else:
        handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
        )

    root_logger.handlers.clear()
    root_logger.addHandler(handler)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
