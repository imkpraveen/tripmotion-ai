"""AI Travel Reel Generator and FFmpeg Video Rendering Engine."""

from __future__ import annotations

import subprocess
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.core.logging import logger
from app.models.schemas import (
    CaptionStyle,
    ColorGradePreset,
    EditingStyle,
    MediaItem,
    MediaType,
    MusicConfig,
    Project,
    ReelFormat,
    ReelProject,
    StabilizationIntensity,
    TimelineClip,
    TransitionType,
)
from app.services.ai_analyzer import analyze_project_media, build_analysis_report
from app.services.audio_service import detect_beat_timestamps, ensure_builtin_tracks, get_track_by_id
from app.services.caption_engine import generate_captions
from app.services.stabilization import stabilize_video_item


def find_system_font() -> str | None:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "C:/Windows/Fonts/arialbd.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            return c
    return None


_STYLE_DEFAULTS: dict[EditingStyle, dict] = {
    EditingStyle.CINEMATIC_TRAVEL: {
        "label": "Cinematic Travel",
        "clip_dur": 3.4,
        "transition": TransitionType.CROSSFADE,
        "color_grade": ColorGradePreset.CINEMATIC_TEAL_ORANGE,
        "default_track": "golden_horizon",
        "caption_style": CaptionStyle.CINEMATIC,
        "speed": 0.9,
    },
    EditingStyle.INSTAGRAM_TRENDING: {
        "label": "Instagram Trending",
        "clip_dur": 2.0,
        "transition": TransitionType.SLIDE_LEFT,
        "color_grade": ColorGradePreset.VIBRANT_TRAVEL,
        "default_track": "pulse_wanderlust",
        "caption_style": CaptionStyle.TRAVEL_INFLUENCER,
        "speed": 1.05,
    },
    EditingStyle.EMOTIONAL_MEMORIES: {
        "label": "Emotional Memories",
        "clip_dur": 3.6,
        "transition": TransitionType.DIP_TO_BLACK,
        "color_grade": ColorGradePreset.WARM_GOLDEN_HOUR,
        "default_track": "monsoon_memories",
        "caption_style": CaptionStyle.EMOTIONAL,
        "speed": 0.95,
    },
    EditingStyle.ADVENTURE_STYLE: {
        "label": "Adventure Style",
        "clip_dur": 2.2,
        "transition": TransitionType.ZOOM_IN,
        "color_grade": ColorGradePreset.VIBRANT_TRAVEL,
        "default_track": "summit_rush",
        "caption_style": CaptionStyle.ADVENTUROUS,
        "speed": 1.1,
    },
    EditingStyle.MINIMAL_AESTHETIC: {
        "label": "Minimal Aesthetic",
        "clip_dur": 3.0,
        "transition": TransitionType.CROSSFADE,
        "color_grade": ColorGradePreset.NATURAL,
        "default_track": "quiet_coast",
        "caption_style": CaptionStyle.MINIMAL,
        "speed": 1.0,
    },
}


def _color_grade_filter(preset: ColorGradePreset, brightness: float = 0.0, contrast: float = 1.0, saturation: float = 1.0) -> str:
    b = brightness
    c = contrast
    s = saturation
    if preset == ColorGradePreset.CINEMATIC_TEAL_ORANGE:
        c *= 1.08
        s *= 1.12
        return f"eq=brightness={b:.2f}:contrast={c:.2f}:saturation={s:.2f},colorbalance=rs=0.05:gs=-0.01:bs=-0.05:rm=0.03:bm=0.04"
    if preset == ColorGradePreset.WARM_GOLDEN_HOUR:
        b += 0.02
        s *= 1.15
        return f"eq=brightness={b:.2f}:contrast={c:.2f}:saturation={s:.2f},colorbalance=rs=0.08:gs=0.03:bs=-0.06"
    if preset == ColorGradePreset.MOODY_FILM:
        b -= 0.03
        c *= 1.15
        s *= 0.85
        return f"eq=brightness={b:.2f}:contrast={c:.2f}:saturation={s:.2f}"
    if preset == ColorGradePreset.VIBRANT_TRAVEL:
        c *= 1.10
        s *= 1.25
        return f"eq=brightness={b:.2f}:contrast={c:.2f}:saturation={s:.2f}"
    return f"eq=brightness={b:.2f}:contrast={c:.2f}:saturation={s:.2f}"


