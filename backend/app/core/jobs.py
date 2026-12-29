"""Background job manager using a dedicated thread pool so FFmpeg jobs never block or get cancelled by request portals."""

from __future__ import annotations

import asyncio
import threading
import uuid
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Coroutine

from app.core.logging import logger


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class JobState:
    job_id: str
    job_type: str
    project_id: str
    status: JobStatus = JobStatus.QUEUED
    progress: float = 0.0
    message: str = "Queued"
    result: Any = None
    error: str | None = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    cancel_requested: bool = False


class JobManager:
    def __init__(self) -> None:
        self._jobs: dict[str, JobState] = {}
        self._futures: dict[str, Future[Any]] = {}
        self._factories: dict[str, Callable[[str], Coroutine[Any, Any, Any]]] = {}
        self._executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="tripmotion-job")
        self._lock = threading.Lock()

    def create_job(self, job_type: str, project_id: str, message: str = "Queued") -> JobState:
        job_id = str(uuid.uuid4())
        job = JobState(job_id=job_id, job_type=job_type, project_id=project_id, message=message)
        with self._lock:
            self._jobs[job_id] = job
        return job

    def get_job(self, job_id: str) -> JobState | None:
        with self._lock:
            return self._jobs.get(job_id)

    def list_project_jobs(self, project_id: str) -> list[JobState]:
        with self._lock:
            return [j for j in self._jobs.values() if j.project_id == project_id]

    def update_job(
        self,
        job_id: str,
        *,
        status: JobStatus | None = None,
        progress: float | None = None,
        message: str | None = None,
        result: Any = None,
        error: str | None = None,
    ) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            if status is not None:
                job.status = status
            if progress is not None:
                job.progress = max(0.0, min(100.0, progress))
            if message is not None:
                job.message = message
            if result is not None:
                job.result = result
            if error is not None:
                job.error = error
            job.updated_at = datetime.now(timezone.utc).isoformat()

    def is_cancelled(self, job_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
            return bool(job and job.cancel_requested)

    def cancel_job(self, job_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return False
            job.cancel_requested = True
            job.status = JobStatus.CANCELLED
            job.message = "Cancelled by user"
            job.updated_at = datetime.now(timezone.utc).isoformat()
            fut = self._futures.get(job_id)
            if fut and not fut.done():
                fut.cancel()
            return True

    def launch(
        self,
        job_type: str,
        project_id: str,
        coro_factory: Callable[[str], Coroutine[Any, Any, Any]],
        initial_message: str = "Starting...",
    ) -> JobState:
        job = self.create_job(job_type, project_id, message=initial_message)
        with self._lock:
            self._factories[job.job_id] = coro_factory
        self._submit(job.job_id, coro_factory, initial_message)
        return job

    def retry_job(self, job_id: str) -> JobState | None:
        with self._lock:
            old_job = self._jobs.get(job_id)
            factory = self._factories.get(job_id)
            if not old_job or not factory:
                return None
        return self.launch(old_job.job_type, old_job.project_id, factory, initial_message="Retrying job...")

    def _submit(
        self,
        job_id: str,
        coro_factory: Callable[[str], Coroutine[Any, Any, Any]],
        initial_message: str,
    ) -> None:
        def _runner() -> None:
            self.update_job(job_id, status=JobStatus.RUNNING, progress=2.0, message=initial_message)
            try:
                res = asyncio.run(coro_factory(job_id))
                if self.is_cancelled(job_id):
                    self.update_job(job_id, status=JobStatus.CANCELLED, message="Cancelled")
                    return
                self.update_job(
                    job_id,
                    status=JobStatus.COMPLETED,
                    progress=100.0,
                    message="Completed",
                    result=res,
                )
            except Exception as exc:
                logger.exception("Background job %s failed: %s", job_id, exc)
                self.update_job(
                    job_id,
                    status=JobStatus.FAILED,
                    message=f"Failed: {exc}",
                    error=str(exc),
                )

        fut = self._executor.submit(_runner)
        with self._lock:
            self._futures[job_id] = fut


job_manager = JobManager()
