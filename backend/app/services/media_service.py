"""Media upload validation, metadata extraction, and thumbnail generation."""

from __future__ import annotations

import json
import mimetypes
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO

from PIL import Image, ImageOps

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
except Exception:
    pass

from app.core.config import settings
from app.core.logging import logger
from app.models.schemas import MediaItem, MediaType
from app.storage.local import storage


def classify_extension(filename: str) -> MediaType | None:
    ext = Path(filename).suffix.lower()
    if ext in settings.allowed_image_extensions:
        return MediaType.PHOTO
    if ext in settings.allowed_video_extensions:
        return MediaType.VIDEO
    return None


def probe_video_metadata(video_path: Path) -> dict:
    """Use ffprobe to extract width, height, duration, fps, and codec info."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height,r_frame_rate,codec_name:format=duration",
        "-of",
        "json",
        str(video_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    if proc.returncode != 0:
        raise ValueError(f"Unsupported or unreadable video file: {proc.stderr.strip()}")
    data = json.loads(proc.stdout or "{}")
    streams = data.get("streams", [])
    if not streams:
        raise ValueError("No video stream found in uploaded file")
    stream = streams[0]
    width = int(stream.get("width") or 0)
    height = int(stream.get("height") or 0)
    fps_raw = str(stream.get("r_frame_rate") or "30/1")
    fps = 30.0
    if "/" in fps_raw:
        num, den = fps_raw.split("/", 1)
        if float(den) > 0:
            fps = round(float(num) / float(den), 2)
    else:
        fps = float(fps_raw)
    duration = float(data.get("format", {}).get("duration") or 0.0)
    return {
        "width": width,
        "height": height,
        "duration": round(duration, 2),
        "fps": fps,
        "codec": stream.get("codec_name", "unknown"),
    }


def generate_photo_thumbnail(source_path: Path, thumb_path: Path) -> tuple[int, int]:
    """Generate a JPEG thumbnail and return (width, height) of the original image."""
    with Image.open(source_path) as img:
        img = ImageOps.exif_transpose(img)
        orig_w, orig_h = img.size
        thumb = img.convert("RGB")
        thumb.thumbnail((480, 480), Image.Resampling.LANCZOS)
        thumb.save(thumb_path, format="JPEG", quality=85)
    return orig_w, orig_h


def generate_video_thumbnail(video_path: Path, thumb_path: Path, duration: float) -> None:
    """Extract a representative frame from the video as a JPEG thumbnail."""
    seek_time = min(max(duration * 0.25, 0.2), max(duration - 0.1, 0.0)) if duration > 0.3 else 0.0
    cmd = [
        "ffmpeg",
        "-y",
        "-ss",
        f"{seek_time:.2f}",
        "-i",
        str(video_path),
        "-vframes",
        "1",
        "-vf",
        "scale='min(480,iw)':-2",
        "-q:v",
        "3",
        str(thumb_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
    if proc.returncode != 0 or not thumb_path.exists():
        logger.warning("Thumbnail extraction fallback at 0s for %s", video_path.name)
        fallback_cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(video_path),
            "-vframes",
            "1",
            "-vf",
            "scale='min(480,iw)':-2",
            str(thumb_path),
        ]
        subprocess.run(fallback_cmd, capture_output=True, text=True, timeout=25)


def ingest_uploaded_media(
    project_id: str,
    filename: str,
    stream: BinaryIO,
    file_size: int,
) -> MediaItem:
    """Validate, store original untouched, extract metadata, and generate thumbnail."""
    if file_size > settings.max_upload_file_bytes:
        raise ValueError(f"File '{filename}' exceeds max upload size of {settings.max_upload_file_bytes // (1024*1024)}MB")

    media_type = classify_extension(filename)
    if media_type is None:
        raise ValueError(f"Unsupported file extension for '{filename}'")

    media_id = str(uuid.uuid4())
    saved_path = storage.save_original(project_id, media_id, filename, stream)

    actual_size = saved_path.stat().st_size
    if actual_size == 0:
        saved_path.unlink(missing_ok=True)
        raise ValueError(f"Uploaded file '{filename}' is empty")

    mime_type, _ = mimetypes.guess_type(filename)
    mime_type = mime_type or ("image/jpeg" if media_type == MediaType.PHOTO else "video/mp4")

    thumb_path = storage.get_derived_path(project_id, "thumbnails", f"{media_id}.jpg")
    width = 0
    height = 0
    duration: float | None = None
    fps: float | None = None

    try:
        if media_type == MediaType.PHOTO:
            width, height = generate_photo_thumbnail(saved_path, thumb_path)
        else:
            meta = probe_video_metadata(saved_path)
            width = meta["width"]
            height = meta["height"]
            duration = meta["duration"]
            fps = meta["fps"]
            generate_video_thumbnail(saved_path, thumb_path, duration or 0.0)
    except Exception as exc:
        saved_path.unlink(missing_ok=True)
        thumb_path.unlink(missing_ok=True)
        raise ValueError(f"Failed to process '{filename}': {exc}") from exc

    return MediaItem(
        id=media_id,
        project_id=project_id,
        filename=Path(filename).name,
        media_type=media_type,
        mime_type=mime_type,
        file_size=actual_size,
        width=width,
        height=height,
        duration=duration,
        fps=fps,
        original_path=str(saved_path),
        original_url=storage.to_public_url(saved_path),
        thumbnail_url=storage.to_public_url(thumb_path) if thumb_path.exists() else None,
        created_at=datetime.now(timezone.utc).isoformat(),
    )
