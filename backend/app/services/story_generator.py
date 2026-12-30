"""Instagram Story Studio: Coherent 9:16 multi-slide travel story generator with consistent visual themes."""

from __future__ import annotations

import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.models.schemas import (
    CaptionStyle,
    ColorGradePreset,
    MediaItem,
    MediaType,
    MusicConfig,
    Project,
    StorySequence,
    StorySlide,
    TransitionType,
)
from app.services.ai_analyzer import analyze_project_media
from app.services.audio_service import ensure_builtin_tracks, get_track_by_id
from app.services.reel_generator import _color_grade_filter, _escape_drawtext, find_system_font
from app.storage.local import storage


_STORY_TEMPLATES = [
    ("Travel Begins", "A Journey Begins", ["landscape", "travel_moment", "architecture"]),
    ("Exploring the Destination", "Exploring {place}", ["architecture", "temple", "waterfront"]),
    ("Beautiful Moments", "Quiet Moments", ["portrait", "people", "travel_moment"]),
    ("Nature and Landscapes", "Into Nature", ["nature", "mountains", "landscape"]),
    ("Temple and Cultural Experiences", "Culture & Heritage", ["temple", "architecture", "people"]),
    ("Food and Local Experiences", "Local Flavors & Streets", ["travel_moment", "people"]),
    ("Sunset and Evening", "Golden Hour", ["sunset", "beach", "waterfront"]),
    ("Travel Memories", "Memories That Stay", ["landscape", "sunset", "people"]),
]

_THEME_CONFIG: dict[str, dict] = {
    "cinematic_dark": {
        "color_grade": ColorGradePreset.CINEMATIC_TEAL_ORANGE,
        "box_color": "black@0.55",
        "loc_color": "0xFDE68A",
        "headline_color": "white",
        "vignette": True,
    },
    "warm_editorial": {
        "color_grade": ColorGradePreset.WARM_GOLDEN_HOUR,
        "box_color": "0x291D0E@0.55",
        "loc_color": "0xFCD34D",
        "headline_color": "0xFFFBEB",
        "vignette": True,
    },
    "minimal_mono": {
        "color_grade": ColorGradePreset.MOODY_FILM,
        "box_color": "black@0.45",
        "loc_color": "0xD4D4D8",
        "headline_color": "white",
        "vignette": False,
    },
    "vibrant_pop": {
        "color_grade": ColorGradePreset.VIBRANT_TRAVEL,
        "box_color": "0x1E1B4B@0.55",
        "loc_color": "0x38BDF8",
        "headline_color": "white",
        "vignette": False,
    },
}


def _pick_media_for_template(
    preferred_tags: list[str],
    pool: list[MediaItem],
    used_ids: set[str],
) -> MediaItem | None:
    for item in pool:
        if item.id in used_ids:
            continue
        tags = (
            item.photo_analysis.scene_tags
            if item.photo_analysis
            else (item.video_analysis.scene_tags if item.video_analysis else [])
        )
        if any(t in tags for t in preferred_tags):
            return item
    for item in pool:
        if item.id not in used_ids:
            return item
    return pool[0] if pool else None


