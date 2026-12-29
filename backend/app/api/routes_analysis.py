"""AI Media Intelligence analysis endpoints."""

import asyncio
from fastapi import APIRouter, HTTPException

from app.core.jobs import JobStatus, job_manager
from app.models.schemas import AnalysisReport, JobResponse
from app.services.ai_analyzer import analyze_project_media, build_analysis_report
from app.services.project_store import project_store

router = APIRouter(prefix="/api/projects/{project_id}/analysis", tags=["analysis"])


@router.post("/run", response_model=JobResponse)
async def run_analysis_job(project_id: str) -> JobResponse:
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    async def _worker(job_id: str) -> dict:
        proj = project_store.get_project(project_id)
        if not proj:
            raise ValueError("Project not found")
        total = max(1, len(proj.media_items))
        job_manager.update_job(job_id, status=JobStatus.RUNNING, progress=10.0, message=f"Analyzing {total} media items...")
        await asyncio.to_thread(analyze_project_media, proj.media_items)
        job_manager.update_job(job_id, progress=85.0, message="Building intelligence report...")
        project_store.save_project(proj)
        report = build_analysis_report(project_id, proj.media_items)
        return report.model_dump()

    job = job_manager.launch("analysis", project_id, _worker, initial_message="Starting AI media analysis...")
    return JobResponse(
        job_id=job.job_id,
        job_type=job.job_type,
        project_id=job.project_id,
        status=job.status.value,
        progress=job.progress,
        message=job.message,
    )


@router.post("/run-sync", response_model=AnalysisReport)
def run_analysis_sync(project_id: str) -> AnalysisReport:
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    analyze_project_media(project.media_items)
    project_store.save_project(project)
    return build_analysis_report(project_id, project.media_items)


@router.get("/report", response_model=AnalysisReport)
def get_analysis_report(project_id: str) -> AnalysisReport:
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return build_analysis_report(project_id, project.media_items)
