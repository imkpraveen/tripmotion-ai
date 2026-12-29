"""Automatic storage quota & temporary file cleanup for zero-cost ephemeral hosting."""

from __future__ import annotations

import shutil
import time
from pathlib import Path

from app.core.config import settings
from app.core.logging import logger


def get_dir_size_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


def get_storage_status() -> dict:
    used_bytes = get_dir_size_bytes(settings.data_dir)
    used_mb = round(used_bytes / (1024 * 1024), 2)
    max_mb = settings.max_storage_mb
    return {
        "used_mb": used_mb,
        "max_mb": max_mb,
        "usage_pct": round(min(100.0, (used_mb / max(1, max_mb)) * 100.0), 1),
        "cleanup_ttl_hours": settings.cleanup_ttl_hours,
    }


def cleanup_stale_files() -> dict:
    """Remove abandoned chunked upload sessions and expired derived artifacts if over TTL or quota."""
    removed_files = 0
    freed_bytes = 0
    now = time.time()
    ttl_sec = settings.cleanup_ttl_hours * 3600

    # 1. Clean abandoned tmp_uploads older than 2 hours
    tmp_root = settings.data_dir / "tmp_uploads"
    if tmp_root.exists():
        for entry in tmp_root.iterdir():
            try:
                if now - entry.stat().st_mtime > 7200:
                    freed_bytes += get_dir_size_bytes(entry)
                    shutil.rmtree(entry, ignore_errors=True)
                    removed_files += 1
            except Exception:
                continue

    # 2. If total usage exceeds max_storage_mb, prune oldest derived previews/exports first (never originals first)
    used_mb = get_dir_size_bytes(settings.data_dir) / (1024 * 1024)
    if used_mb > settings.max_storage_mb:
        derived_files: list[Path] = []
        projects_dir = settings.data_dir / "projects"
        if projects_dir.exists():
            for cat in ("previews", "exports", "stabilized"):
                derived_files.extend(projects_dir.glob(f"*/{cat}/*"))
        derived_files.sort(key=lambda p: p.stat().st_mtime if p.exists() else 0)
        for f in derived_files:
            if not f.is_file():
                continue
            if (now - f.stat().st_mtime > ttl_sec) or (
                get_dir_size_bytes(settings.data_dir) / (1024 * 1024) > settings.max_storage_mb
            ):
                sz = f.stat().st_size
                f.unlink(missing_ok=True)
                removed_files += 1
                freed_bytes += sz

    if removed_files > 0:
        logger.info("Storage cleanup removed %d item(s), freed %.2f MB", removed_files, freed_bytes / (1024 * 1024))
    return {"removed_items": removed_files, "freed_mb": round(freed_bytes / (1024 * 1024), 2)}
