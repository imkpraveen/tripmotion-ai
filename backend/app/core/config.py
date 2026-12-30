"""Application configuration for TripMotion AI."""

from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "TripMotion AI"
    app_version: str = "1.0.0"
    debug: bool = False

    # Directories
    base_dir: Path = Path(__file__).resolve().parents[2]
    data_dir: Path = base_dir / "data"
    assets_dir: Path = base_dir / "assets"
    music_dir: Path = assets_dir / "music"

    # Upload limits, storage quota & security
    max_upload_file_bytes: int = 500 * 1024 * 1024  # 500 MB per file
    max_project_files: int = 500
    max_storage_mb: int = 1500  # Free-tier disk safety cap
    cleanup_ttl_hours: int = 24

    allowed_image_extensions: set[str] = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
    allowed_video_extensions: set[str] = {".mp4", ".mov", ".mkv", ".webm"}
    allowed_audio_extensions: set[str] = {".mp3", ".wav", ".m4a", ".aac", ".ogg"}

    # Processing defaults
    shake_threshold: float = 0.30
    blur_threshold: float = 65.0
    duplicate_hamming_threshold: int = 8
    max_reel_clips: int = 36

    # Security & Rate Limiting
    access_token: str = ""  # Set TRIPMOTION_ACCESS_TOKEN to require auth on /api/* and /media/*
    rate_limit_per_minute: int = 180

    # CORS (supports comma-separated env var TRIPMOTION_CORS_ORIGINS)
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
    ]
    cors_origin_regex: str = r"https://.*\.vercel\.app|http://(localhost|127\.0\.0\.1)(:\d+)?"

    model_config = {"env_prefix": "TRIPMOTION_"}


settings = Settings()
settings.data_dir.mkdir(parents=True, exist_ok=True)
settings.music_dir.mkdir(parents=True, exist_ok=True)
