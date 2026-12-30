"""High-quality MP4 Export Engine for Reels (9:16), Stories (9:16), Landscape (16:9), and 720p Previews."""

from __future__ import annotations

import subprocess
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.models.schemas import (
    ExportFormat,
    ExportRecord,
    Project,
    ReelProject,
    StorySequence,
)
from app.services.reel_generator import render_reel_video
from app.services.story_generator import render_story_slide
from app.storage.local import storage


_EXPORT_DIMENSIONS: dict[ExportFormat, tuple[int, int, int, str]] = {
    ExportFormat.REEL_9_16: (1080, 1920, 18, "medium"),
    ExportFormat.STORY_9_16_SLIDES: (1080, 1920, 18, "medium"),
    ExportFormat.STORY_9_16_COMBINED: (1080, 1920, 18, "medium"),
    ExportFormat.LANDSCAPE_16_9: (1920, 1080, 18, "medium"),
    ExportFormat.PREVIEW_720P: (720, 1280, 23, "veryfast"),
}


def export_reel(
    project: Project,
    reel: ReelProject,
    export_format: ExportFormat,
) -> ExportRecord:
    width, height, crf, preset = _EXPORT_DIMENSIONS[export_format]
    export_id = str(uuid.uuid4())[:8]
    filename = f"tripmotion_{export_format.value}_{export_id}.mp4"
    out_path = storage.get_derived_path(project.id, "exports", filename)

    render_reel_video(
        project=project,
        reel=reel,
        output_path=out_path,
        width=width,
        height=height,
        crf=crf,
        preset=preset,
    )

    return ExportRecord(
        id=export_id,
        project_id=project.id,
        reel_id=reel.id,
        export_format=export_format,
        filename=filename,
        download_url=storage.to_public_url(out_path),
        width=width,
        height=height,
        duration=reel.target_duration,
        file_size=out_path.stat().st_size if out_path.exists() else 0,
        created_at=datetime.now(timezone.utc).isoformat(),
    )


def export_story_sequence(
    project: Project,
    story: StorySequence,
    export_format: ExportFormat = ExportFormat.STORY_9_16_SLIDES,
) -> ExportRecord:
    width, height, crf, _ = _EXPORT_DIMENSIONS[export_format]
    export_id = str(uuid.uuid4())[:8]
    slide_paths: list[Path] = []
    slide_urls: list[str] = []

    music_offset = 0.0
    for slide in story.slides:
        slide_filename = f"story_{export_id}_slide_{slide.order:02d}.mp4"
        slide_out = storage.get_derived_path(project.id, "exports", slide_filename)
        render_story_slide(
            project,
            slide,
            slide_out,
            width=width,
            height=height,
            crf=crf,
            theme=story.theme,
            music=story.music,
            music_offset=music_offset,
        )
        music_offset += max(2.0, slide.duration)
        slide_paths.append(slide_out)
        slide_urls.append(storage.to_public_url(slide_out))

    combined_filename = f"story_{export_id}_combined.mp4"
    combined_path = storage.get_derived_path(project.id, "exports", combined_filename)

    if slide_paths:
        with tempfile.TemporaryDirectory() as tmpdir:
            list_file = Path(tmpdir) / "slides.txt"
            list_file.write_text("\n".join(f"file '{p.as_posix()}'" for p in slide_paths), encoding="utf-8")
            p_cat = subprocess.run(
                [
                    "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
                    "-c", "copy", "-movflags", "+faststart", str(combined_path),
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if p_cat.returncode != 0 or not combined_path.exists():
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                        "-movflags", "+faststart", str(combined_path),
                    ],
                    capture_output=True,
                    text=True,
                    timeout=180,
                )

    total_dur = sum(s.duration for s in story.slides)
    main_url = storage.to_public_url(combined_path) if combined_path.exists() else (slide_urls[0] if slide_urls else "")
    main_size = combined_path.stat().st_size if combined_path.exists() else sum(p.stat().st_size for p in slide_paths if p.exists())

    return ExportRecord(
        id=export_id,
        project_id=project.id,
        story_id=story.id,
        export_format=export_format,
        filename=combined_filename,
        download_url=main_url,
        slide_urls=slide_urls,
        width=width,
        height=height,
        duration=round(total_dur, 2),
        file_size=main_size,
        created_at=datetime.now(timezone.utc).isoformat(),
    )
