"""Abstract media storage backend so cloud storage (S3/GCS) can be swapped in later."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import BinaryIO


class StorageBackend(ABC):
    @abstractmethod
    def save_original(self, project_id: str, media_id: str, filename: str, stream: BinaryIO) -> Path:
        """Persist an uploaded original file without modifying it."""

    @abstractmethod
    def get_original_path(self, project_id: str, relative_path: str) -> Path:
        """Return a local readable path to the original file."""

    @abstractmethod
    def get_derived_path(self, project_id: str, category: str, filename: str) -> Path:
        """Return a path for derived artifacts (thumbnails, stabilized clips, previews, exports)."""

    @abstractmethod
    def delete_project_files(self, project_id: str) -> None:
        """Remove all stored files for a project."""

    @abstractmethod
    def to_public_url(self, path: Path) -> str:
        """Convert a storage path into a URL served by the API."""
