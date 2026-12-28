from fastapi import APIRouter

from app import __version__
from app.schemas.health import HealthResponse

# No /api/v1 prefix: the design doc puts this one at /health.
router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Says the app is running. It does not check the database or the models."""
    return HealthResponse(service="p4-rag-assistant", version=__version__)
