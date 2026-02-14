"""Pitcrew API routers."""

from eightton_pitcrew.api.health import router as health_router
from eightton_pitcrew.api.tests import router as tests_router

__all__ = ["health_router", "tests_router"]