def generate_story_sequence(
    project: Project,
    caption_style: CaptionStyle = CaptionStyle.AESTHETIC,
    max_slides: int = 8,
    music_track_id: str | None = None,
    theme: str = "cinematic_dark",
) -> StorySequence:
    """Generate a coherent sequence of 9:16 Instagram Story slides grounded in project media."""
    ensure_builtin_tracks()
    analyze_project_media(project.media_items)
    theme_cfg = _THEME_CONFIG.get(theme, _THEME_CONFIG["cinematic_dark"])

    pool = sorted(
        [m for m in project.media_items if m.user_override_include is not False],
        key=lambda m: (
            m.photo_analysis.quality_score
            if m.photo_analysis
            else (m.video_analysis.quality_score if m.video_analysis else 50.0)
        ),
        reverse=True,
    )
    if not pool:
        raise ValueError("Upload media before generating Instagram Stories.")

    primary_place = project.locations[0] if project.locations else project.name
    used_ids: set[str] = set()
    slides: list[StorySlide] = []

    count = min(max_slides, max(len(pool), 3), len(_STORY_TEMPLATES))
    for idx in range(count):
        tpl_name, headline_tpl, pref_tags = _STORY_TEMPLATES[idx]
        item = _pick_media_for_template(pref_tags, pool, used_ids)
        if not item:
            continue
        used_ids.add(item.id)

        loc_label = (
            project.locations[idx % len(project.locations)]
            if project.locations
            else project.name
        )
        headline = headline_tpl.format(place=primary_place)
        caption = f"{loc_label} • {project.travel_dates}" if project.travel_dates else f"Somewhere in {loc_label}"

        src_url = (
            item.stabilization.stabilized_url
            if (item.media_type == MediaType.VIDEO and item.stabilization.status == "stabilized" and item.stabilization.stabilized_url)
            else item.original_url
        )

        slides.append(
            StorySlide(
                slide_id=str(uuid.uuid4())[:8],
                order=idx + 1,
                template_type=tpl_name,
                media_id=item.id,
                media_type=item.media_type,
                source_url=src_url,
                thumbnail_url=item.thumbnail_url,
                headline=headline,
                caption=caption,
                location_label=loc_label,
                duration=4.0 if item.media_type == MediaType.PHOTO else min(5.0, max(2.5, item.duration or 4.0)),
                transition=TransitionType.CROSSFADE,
                color_grade=theme_cfg["color_grade"],
            )
        )

    track = get_track_by_id(project.id, music_track_id or "quiet_coast")
    music_cfg = MusicConfig(
        track_id=track.id if track else None,
        track_name=track.name if track else "None",
        track_url=track.url if track else None,
        volume=0.65,
    )

    return StorySequence(
        id=str(uuid.uuid4()),
        project_id=project.id,
        title=f"{project.name} — Story Sequence",
        theme=theme,
        slides=slides,
        music=music_cfg,
        created_at=datetime.now(timezone.utc).isoformat(),
    )


def _has_audio_stream(media_path: Path) -> bool:
    """Return True if the media file contains at least one audio stream."""
    proc = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-select_streams", "a:0",
            "-show_entries", "stream=index",
            "-of", "csv=p=0",
            str(media_path),
        ],
        capture_output=True,
        text=True,
        timeout=10,
    )
    return proc.returncode == 0 and bool(proc.stdout.strip())


