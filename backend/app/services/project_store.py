"""Thread-safe JSON persistence for TripMotion AI projects."""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import settings
from app.models.schemas import Project, ProjectCreate, ProjectUpdate
from app.storage.local import storage


class ProjectStore:
    def __init__(self, data_dir: Path | None = None) -> None:
        self._root = (data_dir or settings.data_dir) / "projects_meta"
        self._root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()

    def _path(self, project_id: str) -> Path:
        safe_id = Path(project_id).name
        return self._root / f"{safe_id}.json"

    def list_projects(self) -> list[Project]:
        with self._lock:
            projects: list[Project] = []
            for p in self._root.glob("*.json"):
                try:
                    data = json.loads(p.read_text(encoding="utf-8"))
                    projects.append(Project.model_validate(data))
                except Exception:
                    continue
            projects.sort(key=lambda pr: pr.updated_at, reverse=True)
            return projects

    def get_project(self, project_id: str) -> Project | None:
        with self._lock:
            p = self._path(project_id)
            if not p.exists():
                return None
            return Project.model_validate(json.loads(p.read_text(encoding="utf-8")))

    def create_project(self, payload: ProjectCreate) -> Project:
        with self._lock:
            now = datetime.now(timezone.utc).isoformat()
            project = Project(
                id=str(uuid.uuid4()),
                name=payload.name.strip(),
                locations=[loc.strip() for loc in payload.locations if loc.strip()],
                travel_dates=payload.travel_dates.strip(),
                description=payload.description.strip(),
                default_style=payload.default_style,
                default_caption_style=payload.default_caption_style,
                created_at=now,
                updated_at=now,
            )
            self.save_project(project)
            return project

    def update_project(self, project_id: str, payload: ProjectUpdate) -> Project | None:
        with self._lock:
            project = self.get_project(project_id)
            if not project:
                return None
            if payload.name is not None:
                project.name = payload.name.strip()
            if payload.locations is not None:
                project.locations = [loc.strip() for loc in payload.locations if loc.strip()]
            if payload.travel_dates is not None:
                project.travel_dates = payload.travel_dates.strip()
            if payload.description is not None:
                project.description = payload.description.strip()
            if payload.default_style is not None:
                project.default_style = payload.default_style
            if payload.default_caption_style is not None:
                project.default_caption_style = payload.default_caption_style
            project.updated_at = datetime.now(timezone.utc).isoformat()
            self.save_project(project)
            return project

    def save_project(self, project: Project) -> None:
        with self._lock:
            project.updated_at = datetime.now(timezone.utc).isoformat()
            target = self._path(project.id)
            tmp = target.with_suffix(".tmp")
            tmp.write_text(project.model_dump_json(indent=2), encoding="utf-8")
            tmp.replace(target)

    def delete_project(self, project_id: str) -> bool:
        with self._lock:
            p = self._path(project_id)
            if not p.exists():
                return False
            p.unlink(missing_ok=True)
            storage.delete_project_files(project_id)
            return True


project_store = ProjectStore()
