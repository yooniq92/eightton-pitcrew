"""Health check endpoint."""

from fastapi import APIRouter

from eightton_pitcrew.config import settings
from eightton_pitcrew.models.schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """서버 상태 확인."""
    return HealthResponse(status="healthy", version=settings.app_version)
