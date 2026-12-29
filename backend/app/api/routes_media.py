"""Media upload, override, and management endpoints."""

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel

from app.core.config import settings
from app.models.schemas import MediaItem
from app.services.media_service import ingest_uploaded_media
from app.services.project_store import project_store

router = APIRouter(prefix="/api/projects/{project_id}/media", tags=["media"])


class OverrideRequest(BaseModel):
    include: bool | None = None


@router.post("/upload", response_model=dict)
async def upload_media(project_id: str, files: list[UploadFile] = File(...)) -> dict:
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if len(project.media_items) + len(files) > settings.max_project_files:
        raise HTTPException(
            status_code=400,
            detail=f"Project file limit ({settings.max_project_files}) exceeded.",
        )

    uploaded: list[MediaItem] = []
    errors: list[dict[str, str]] = []

    for f in files:
        filename = f.filename or "unnamed"
        try:
            f.file.seek(0, 2)
            size = f.file.tell()
            f.file.seek(0)
            item = ingest_uploaded_media(project_id, filename, f.file, size)
            project.media_items.append(item)
            uploaded.append(item)
        except Exception as exc:
            errors.append({"filename": filename, "error": str(exc)})
        finally:
            await f.close()

    if uploaded:
        project_store.save_project(project)

    return {
        "uploaded": [m.model_dump() for m in uploaded],
        "errors": errors,
        "total_media": len(project.media_items),
    }


@router.patch("/{media_id}/override", response_model=MediaItem)
def set_media_override(project_id: str, media_id: str, payload: OverrideRequest) -> MediaItem:
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    for item in project.media_items:
        if item.id == media_id:
            item.user_override_include = payload.include
            project_store.save_project(project)
            return item
    raise HTTPException(status_code=404, detail="Media item not found")


@router.delete("/{media_id}")
def delete_media_item(project_id: str, media_id: str) -> dict:
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    before = len(project.media_items)
    project.media_items = [m for m in project.media_items if m.id != media_id]
    if len(project.media_items) == before:
        raise HTTPException(status_code=404, detail="Media item not found")
    project_store.save_project(project)
    return {"deleted": True, "media_id": media_id}
