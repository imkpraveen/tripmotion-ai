"""Video stabilization endpoints."""

import asyncio
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.core.jobs import JobStatus, job_manager
from app.models.schemas import JobResponse, MediaItem, MediaType, StabilizationIntensity
from app.services.project_store import project_store
from app.services.stabilization import detect_available_filters, stabilize_video_item

router = APIRouter(prefix="/api/projects/{project_id}/stabilize", tags=["stabilization"])


class StabilizeClipRequest(BaseModel):
    intensity: StabilizationIntensity = StabilizationIntensity.MEDIUM
    force: bool = False
    prefer_method: str | None = None


@router.get("/capabilities")
def get_stabilization_capabilities(project_id: str) -> dict:
    return detect_available_filters()


@router.post("/clip/{media_id}", response_model=MediaItem)
async def stabilize_single_clip(project_id: str, media_id: str, payload: StabilizeClipRequest) -> MediaItem:
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    target = next((m for m in project.media_items if m.id == media_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Media item not found")

    res = await asyncio.to_thread(stabilize_video_item, target, payload.intensity, payload.force, payload.prefer_method)
    target.stabilization = res
    project_store.save_project(project)
    return target


@router.post("/all-shaky", response_model=JobResponse)
async def stabilize_all_shaky(project_id: str, payload: StabilizeClipRequest) -> JobResponse:
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    async def _worker(job_id: str) -> dict:
        proj = project_store.get_project(project_id)
        if not proj:
            raise ValueError("Project not found")
        targets = [
            m
            for m in proj.media_items
            if m.media_type == MediaType.VIDEO
            and (payload.force or (m.video_analysis and m.video_analysis.needs_stabilization))
        ]
        if not targets:
            return {"stabilized_count": 0, "message": "No shaky clips detected."}

        stabilized_count = 0
        for idx, item in enumerate(targets):
            if job_manager.is_cancelled(job_id):
                break
            pct = 10.0 + (idx / len(targets)) * 85.0
            job_manager.update_job(
                job_id,
                status=JobStatus.RUNNING,
                progress=pct,
                message=f"Stabilizing {item.filename} ({idx + 1}/{len(targets)})...",
            )
            res = await asyncio.to_thread(stabilize_video_item, item, payload.intensity, payload.force)
            item.stabilization = res
            if res.status == "stabilized":
                stabilized_count += 1
        project_store.save_project(proj)
        return {"stabilized_count": stabilized_count, "total_processed": len(targets)}

    job = job_manager.launch("stabilize", project_id, _worker, initial_message="Preparing stabilization pipeline...")
    return JobResponse(
        job_id=job.job_id,
        job_type=job.job_type,
        project_id=job.project_id,
        status=job.status.value,
        progress=job.progress,
        message=job.message,
    )
