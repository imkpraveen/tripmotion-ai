"""Media upload (standard + resumable chunked), override, and management endpoints."""

import json
import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from app.core.config import settings
from app.models.schemas import MediaItem
from app.services.media_service import classify_extension, ingest_uploaded_media
from app.services.project_store import project_store

router = APIRouter(prefix="/api/projects/{project_id}/media", tags=["media"])


class OverrideRequest(BaseModel):
    include: bool | None = None


class ChunkUploadInitRequest(BaseModel):
    filename: str
    file_size: int
    total_chunks: int


def _chunk_dir(upload_id: str) -> Path:
    safe_id = Path(upload_id).name
    d = (settings.data_dir / "tmp_uploads" / safe_id).resolve()
    d.mkdir(parents=True, exist_ok=True)
    return d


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


@router.post("/upload/init")
def init_resumable_upload(project_id: str, payload: ChunkUploadInitRequest) -> dict:
    """Initialize a resumable chunked upload for large mobile videos."""
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if payload.file_size > settings.max_upload_file_bytes:
        raise HTTPException(status_code=400, detail="File exceeds maximum upload limit.")
    if classify_extension(payload.filename) is None:
        raise HTTPException(status_code=400, detail=f"Unsupported file extension for '{payload.filename}'")

    upload_id = str(uuid.uuid4())
    cdir = _chunk_dir(upload_id)
    meta = {
        "project_id": project_id,
        "filename": Path(payload.filename).name,
        "file_size": payload.file_size,
        "total_chunks": payload.total_chunks,
    }
    (cdir / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    return {"upload_id": upload_id, "total_chunks": payload.total_chunks}


@router.put("/upload/chunk/{upload_id}")
async def upload_chunk(
    project_id: str,
    upload_id: str,
    chunk_index: int = Form(...),
    chunk: UploadFile = File(...),
) -> dict:
    """Upload a single chunk (idempotent so flaky mobile connections can retry safely)."""
    cdir = _chunk_dir(upload_id)
    meta_file = cdir / "meta.json"
    if not meta_file.exists():
        raise HTTPException(status_code=404, detail="Upload session not found")
    chunk_path = cdir / f"chunk_{chunk_index:06d}"
    with open(chunk_path, "wb") as out:
        shutil.copyfileobj(chunk.file, out, length=1024 * 512)
    await chunk.close()
    return {"upload_id": upload_id, "chunk_index": chunk_index, "received": True}


@router.post("/upload/complete/{upload_id}", response_model=MediaItem)
def complete_resumable_upload(project_id: str, upload_id: str) -> MediaItem:
    """Assemble uploaded chunks, ingest into project, and clean up temporary files."""
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    cdir = _chunk_dir(upload_id)
    meta_file = cdir / "meta.json"
    if not meta_file.exists():
        raise HTTPException(status_code=404, detail="Upload session not found")

    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    total_chunks = int(meta["total_chunks"])
    assembled = cdir / "assembled.bin"

    try:
        with open(assembled, "wb") as out:
            for idx in range(total_chunks):
                cp = cdir / f"chunk_{idx:06d}"
                if not cp.exists():
                    raise HTTPException(status_code=400, detail=f"Missing chunk {idx}")
                with open(cp, "rb") as inp:
                    shutil.copyfileobj(inp, out, length=1024 * 1024)

        actual_size = assembled.stat().st_size
        with open(assembled, "rb") as stream:
            item = ingest_uploaded_media(project_id, meta["filename"], stream, actual_size)
        project.media_items.append(item)
        project_store.save_project(project)
        return item
    finally:
        shutil.rmtree(cdir, ignore_errors=True)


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
