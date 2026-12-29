"""FastAPI entrypoint for TripMotion AI."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api import (
    routes_analysis,
    routes_export,
    routes_media,
    routes_projects,
    routes_stabilize,
    routes_studio,
)
from app.core.config import settings
from app.core.logging import logger
from app.services.audio_service import ensure_builtin_tracks
from app.services.stabilization import detect_available_filters


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s v%s", settings.app_name, settings.app_version)
    ensure_builtin_tracks()
    filters = detect_available_filters()
    logger.info("FFmpeg stabilization filters: %s", filters)
    yield
    logger.info("Shutting down %s", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="AI-Powered Travel Reel & Instagram Story Creator",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static media & built-in music assets
app.mount("/media", StaticFiles(directory=str(settings.data_dir)), name="media")
app.mount("/assets", StaticFiles(directory=str(settings.assets_dir)), name="assets")

app.include_router(routes_projects.router)
app.include_router(routes_media.router)
app.include_router(routes_analysis.router)
app.include_router(routes_stabilize.router)
app.include_router(routes_studio.router)
app.include_router(routes_export.router)


@app.get("/api/health")
def health_check() -> dict:
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "stabilization_filters": detect_available_filters(),
    }
