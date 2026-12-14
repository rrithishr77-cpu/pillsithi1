"""FastAPI route modules for PillSathi."""

from backend.routes.audio import router as audio_router
from backend.routes.prescriptions import router as prescriptions_router
from backend.routes.translation import router as translation_router
from backend.routes.upload import router as upload_router
from backend.routes.verification import router as verification_router

__all__ = [
    "audio_router",
    "prescriptions_router",
    "translation_router",
    "upload_router",
    "verification_router",
]
