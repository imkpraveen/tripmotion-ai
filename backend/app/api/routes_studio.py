"""AI Studio routes: Reel generation, 3-variation generator, Stories, Manual Editing, Music, Captions."""

import asyncio
from datetime import datetime, timezone
from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel

from app.core.jobs import JobStatus, job_manager
from app.models.schemas import (
    CaptionBundle,
    CaptionStyle,
    EditingStyle,
    GenerateReelRequest,
    GenerateStoryRequest,
    GenerateVariationsRequest,
    JobResponse,
    MusicConfig,
    ReelProject,
    StorySequence,
    StorySlide,
    TimelineClip,
)
from app.services.audio_service import ensure_builtin_tracks, save_custom_music
from app.services.caption_engine import generate_captions
from app.services.project_store import project_store
from app.services.reel_generator import build_reel_project, regenerate_clip_in_reel, render_reel_video
from app.services.story_generator import generate_story_sequence, render_story_slide
from app.storage.local import storage

router = APIRouter(prefix="/api", tags=["studio"])


class UpdateReelRequest(BaseModel):
    name: str | None = None
    clips: list[TimelineClip] | None = None
    music: MusicConfig | None = None
    captions: CaptionBundle | None = None


class UpdateStoryRequest(BaseModel):
    title: str | None = None
    theme: str | None = None
    slides: list[StorySlide] | None = None
    music: MusicConfig | None = None


class RegenerateCaptionsRequest(BaseModel):
    style: CaptionStyle


@router.get("/music/tracks")
def list_music_tracks(project_id: str | None = None) -> list[dict]:
    tracks = ensure_builtin_tracks()
    res = [
        {
            "id": t.id,
            "name": t.name,
            "mood": t.mood,
            "bpm": t.bpm,
            "duration": t.duration,
            "url": t.url,
            "is_custom": t.is_custom,
        }
        for t in tracks
    ]
    if project_id:
        custom_dir = storage.projects_dir / project_id / "audio"
        if custom_dir.exists():
            for p in custom_dir.iterdir():
                if "_" in p.name:
                    tid, tname = p.name.split("_", 1)
                    res.append(
                        {
                            "id": tid,
                            "name": tname,
                            "mood": "custom",
                            "bpm": 110,
                            "duration": 30.0,
                            "url": storage.to_public_url(p),
                            "is_custom": True,
                        }
                    )
    return res


@router.post("/projects/{project_id}/music/upload")
async def upload_custom_music(project_id: str, file: UploadFile = File(...)) -> dict:
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        track = save_custom_music(project_id, file.filename or "custom.mp3", file.file)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        await file.close()
    return {
        "id": track.id,
        "name": track.name,
        "mood": track.mood,
        "bpm": track.bpm,
        "duration": track.duration,
        "url": track.url,
        "is_custom": True,
    }


@router.post("/projects/{project_id}/reels/generate", response_model=JobResponse)
async def generate_reel_job(project_id: str, payload: GenerateReelRequest) -> JobResponse:
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not project.media_items:
        raise HTTPException(status_code=400, detail="Upload media before generating a reel.")

    async def _worker(job_id: str) -> dict:
        proj = project_store.get_project(project_id)
        if not proj:
            raise ValueError("Project not found")
        job_manager.update_job(job_id, status=JobStatus.RUNNING, progress=15.0, message="Selecting best clips & syncing beats...")
        reel = await asyncio.to_thread(
            build_reel_project,
            proj,
            payload.style,
            payload.aspect_ratio,
            payload.target_duration,
            payload.music_track_id,
            payload.caption_style,
            payload.auto_stabilize,
            payload.beat_sync,
        )
        job_manager.update_job(job_id, progress=50.0, message="Rendering 720p reel preview...")
        w, h = (720, 1280) if payload.aspect_ratio.value == "9:16" else (1280, 720)
        preview_path = storage.get_derived_path(project_id, "previews", f"reel_{reel.id}.mp4")
        await asyncio.to_thread(render_reel_video, proj, reel, preview_path, w, h, 23, "veryfast")
        reel.preview_url = storage.to_public_url(preview_path)
        proj.reels.insert(0, reel)
        project_store.save_project(proj)
        return reel.model_dump()

    job = job_manager.launch("reel_generate", project_id, _worker, initial_message="Creating AI travel reel...")
    return JobResponse(
        job_id=job.job_id,
        job_type=job.job_type,
        project_id=job.project_id,
        status=job.status.value,
        progress=job.progress,
        message=job.message,
    )


