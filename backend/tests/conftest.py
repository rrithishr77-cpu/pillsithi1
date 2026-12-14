"""Pytest fixtures for PillSathi backend tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        app_env="test",
        log_json=False,
        local_upload_dir=tmp_path / "uploads",
        enable_synthetic_demo_data=True,
        vision_provider="auto",
        translation_provider="auto",
        voice_provider="auto",
        gemini_api_key="",
        sarvam_api_key="",
        elevenlabs_api_key="",
        supabase_url="",
        supabase_anon_key="",
        supabase_service_role_key="",
    )


@pytest.fixture()
def client(test_settings: Settings) -> TestClient:
    app = create_app(test_settings)
    with TestClient(app) as test_client:
        yield test_client