def render_story_slide(
    project: Project,
    slide: StorySlide,
    output_path: Path,
    width: int = 720,
    height: int = 1280,
    crf: int = 21,
    theme: str = "cinematic_dark",
    music: MusicConfig | None = None,
    music_offset: float = 0.0,
) -> Path:
    """Render a single 9:16 Instagram Story slide MP4 with normalized audio, music mixing, and animated typography."""
    media_map = {m.id: m for m in project.media_items}
    item = media_map.get(slide.media_id)
    if not item:
        raise ValueError("Slide media not found")

    src = (
        Path(item.stabilization.stabilized_path)
        if (item.media_type == MediaType.VIDEO and item.stabilization.stabilized_path and Path(item.stabilization.stabilized_path).exists())
        else Path(item.original_path)
    )

    theme_cfg = _THEME_CONFIG.get(theme, _THEME_CONFIG["cinematic_dark"])
    font_path = find_system_font()
    grade = _color_grade_filter(slide.color_grade)
    vignette_f = ",vignette=PI/6" if theme_cfg["vignette"] else ""
    dur = max(2.0, slide.duration)
    alpha_expr = f"if(lt(t,0.45),t/0.45,if(gt(t,{dur - 0.45:.2f}),({dur:.2f}-t)/0.45,1))"

    text_filter = ""
    if font_path:
        esc_h = _escape_drawtext(slide.headline[:40])
        esc_c = _escape_drawtext(slide.caption[:55])
        esc_l = _escape_drawtext(slide.location_label[:28])
        box_c = theme_cfg["box_color"]
        text_filter = (
            f",drawtext=fontfile='{font_path}':text='{esc_l}':fontcolor={theme_cfg['loc_color']}:fontsize={max(18, width // 34)}:alpha='{alpha_expr}'"
            f":box=1:boxcolor={box_c}:boxborderw=10:x=(w-text_w)/2:y=h*0.10"
            f",drawtext=fontfile='{font_path}':text='{esc_h}':fontcolor={theme_cfg['headline_color']}:fontsize={max(28, width // 19)}:alpha='{alpha_expr}'"
            f":box=1:boxcolor={box_c}:boxborderw=12:x=(w-text_w)/2:y=h*0.75"
            f",drawtext=fontfile='{font_path}':text='{esc_c}':fontcolor=0xE2E8F0:fontsize={max(20, width // 30)}:alpha='{alpha_expr}'"
            f":box=1:boxcolor={box_c}:boxborderw=9:x=(w-text_w)/2:y=h*0.84"
        )

    if item.media_type == MediaType.PHOTO:
        fps = 30
        frames = int(dur * fps)
        vf = (
            f"scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,"
            f"crop={width * 2}:{height * 2},"
            f"zoompan=z='min(zoom+0.001,1.10)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps},"
            f"{grade}{vignette_f}{text_filter},format=yuv420p"
        )
        base_inputs = ["-loop", "1", "-t", f"{dur:.2f}", "-i", str(src)]
        has_orig_audio = False
    else:
        vf = (
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},fps=30,{grade}{vignette_f}{text_filter},format=yuv420p"
        )
        base_inputs = ["-t", f"{dur:.2f}", "-i", str(src)]
        has_orig_audio = _has_audio_stream(src)

    track = get_track_by_id(project.id, music.track_id) if (music and music.track_id) else None
    has_music = bool(track and track.file_path.exists())
    preserve_orig = bool(has_orig_audio and (music.preserve_original_audio if music else True))
    music_vol = max(0.0, min(1.5, music.volume if music else 0.65))
    orig_vol = max(0.0, min(1.5, music.original_audio_volume if music else 0.35))
    duck_music = bool(music.duck_music if music else True)
    fade_in = min(dur * 0.25, music.fade_in if music else 0.4)
    fade_out = min(dur * 0.25, music.fade_out if music else 0.5)
    fade_out_st = max(0.1, dur - fade_out)

    inputs = list(base_inputs)
    filter_parts = [f"[0:v]{vf}[vout]"]

    if has_music and track:
        loop_offset = max(0.0, music_offset % max(1.0, track.duration))
        inputs.extend(["-stream_loop", "-1", "-ss", f"{loop_offset:.2f}", "-t", f"{dur:.2f}", "-i", str(track.file_path)])
        eff_music_vol = music_vol * 0.65 if (preserve_orig and duck_music) else music_vol
        if preserve_orig:
            filter_parts.append(
                f"[0:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"volume={orig_vol:.2f},afade=t=in:st=0:d=0.25,afade=t=out:st={max(0.1, dur - 0.3):.2f}:d=0.30[aorig]"
            )
            filter_parts.append(
                f"[1:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"volume={eff_music_vol:.2f},afade=t=in:st=0:d={fade_in:.2f},afade=t=out:st={fade_out_st:.2f}:d={fade_out:.2f}[amusic]"
            )
            filter_parts.append(
                "[aorig][amusic]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[aout]"
            )
        else:
            filter_parts.append(
                f"[1:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"volume={eff_music_vol:.2f},afade=t=in:st=0:d={fade_in:.2f},afade=t=out:st={fade_out_st:.2f}:d={fade_out:.2f},"
                f"alimiter=limit=0.95[aout]"
            )
    elif preserve_orig:
        filter_parts.append(
            f"[0:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo,"
            f"volume={orig_vol:.2f},afade=t=in:st=0:d=0.25,afade=t=out:st={max(0.1, dur - 0.3):.2f}:d=0.30,"
            f"alimiter=limit=0.95[aout]"
        )
    else:
        inputs.extend(["-f", "lavfi", "-t", f"{dur:.2f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"])
        filter_parts.append("[1:a]aformat=sample_fmts=fltp:channel_layouts=stereo[aout]")

    cmd = [
        "ffmpeg", "-y", *inputs,
        "-filter_complex", ";".join(filter_parts),
        "-map", "[vout]", "-map", "[aout]",
        "-t", f"{dur:.2f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
        "-movflags", "+faststart", str(output_path),
    ]

    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0 or not output_path.exists():
        raise RuntimeError(f"Story slide render failed: {proc.stderr[-300:]}")

    slide.rendered_url = storage.to_public_url(output_path)
    return output_path

