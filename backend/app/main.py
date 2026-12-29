"""FastAPI entrypoint for TripMotion AI."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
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
from app.core.security import SecurityMiddleware
from app.services.audio_service import ensure_builtin_tracks
from app.services.stabilization import detect_available_filters
from app.services.storage_cleanup import cleanup_stale_files, get_storage_status


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s v%s", settings.app_name, settings.app_version)
    ensure_builtin_tracks()
    cleanup_stale_files()
    filters = detect_available_filters()
    logger.info("FFmpeg stabilization filters: %s", filters)
    logger.info("Studio token auth enabled: %s", bool(settings.access_token.strip()))
    yield
    logger.info("Shutting down %s", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="AI-Powered Travel Reel & Instagram Story Creator",
    lifespan=lifespan,
)

app.add_middleware(SecurityMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=settings.cors_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Public built-in royalty-free music assets
app.mount("/assets", StaticFiles(directory=str(settings.assets_dir)), name="assets")


# Authenticated, path-traversal-safe media file serving
@app.get("/media/{file_path:path}")
def serve_protected_media(file_path: str):
    root = settings.data_dir.resolve()
    candidate = (root / file_path).resolve()
    if not str(candidate).startswith(str(root)) or not candidate.is_file():
        raise HTTPException(status_code=404, detail="Media file not found")
    return FileResponse(path=str(candidate))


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
        "auth_required": bool(settings.access_token.strip()),
        "stabilization_filters": detect_available_filters(),
    }


@app.get("/api/storage/status")
def storage_status() -> dict:
    return get_storage_status()
