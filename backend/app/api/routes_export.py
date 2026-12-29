"""Export endpoints for 1080p Reels, Stories, and Landscape Videos."""

import asyncio
from fastapi import APIRouter, HTTPException

from app.core.jobs import JobStatus, job_manager
from app.models.schemas import ExportFormat, ExportRecord, ExportRequest, JobResponse
from app.services.export_engine import export_reel, export_story_sequence
from app.services.project_store import project_store

router = APIRouter(prefix="/api/projects/{project_id}/exports", tags=["exports"])


@router.get("", response_model=list[ExportRecord])
def list_exports(project_id: str) -> list[ExportRecord]:
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project.exports


@router.post("", response_model=JobResponse)
async def start_export_job(project_id: str, payload: ExportRequest) -> JobResponse:
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if payload.export_format in (ExportFormat.STORY_9_16_SLIDES, ExportFormat.STORY_9_16_COMBINED):
        if not payload.story_id:
            raise HTTPException(status_code=400, detail="story_id is required for story export")
        story = next((s for s in project.stories if s.id == payload.story_id), None)
        if not story:
            raise HTTPException(status_code=404, detail="Story sequence not found")
    else:
        if not payload.reel_id:
            raise HTTPException(status_code=400, detail="reel_id is required for reel/landscape export")
        reel = next((r for r in project.reels if r.id == payload.reel_id), None)
        if not reel:
            raise HTTPException(status_code=404, detail="Reel not found")

    async def _worker(job_id: str) -> dict:
        proj = project_store.get_project(project_id)
        if not proj:
            raise ValueError("Project not found")
        job_manager.update_job(
            job_id,
            status=JobStatus.RUNNING,
            progress=20.0,
            message=f"Encoding high-quality {payload.export_format.value} MP4...",
        )
        if payload.export_format in (ExportFormat.STORY_9_16_SLIDES, ExportFormat.STORY_9_16_COMBINED):
            st = next(s for s in proj.stories if s.id == payload.story_id)
            record = await asyncio.to_thread(export_story_sequence, proj, st, payload.export_format)
        else:
            rl = next(r for r in proj.reels if r.id == payload.reel_id)
            record = await asyncio.to_thread(export_reel, proj, rl, payload.export_format)
        proj.exports.insert(0, record)
        project_store.save_project(proj)
        return record.model_dump()

    job = job_manager.launch("export", project_id, _worker, initial_message="Starting export...")
    return JobResponse(
        job_id=job.job_id,
        job_type=job.job_type,
        project_id=job.project_id,
        status=job.status.value,
        progress=job.progress,
        message=job.message,
    )
