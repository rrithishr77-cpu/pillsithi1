"""Standalone live Tamil TTS verification script (independent of prescription extraction)."""

from __future__ import annotations

import asyncio
import base64
from pathlib import Path
import sys
import time

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from backend.config import get_settings
from backend.exceptions import ProviderUnavailableError
from backend.services.narration import sanitize_custom_narration
from backend.services.voice import SarvamVoiceProvider

STANDALONE_TAMIL_SENTENCE = (
    "வணக்கம். இந்த மருந்தை தினமும் இரண்டு முறை உணவுக்குப் பிறகு எடுத்துக்கொள்ளுங்கள். "
    "மருத்துவர் கூறிய காலம் வரை மருந்தைத் தொடர்ந்து எடுத்துக்கொள்ளுங்கள்."
)


async def run_standalone_tamil_tts(output_path: Path | None = None) -> int:
    settings = get_settings()
    validated_text = sanitize_custom_narration(STANDALONE_TAMIL_SENTENCE, "ta")
    provider = SarvamVoiceProvider(settings)

    print(f"Model: {settings.sarvam_tts_model}")
    print(f"Speaker: {provider.resolve_speaker('ta')}")
    print("Language Code: ta-IN")
    print(f"Validated Tamil text chars: {len(validated_text)}")

    started = time.perf_counter()
    try:
        response = await provider.synthesize(
            prescription_id="standalone-tamil-test",
            medication_id=None,
            language="ta",
            transcript=validated_text,
        )
    except ProviderUnavailableError as exc:
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        print(
            f"FAILED ({elapsed_ms} ms): provider={exc.provider}, "
            f"upstream_status={exc.upstream_status_code}, request_id={exc.request_id}, "
            f"retryable={exc.retryable}, detail={exc.message}"
        )
        return 1

    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    assert response.audioUrl is not None and "," in response.audioUrl
    header, b64_data = response.audioUrl.split(",", 1)
    audio_bytes = base64.b64decode(b64_data)

    ext = "wav" if "wav" in header else "mp3"
    target = output_path or (Path(__file__).resolve().parent / f"tamil_standalone_test.{ext}")
    target.write_bytes(audio_bytes)

    print(
        f"SUCCESS ({elapsed_ms} ms): provider={response.provider}, model={response.model}, "
        f"languageCode={response.languageCode}, requestId={response.requestId}, "
        f"bytes={len(audio_bytes)}, saved={target}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run_standalone_tamil_tts()))