def _escape_drawtext(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\\'")
        .replace("%", "\\%")
        .replace("\n", " ")
    )


def _select_diverse_media(project: Project, max_clips: int) -> list[MediaItem]:
    """Select top-ranked media while avoiding repetitive consecutive scenes."""
    analyze_project_media(project.media_items)
    report = build_analysis_report(project.id, project.media_items)
    candidates = report.recommended_for_reel or [
        m for m in project.media_items if m.user_override_include is not False
    ]
    if not candidates:
        candidates = project.media_items

    # Diversify by scene tags so we don't put 5 identical beach shots in a row
    ordered: list[MediaItem] = []
    remaining = list(candidates)
    last_tag = ""
    while remaining and len(ordered) < max_clips:
        pick_idx = 0
        for idx, item in enumerate(remaining):
            tags = (
                item.photo_analysis.scene_tags
                if item.photo_analysis
                else (item.video_analysis.scene_tags if item.video_analysis else [])
            )
            primary = tags[0] if tags else ""
            if primary != last_tag:
                pick_idx = idx
                last_tag = primary
                break
        chosen = remaining.pop(pick_idx)
        ordered.append(chosen)
    return ordered


def build_reel_project(
    project: Project,
    style: EditingStyle = EditingStyle.CINEMATIC_TRAVEL,
    aspect_ratio: ReelFormat = ReelFormat.INSTAGRAM_REEL,
    target_duration: float = 18.0,
    music_track_id: str | None = None,
    caption_style: CaptionStyle | None = None,
    auto_stabilize: bool = True,
    beat_sync: bool = True,
) -> ReelProject:
    """Create a complete, editable ReelProject with beat-synced clips, stabilization, and captions."""
    ensure_builtin_tracks()
    cfg = _STYLE_DEFAULTS[style]
    chosen_caption_style = caption_style or cfg["caption_style"]
    track_id = music_track_id or cfg["default_track"]
    track = get_track_by_id(project.id, track_id)

    base_clip_dur = cfg["clip_dur"]
    num_clips = max(2, min(14, int(round(target_duration / base_clip_dur))))
    selected = _select_diverse_media(project, max_clips=num_clips)
    if not selected:
        raise ValueError("No media available in project to generate a reel.")

    # Auto-stabilize shaky video clips if requested
    if auto_stabilize:
        for item in selected:
            if (
                item.media_type == MediaType.VIDEO
                and item.video_analysis
                and item.video_analysis.needs_stabilization
                and item.stabilization.status in ("pending", "not_needed")
            ):
                item.stabilization = stabilize_video_item(item, intensity=StabilizationIntensity.MEDIUM)

    # Beat sync durations
    beats: list[float] = []
    if beat_sync and track and track.file_path.exists():
        beats = detect_beat_timestamps(track.file_path, max_duration=target_duration + 5.0)

    captions = generate_captions(project, selected, chosen_caption_style)
    clips: list[TimelineClip] = []
    elapsed = 0.0

    for idx, item in enumerate(selected):
        # Determine clip duration snapped to next beat if beat_sync enabled
        dur = target_duration / len(selected)
        if beats:
            target_end = elapsed + dur
            nearest = min(beats, key=lambda b: abs(b - target_end), default=target_end)
            if 1.4 <= (nearest - elapsed) <= 5.0:
                dur = round(nearest - elapsed, 2)
        dur = round(max(1.5, min(dur, 5.5)), 2)

        if item.media_type == MediaType.VIDEO and item.duration:
            seg_start = item.video_analysis.best_segment_start if item.video_analysis else 0.0
            seg_end = min(item.duration, seg_start + dur)
            actual_dur = round(max(1.0, seg_end - seg_start), 2)
        else:
            seg_start = 0.0
            seg_end = dur
            actual_dur = dur

        use_stab = bool(
            item.media_type == MediaType.VIDEO
            and item.stabilization.status == "stabilized"
            and item.stabilization.stabilized_url
        )
        src_url = item.stabilization.stabilized_url if use_stab else item.original_url

        clip_caption = ""
        if idx == 0:
            clip_caption = captions.opening_text
        elif idx == len(selected) - 1:
            clip_caption = captions.closing_text
        elif idx - 1 < len(captions.short_captions):
            clip_caption = captions.short_captions[idx - 1]

        loc_label = (
            project.locations[idx % len(project.locations)]
            if project.locations
            else ""
        )

        clips.append(
            TimelineClip(
                clip_id=str(uuid.uuid4())[:8],
                media_id=item.id,
                media_type=item.media_type,
                filename=item.filename,
                source_url=src_url or item.original_url,
                thumbnail_url=item.thumbnail_url,
                use_stabilized=use_stab,
                trim_start=round(seg_start, 2),
                trim_end=round(seg_end, 2),
                duration=actual_dur,
                transition=cfg["transition"],
                caption=clip_caption,
                location_label=loc_label,
                color_grade=cfg["color_grade"],
                speed=cfg["speed"] if item.media_type == MediaType.VIDEO else 1.0,
            )
        )
        elapsed += actual_dur

    now = datetime.now(timezone.utc).isoformat()
    music_cfg = MusicConfig(
        track_id=track.id if track else None,
        track_name=track.name if track else "None",
        track_url=track.url if track else None,
        beat_sync=beat_sync,
    )

    return ReelProject(
        id=str(uuid.uuid4()),
        project_id=project.id,
        name=f"{project.name} — {cfg['label']}",
        style=style,
        aspect_ratio=aspect_ratio,
        target_duration=round(sum(c.duration for c in clips), 2),
        clips=clips,
        music=music_cfg,
        captions=captions,
        created_at=now,
        updated_at=now,
    )


