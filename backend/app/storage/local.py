"""Local filesystem implementation of StorageBackend."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import BinaryIO

from app.core.config import settings
from app.storage.base import StorageBackend


class LocalFilesystemStorage(StorageBackend):
    def __init__(self, root_dir: Path | None = None) -> None:
        self.root_dir = (root_dir or settings.data_dir).resolve()
        self.projects_dir = self.root_dir / "projects"
        self.projects_dir.mkdir(parents=True, exist_ok=True)

    def _project_root(self, project_id: str) -> Path:
        safe_id = Path(project_id).name
        p = (self.projects_dir / safe_id).resolve()
        if not str(p).startswith(str(self.projects_dir)):
            raise ValueError("Invalid project path")
        p.mkdir(parents=True, exist_ok=True)
        return p

    def save_original(self, project_id: str, media_id: str, filename: str, stream: BinaryIO) -> Path:
        originals_dir = self._project_root(project_id) / "originals"
        originals_dir.mkdir(parents=True, exist_ok=True)
        safe_name = Path(filename).name
        target = (originals_dir / f"{media_id}_{safe_name}").resolve()
        if not str(target).startswith(str(originals_dir)):
            raise ValueError("Unsafe filename")
        with open(target, "wb") as out:
            shutil.copyfileobj(stream, out, length=1024 * 1024)
        return target

    def get_original_path(self, project_id: str, relative_path: str) -> Path:
        project_root = self._project_root(project_id)
        candidate = (project_root / relative_path).resolve()
        if not str(candidate).startswith(str(project_root)):
            raise ValueError("Path traversal detected")
        return candidate

    def get_derived_path(self, project_id: str, category: str, filename: str) -> Path:
        safe_cat = Path(category).name
        safe_name = Path(filename).name
        target_dir = self._project_root(project_id) / safe_cat
        target_dir.mkdir(parents=True, exist_ok=True)
        target = (target_dir / safe_name).resolve()
        if not str(target).startswith(str(target_dir)):
            raise ValueError("Invalid derived path")
        return target

    def delete_project_files(self, project_id: str) -> None:
        safe_id = Path(project_id).name
        p = (self.projects_dir / safe_id).resolve()
        if p.exists() and str(p).startswith(str(self.projects_dir)):
            shutil.rmtree(p, ignore_errors=True)

    def to_public_url(self, path: Path) -> str:
        resolved = path.resolve()
        try:
            rel = resolved.relative_to(self.root_dir)
            return f"/media/{rel.as_posix()}"
        except ValueError:
            return f"/media/{resolved.name}"


storage = LocalFilesystemStorage()