@router.post("/projects/{project_id}/reels/variations", response_model=JobResponse)
async def generate_three_variations(project_id: str, payload: GenerateVariationsRequest) -> JobResponse:
    """Generate 3 creative variations: Cinematic, Instagram Trending, and Emotional Memories."""
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not project.media_items:
        raise HTTPException(status_code=400, detail="Upload media before generating variations.")

    async def _worker(job_id: str) -> dict:
        proj = project_store.get_project(project_id)
        if not proj:
            raise ValueError("Project not found")
        styles = [
            EditingStyle.CINEMATIC_TRAVEL,
            EditingStyle.INSTAGRAM_TRENDING,
            EditingStyle.EMOTIONAL_MEMORIES,
        ]
        created: list[ReelProject] = []
        w, h = (720, 1280) if payload.aspect_ratio.value == "9:16" else (1280, 720)
        for idx, st in enumerate(styles):
            if job_manager.is_cancelled(job_id):
                break
            job_manager.update_job(
                job_id,
                status=JobStatus.RUNNING,
                progress=15.0 + idx * 28.0,
                message=f"Rendering {st.value.replace('_', ' ').title()} variation ({idx + 1}/3)...",
            )
            reel = await asyncio.to_thread(
                build_reel_project,
                proj,
                st,
                payload.aspect_ratio,
                payload.target_duration,
                payload.music_track_id,
                None,
                True,
                True,
            )
            preview_path = storage.get_derived_path(project_id, "previews", f"reel_{reel.id}.mp4")
            await asyncio.to_thread(render_reel_video, proj, reel, preview_path, w, h, 24, "veryfast")
            reel.preview_url = storage.to_public_url(preview_path)
            proj.reels.insert(0, reel)
            created.append(reel)
        project_store.save_project(proj)
        return {"variations": [r.model_dump() for r in created]}

    job = job_manager.launch("reel_variations", project_id, _worker, initial_message="Generating 3 creative variations...")
    return JobResponse(
        job_id=job.job_id,
        job_type=job.job_type,
        project_id=job.project_id,
        status=job.status.value,
        progress=job.progress,
        message=job.message,
    )


@router.patch("/projects/{project_id}/reels/{reel_id}", response_model=ReelProject)
async def update_reel_and_preview(project_id: str, reel_id: str, payload: UpdateReelRequest) -> ReelProject:
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    reel = next((r for r in project.reels if r.id == reel_id), None)
    if not reel:
        raise HTTPException(status_code=404, detail="Reel not found")

    if payload.name is not None:
        reel.name = payload.name
    if payload.clips is not None:
        reel.clips = payload.clips
        reel.target_duration = round(sum(c.duration for c in reel.clips), 2)
    if payload.music is not None:
        reel.music = payload.music
    if payload.captions is not None:
        reel.captions = payload.captions
    reel.updated_at = datetime.now(timezone.utc).isoformat()

    w, h = (720, 1280) if reel.aspect_ratio.value == "9:16" else (1280, 720)
    preview_path = storage.get_derived_path(project_id, "previews", f"reel_{reel.id}.mp4")
    await asyncio.to_thread(render_reel_video, project, reel, preview_path, w, h, 24, "veryfast")
    reel.preview_url = f"{storage.to_public_url(preview_path)}?v={int(datetime.now().timestamp())}"
    project_store.save_project(project)
    return reel


@router.post("/projects/{project_id}/reels/{reel_id}/clips/{clip_id}/regenerate", response_model=ReelProject)
async def regenerate_reel_scene(project_id: str, reel_id: str, clip_id: str) -> ReelProject:
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    reel = next((r for r in project.reels if r.id == reel_id), None)
    if not reel:
        raise HTTPException(status_code=404, detail="Reel not found")
    try:
        reel = regenerate_clip_in_reel(project, reel, clip_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    w, h = (720, 1280) if reel.aspect_ratio.value == "9:16" else (1280, 720)
    preview_path = storage.get_derived_path(project_id, "previews", f"reel_{reel.id}.mp4")
    await asyncio.to_thread(render_reel_video, project, reel, preview_path, w, h, 24, "veryfast")
    reel.preview_url = f"{storage.to_public_url(preview_path)}?v={int(datetime.now().timestamp())}"
    project_store.save_project(project)
    return reel


@router.post("/projects/{project_id}/captions/generate", response_model=CaptionBundle)
def regenerate_captions(project_id: str, payload: RegenerateCaptionsRequest) -> CaptionBundle:
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return generate_captions(project, project.media_items, payload.style)


@router.post("/projects/{project_id}/stories/generate", response_model=StorySequence)
async def generate_story(project_id: str, payload: GenerateStoryRequest) -> StorySequence:
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not project.media_items:
        raise HTTPException(status_code=400, detail="Upload media before generating stories.")

    story = await asyncio.to_thread(
        generate_story_sequence,
        project,
        payload.caption_style,
        payload.max_slides,
        payload.music_track_id,
        payload.theme,
    )
    music_offset = 0.0
    for slide in story.slides:
        out_p = storage.get_derived_path(project_id, "previews", f"story_{story.id}_s{slide.order}.mp4")
        await asyncio.to_thread(
            render_story_slide, project, slide, out_p, 540, 960, 24, story.theme, story.music, music_offset
        )
        music_offset += max(2.0, slide.duration)
    project.stories.insert(0, story)
    project_store.save_project(project)
    return story


@router.patch("/projects/{project_id}/stories/{story_id}", response_model=StorySequence)
async def update_story(project_id: str, story_id: str, payload: UpdateStoryRequest) -> StorySequence:
    project = project_store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    story = next((s for s in project.stories if s.id == story_id), None)
    if not story:
        raise HTTPException(status_code=404, detail="Story sequence not found")
    if payload.title is not None:
        story.title = payload.title
    if payload.theme is not None:
        story.theme = payload.theme
    if payload.music is not None:
        story.music = payload.music
    if payload.slides is not None:
        story.slides = payload.slides
    if payload.slides is not None or payload.music is not None or payload.theme is not None:
        music_offset = 0.0
        for slide in story.slides:
            out_p = storage.get_derived_path(project_id, "previews", f"story_{story.id}_s{slide.order}.mp4")
            await asyncio.to_thread(
                render_story_slide, project, slide, out_p, 540, 960, 24, story.theme, story.music, music_offset
            )
            music_offset += max(2.0, slide.duration)
    project_store.save_project(project)
    return story