def render_reel_video(
    project: Project,
    reel: ReelProject,
    output_path: Path,
    width: int = 720,
    height: int = 1280,
    crf: int = 22,
    preset: str = "veryfast",
) -> Path:
    """Render a ReelProject timeline into an MP4 using FFmpeg with Ken Burns, color grading, titles, and music."""
    if not reel.clips:
        raise ValueError("Reel has no clips to render.")

    media_map = {m.id: m for m in project.media_items}
    font_path = find_system_font()

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        segment_paths: list[Path] = []

        for idx, clip in enumerate(reel.clips):
            item = media_map.get(clip.media_id)
            if not item:
                continue
            src = (
                Path(item.stabilization.stabilized_path)
                if (clip.use_stabilized and item.stabilization.stabilized_path and Path(item.stabilization.stabilized_path).exists())
                else Path(item.original_path)
            )
            if not src.exists():
                continue

            seg_out = tmp / f"seg_{idx:03d}.mp4"
            grade = _color_grade_filter(clip.color_grade, clip.brightness, clip.contrast, clip.saturation)

            # Build drawtext overlay if font available and caption present
            text_filter = ""
            if font_path and clip.caption:
                esc_cap = _escape_drawtext(clip.caption[:55])
                text_filter = (
                    f",drawtext=fontfile='{font_path}':text='{esc_cap}'"
                    f":fontcolor=white:fontsize={max(24, width // 22)}"
                    f":box=1:boxcolor=black@0.45:boxborderw=12"
                    f":x=(w-text_w)/2:y=h*0.80"
                )
            if font_path and clip.location_label:
                esc_loc = _escape_drawtext(clip.location_label[:32])
                text_filter += (
                    f",drawtext=fontfile='{font_path}':text='{esc_loc}'"
                    f":fontcolor=0xFDE68A:fontsize={max(18, width // 34)}"
                    f":box=1:boxcolor=black@0.45:boxborderw=8"
                    f":x=(w-text_w)/2:y=h*0.10"
                )

            dur = max(1.0, clip.duration)
            if item.media_type == MediaType.PHOTO:
                # Smooth Ken Burns zoom-in on photo
                fps = 30
                frames = int(dur * fps)
                vf = (
                    f"scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,"
                    f"crop={width * 2}:{height * 2},"
                    f"zoompan=z='min(zoom+0.0012,1.12)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps},"
                    f"{grade}{text_filter},format=yuv420p"
                )
                cmd = [
                    "ffmpeg",
                    "-y",
                    "-loop",
                    "1",
                    "-i",
                    str(src),
                    "-t",
                    f"{dur:.2f}",
                    "-vf",
                    vf,
                    "-c:v",
                    "libx264",
                    "-preset",
                    preset,
                    "-crf",
                    str(crf),
                    "-an",
                    str(seg_out),
                ]
            else:
                speed = max(0.5, min(2.0, clip.speed))
                pts_factor = 1.0 / speed
                vf = (
                    f"setpts={pts_factor:.3f}*PTS,"
                    f"scale={width}:{height}:force_original_aspect_ratio=increase,"
                    f"crop={width}:{height},fps=30,{grade}{text_filter},format=yuv420p"
                )
                cmd = [
                    "ffmpeg",
                    "-y",
                    "-ss",
                    f"{clip.trim_start:.2f}",
                    "-t",
                    f"{dur:.2f}",
                    "-i",
                    str(src),
                    "-vf",
                    vf,
                    "-c:v",
                    "libx264",
                    "-preset",
                    preset,
                    "-crf",
                    str(crf),
                    "-an",
                    str(seg_out),
                ]

            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            if proc.returncode == 0 and seg_out.exists():
                segment_paths.append(seg_out)
            else:
                logger.warning("Segment %s render error: %s", idx, proc.stderr[-200:])

        if not segment_paths:
            raise RuntimeError("No segments could be rendered for this reel.")

        # Concatenate segments via concat demuxer (fast, zero-reencode when same format)
        concat_list = tmp / "concat.txt"
        concat_list.write_text(
            "\n".join(f"file '{p.as_posix()}'" for p in segment_paths),
            encoding="utf-8",
        )
        video_only = tmp / "video_only.mp4"
        concat_cmd = [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-c",
            "copy",
            str(video_only),
        ]
        p_concat = subprocess.run(concat_cmd, capture_output=True, text=True, timeout=120)
        if p_concat.returncode != 0 or not video_only.exists():
            raise RuntimeError(f"Concat failed: {p_concat.stderr[-250:]}")

        # Mix background music with fade-in and fade-out
        track = get_track_by_id(project.id, reel.music.track_id) if reel.music.track_id else None
        total_dur = sum(c.duration for c in reel.clips)
        if track and track.file_path.exists():
            fade_out_start = max(0.5, total_dur - reel.music.fade_out)
            af = (
                f"volume={reel.music.volume:.2f},"
                f"afade=t=in:st=0:d={reel.music.fade_in:.2f},"
                f"afade=t=out:st={fade_out_start:.2f}:d={reel.music.fade_out:.2f}"
            )
            mux_cmd = [
                "ffmpeg",
                "-y",
                "-i",
                str(video_only),
                "-stream_loop",
                "-1",
                "-i",
                str(track.file_path),
                "-t",
                f"{total_dur:.2f}",
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-af",
                af,
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-shortest",
                "-movflags",
                "+faststart",
                str(output_path),
            ]
            p_mux = subprocess.run(mux_cmd, capture_output=True, text=True, timeout=120)
            if p_mux.returncode == 0 and output_path.exists():
                return output_path

        # Fallback: copy silent video with faststart
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(video_only), "-c", "copy", "-movflags", "+faststart", str(output_path)],
            capture_output=True,
            text=True,
            timeout=60,
        )
        return output_path
