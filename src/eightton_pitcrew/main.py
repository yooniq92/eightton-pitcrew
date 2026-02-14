"""Eightton Pitcrew - FastAPI Application."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from eightton_pitcrew.config import settings

# Configure logging
logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan."""
    print(
        "\033[33m"
        "\n"
        "  ██████╗ ██╗████████╗ ██████╗██████╗ ███████╗██╗    ██╗\n"
        "  ██╔══██╗██║╚══██╔══╝██╔════╝██╔══██╗██╔════╝██║    ██║\n"
        "  ██████╔╝██║   ██║   ██║     ██████╔╝█████╗  ██║ █╗ ██║\n"
        "  ██╔═══╝ ██║   ██║   ██║     ██╔══██╗██╔══╝  ██║███╗██║\n"
        "  ██║     ██║   ██║   ╚██████╗██║  ██║███████╗╚███╔███╔╝\n"
        "  ╚═╝     ╚═╝   ╚═╝    ╚═════╝╚═╝  ╚═╝╚══════╝ ╚══╝╚══╝ \n"
        "\033[0m"
        f"\033[90m  v{settings.app_version}  |  Test runner for Eightton\033[0m\n"
        "\033[36m  Quick pit stop, back on the road\033[0m\n"
    )
    logger.info("Starting Pitcrew...")
    yield
    logger.info("Shutting down Pitcrew...")


def create_app() -> FastAPI:
    """Create FastAPI application."""
    from eightton_pitcrew.api import health_router, tests_router

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Pitcrew - Test runner for Eightton. Checks out a branch, runs pytest, and returns structured results.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health_router)
    app.include_router(tests_router)

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "eightton_pitcrew.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )
