"""Project CRUD and background job endpoints."""

from fastapi import APIRouter, HTTPException

from app.core.jobs import job_manager
from app.models.schemas import JobResponse, Project, ProjectCreate, ProjectUpdate
from app.services.project_store import project_store

router = APIRouter(prefix="/api", tags=["projects"])


@router.get("/projects", response_model=list[Project])
def list_projects() -> list[Project]:
    return project_store.list_projects()


@router.post("/projects", response_model=Project, status_code=201)
def create_project(payload: ProjectCreate) -> Project:
    return project_store.create_project(payload)


@router.get("/projects/{project_id}", response_model=Project)
def get_project(project_id: str) -> Project:
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.patch("/projects/{project_id}", response_model=Project)
def update_project(project_id: str, payload: ProjectUpdate) -> Project:
    project = project_store.update_project(project_id, payload)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.delete("/projects/{project_id}")
def delete_project(project_id: str) -> dict:
    if not project_store.delete_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return {"deleted": True, "project_id": project_id}


@router.get("/jobs/{job_id}", response_model=JobResponse)
def get_job_status(job_id: str) -> JobResponse:
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobResponse(
        job_id=job.job_id,
        job_type=job.job_type,
        project_id=job.project_id,
        status=job.status.value,
        progress=job.progress,
        message=job.message,
        result=job.result,
        error=job.error,
    )


@router.post("/jobs/{job_id}/cancel")
def cancel_job(job_id: str) -> dict:
    if not job_manager.cancel_job(job_id):
        raise HTTPException(status_code=404, detail="Job not found")
    return {"cancelled": True, "job_id": job_id}


@router.post("/jobs/{job_id}/retry", response_model=JobResponse)
def retry_job(job_id: str) -> JobResponse:
    job = job_manager.retry_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found or cannot be retried")
    return JobResponse(
        job_id=job.job_id,
        job_type=job.job_type,
        project_id=job.project_id,
        status=job.status.value,
        progress=job.progress,
        message=job.message,
    )
