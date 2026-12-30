"""AI Travel Reel Generator and FFmpeg xfade Cinematic Rendering Engine."""

from __future__ import annotations

import subprocess
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import settings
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
        "label": "Cinematic Travel Film",
        "clip_dur": 3.4,
        "min_dur": 2.4,
        "max_dur": 4.8,
        "transition": TransitionType.CROSSFADE,
        "xfade_name": "fade",
        "xfade_dur": 0.55,
        "color_grade": ColorGradePreset.CINEMATIC_TEAL_ORANGE,
        "default_track": "golden_horizon",
        "caption_style": CaptionStyle.CINEMATIC,
        "speed": 0.85,
        "vignette": True,
        "text_fade": 0.55,
    },
    EditingStyle.INSTAGRAM_TRENDING: {
        "label": "Instagram Trending Reel",
        "clip_dur": 1.8,
        "min_dur": 1.3,
        "max_dur": 2.5,
        "transition": TransitionType.SLIDE_LEFT,
        "xfade_name": "slideleft",
        "xfade_dur": 0.30,
        "color_grade": ColorGradePreset.VIBRANT_TRAVEL,
        "default_track": "pulse_wanderlust",
        "caption_style": CaptionStyle.TRAVEL_INFLUENCER,
        "speed": 1.1,
        "vignette": False,
        "text_fade": 0.20,
    },
    EditingStyle.EMOTIONAL_MEMORIES: {
        "label": "Emotional Travel Memories",
        "clip_dur": 3.8,
        "min_dur": 2.8,
        "max_dur": 5.0,
        "transition": TransitionType.DIP_TO_BLACK,
        "xfade_name": "fadeblack",
        "xfade_dur": 0.65,
        "color_grade": ColorGradePreset.WARM_GOLDEN_HOUR,
        "default_track": "monsoon_memories",
        "caption_style": CaptionStyle.EMOTIONAL,
        "speed": 0.92,
        "vignette": True,
        "text_fade": 0.65,
    },
    EditingStyle.ADVENTURE_STYLE: {
        "label": "Adventure Style",
        "clip_dur": 2.0,
        "min_dur": 1.4,
        "max_dur": 2.8,
        "transition": TransitionType.ZOOM_IN,
        "xfade_name": "circleopen",
        "xfade_dur": 0.35,
        "color_grade": ColorGradePreset.VIBRANT_TRAVEL,
        "default_track": "summit_rush",
        "caption_style": CaptionStyle.ADVENTUROUS,
        "speed": 1.15,
        "vignette": False,
        "text_fade": 0.25,
    },
    EditingStyle.MINIMAL_AESTHETIC: {
        "label": "Minimal Aesthetic",
        "clip_dur": 3.0,
        "min_dur": 2.2,
        "max_dur": 4.2,
        "transition": TransitionType.CROSSFADE,
        "xfade_name": "dissolve",
        "xfade_dur": 0.45,
        "color_grade": ColorGradePreset.NATURAL,
        "default_track": "quiet_coast",
        "caption_style": CaptionStyle.MINIMAL,
        "speed": 1.0,
        "vignette": False,
        "text_fade": 0.45,
    },
}

_TRANSITION_TO_XFADE: dict[TransitionType, str] = {
    TransitionType.CROSSFADE: "fade",
    TransitionType.SLIDE_LEFT: "slideleft",
    TransitionType.ZOOM_IN: "circleopen",
    TransitionType.DIP_TO_BLACK: "fadeblack",
    TransitionType.CUT: "fade",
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
    """Select top-ranked media ordered along a storytelling arc, avoiding repetitive consecutive scenes."""
    analyze_project_media(project.media_items)
    report = build_analysis_report(project.id, project.media_items)
    media_by_id = {m.id: m for m in project.media_items}

    if report.recommended_sequence:
        candidates = [media_by_id[mid] for mid in report.recommended_sequence if mid in media_by_id]
    else:
        candidates = report.recommended_for_reel or [
            m for m in project.media_items if m.user_override_include is not False
        ]
    if not candidates:
        candidates = project.media_items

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
    xfade_dur = cfg["xfade_dur"]
    num_clips = max(2, min(settings.max_reel_clips, int(round(target_duration / max(1.0, base_clip_dur - xfade_dur)))))
    selected = _select_diverse_media(project, max_clips=num_clips)
    if not selected:
        raise ValueError("No media available in project to generate a reel.")

    # If unique media items are fewer than num_clips for longer (45s/60s) reels,
    # cycle non-consecutively with distinct video windows while avoiding back-to-back duplicates.
    if len(selected) < num_clips and len(selected) >= 1:
        base_pool = list(selected)
        while len(selected) < num_clips:
            nxt = base_pool[len(selected) % len(base_pool)]
            if len(base_pool) > 1 and nxt.id == selected[-1].id:
                nxt = base_pool[(len(selected) + 1) % len(base_pool)]
            selected.append(nxt)

    if auto_stabilize:
        seen_stab: set[str] = set()
        for item in selected:
            if item.id in seen_stab:
                continue
            seen_stab.add(item.id)
            if (
                item.media_type == MediaType.VIDEO
                and item.video_analysis
                and item.video_analysis.needs_stabilization
                and item.stabilization.status in ("pending", "not_needed")
            ):
                item.stabilization = stabilize_video_item(item, intensity=StabilizationIntensity.MEDIUM)

    beats: list[float] = []
    if beat_sync and track and track.file_path.exists():
        beats = detect_beat_timestamps(track.file_path, max_duration=target_duration + 5.0)

    captions = generate_captions(project, selected, chosen_caption_style)
    clips: list[TimelineClip] = []
    elapsed = 0.0
    # Compensate for xfade overlap so actual rendered output matches target_duration
    gross_target = target_duration + max(0, len(selected) - 1) * xfade_dur
    per_clip_target = gross_target / len(selected)
    max_clip_dur = max(cfg["max_dur"], per_clip_target + 0.5) if target_duration >= 30.0 else cfg["max_dur"]
    occurrence_count: dict[str, int] = {}

    for idx, item in enumerate(selected):
        occ = occurrence_count.get(item.id, 0)
        occurrence_count[item.id] = occ + 1

        dur = per_clip_target
        if beats:
            target_end = elapsed + dur
            nearest = min(beats, key=lambda b: abs(b - target_end), default=target_end)
            if cfg["min_dur"] <= (nearest - elapsed) <= max_clip_dur:
                dur = round(nearest - elapsed, 2)
        dur = round(max(cfg["min_dur"], min(dur, max_clip_dur)), 2)

        speed = cfg["speed"] if item.media_type == MediaType.VIDEO else 1.0
        if item.media_type == MediaType.VIDEO and item.duration:
            base_start = item.video_analysis.best_segment_start if item.video_analysis else 0.0
            # Offset start on subsequent occurrences so we don't repeat the exact same frames
            seg_start = (base_start + occ * 2.5) % max(0.5, item.duration - 1.2) if occ > 0 else base_start
            max_out_from_src = max(1.2, (item.duration - seg_start) / max(0.5, speed))
            actual_dur = round(min(dur, max_out_from_src), 2)
            seg_end = round(min(item.duration, seg_start + actual_dur * speed), 2)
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
                speed=speed,
                keep_original_audio=(item.media_type == MediaType.VIDEO),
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

    est_final_dur = max(1.5, sum(c.duration for c in clips) - max(0, len(clips) - 1) * xfade_dur)
    return ReelProject(
        id=str(uuid.uuid4()),
        project_id=project.id,
        name=f"{project.name} — {cfg['label']}",
        style=style,
        aspect_ratio=aspect_ratio,
        target_duration=round(est_final_dur, 2),
        clips=clips,
        music=music_cfg,
        captions=captions,
        created_at=now,
        updated_at=now,
    )


def regenerate_clip_in_reel(project: Project, reel: ReelProject, clip_id: str) -> ReelProject:
    """Replace a specific scene in a reel with the next best unused media item."""
    idx = next((i for i, c in enumerate(reel.clips) if c.clip_id == clip_id), None)
    if idx is None:
        raise ValueError("Clip not found in reel")

    used_ids = {c.media_id for c in reel.clips}
    candidates = [
        m
        for m in project.media_items
        if m.id not in used_ids and m.user_override_include is not False
    ]
    if not candidates:
        candidates = [m for m in project.media_items if m.id != reel.clips[idx].media_id]
    if not candidates:
        raise ValueError("No alternative media available to replace this clip.")

    candidates.sort(
        key=lambda m: (
            m.photo_analysis.quality_score
            if m.photo_analysis
            else (m.video_analysis.quality_score if m.video_analysis else 50.0)
        ),
        reverse=True,
    )
    replacement = candidates[0]
    old = reel.clips[idx]
    use_stab = bool(
        replacement.media_type == MediaType.VIDEO
        and replacement.stabilization.status == "stabilized"
        and replacement.stabilization.stabilized_url
    )
    seg_start = (
        replacement.video_analysis.best_segment_start
        if (replacement.media_type == MediaType.VIDEO and replacement.video_analysis)
        else 0.0
    )
    dur = old.duration
    if replacement.media_type == MediaType.VIDEO and replacement.duration:
        dur = round(min(old.duration, max(1.2, replacement.duration - seg_start)), 2)

    reel.clips[idx] = TimelineClip(
        clip_id=old.clip_id,
        media_id=replacement.id,
        media_type=replacement.media_type,
        filename=replacement.filename,
        source_url=(replacement.stabilization.stabilized_url if use_stab else replacement.original_url) or replacement.original_url,
        thumbnail_url=replacement.thumbnail_url,
        use_stabilized=use_stab,
        trim_start=round(seg_start, 2),
        trim_end=round(seg_start + dur, 2),
        duration=dur,
        transition=old.transition,
        caption=old.caption,
        location_label=old.location_label,
        color_grade=old.color_grade,
        brightness=old.brightness,
        contrast=old.contrast,
        saturation=old.saturation,
        speed=old.speed,
    )
    reel.target_duration = round(sum(c.duration for c in reel.clips), 2)
    reel.updated_at = datetime.now(timezone.utc).isoformat()
    return reel


def _probe_duration_and_audio(path: Path) -> tuple[float, bool]:
    """Return (duration_seconds, has_audio_stream) via ffprobe."""
    proc = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration:stream=codec_type",
            "-of", "default=noprint_wrappers=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        timeout=10,
    )
    dur = 0.0
    has_audio = False
    for line in (proc.stdout or "").splitlines():
        if line.startswith("codec_type=audio"):
            has_audio = True
        elif line.startswith("duration="):
            try:
                dur = float(line.split("=", 1)[1].strip())
            except ValueError:
                pass
    return dur, has_audio


def render_reel_video(
    project: Project,
    reel: ReelProject,
    output_path: Path,
    width: int = 720,
    height: int = 1280,
    crf: int = 22,
    preset: str = "veryfast",
) -> Path:
    """Render a ReelProject timeline into an MP4 with exact xfade timing, speed-adjusted clips, and ducked audio."""
    if not reel.clips:
        raise ValueError("Reel has no clips to render.")

    media_map = {m.id: m for m in project.media_items}
    font_path = find_system_font()
    style_cfg = _STYLE_DEFAULTS.get(reel.style, _STYLE_DEFAULTS[EditingStyle.CINEMATIC_TRAVEL])

    preserve_orig_global = bool(reel.music.preserve_original_audio)
    orig_vol = max(0.0, min(1.5, reel.music.original_audio_volume))
    music_vol = max(0.0, min(1.5, reel.music.volume))
    duck_music = bool(reel.music.duck_music)
    any_orig_audio = False

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        segment_paths: list[Path] = []
        segment_durations: list[float] = []
        segment_transitions: list[TransitionType] = []

        total_clips = len(reel.clips)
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
            vignette_f = ",vignette=PI/6" if style_cfg["vignette"] else ""

            dur = max(1.2, clip.duration)
            speed = max(0.5, min(2.0, clip.speed)) if item.media_type == MediaType.VIDEO else 1.0

            if item.media_type == MediaType.VIDEO and item.duration:
                avail_src = max(0.5, item.duration - clip.trim_start)
                input_dur = min(avail_src, dur * speed)
                target_out_dur = max(1.0, input_dur / speed)
            else:
                input_dur = dur
                target_out_dur = dur

            fade_t = min(style_cfg["text_fade"], target_out_dur * 0.35)
            alpha_expr = f"if(lt(t,{fade_t:.2f}),t/{fade_t:.2f},if(gt(t,{target_out_dur - fade_t:.2f}),({target_out_dur:.2f}-t)/{fade_t:.2f},1))"

            video_fade = ""
            if idx == 0:
                video_fade += ",fade=t=in:st=0:d=0.6"
            if idx == total_clips - 1:
                video_fade += f",fade=t=out:st={max(0.2, target_out_dur - 0.7):.2f}:d=0.7"

            text_filter = ""
            if font_path and clip.caption:
                esc_cap = _escape_drawtext(clip.caption[:55])
                is_title = idx in (0, total_clips - 1)
                fsize = max(26, width // 18) if is_title else max(22, width // 24)
                y_pos = "h*0.46" if (is_title and reel.style == EditingStyle.CINEMATIC_TRAVEL) else "h*0.79"
                text_filter = (
                    f",drawtext=fontfile='{font_path}':text='{esc_cap}'"
                    f":fontcolor=white:fontsize={fsize}:alpha='{alpha_expr}'"
                    f":box=1:boxcolor=black@0.48:boxborderw=14"
                    f":x=(w-text_w)/2:y={y_pos}"
                )
            if font_path and clip.location_label:
                esc_loc = _escape_drawtext(clip.location_label[:32])
                text_filter += (
                    f",drawtext=fontfile='{font_path}':text='{esc_loc}'"
                    f":fontcolor=0xFDE68A:fontsize={max(18, width // 34)}:alpha='{alpha_expr}'"
                    f":box=1:boxcolor=black@0.48:boxborderw=9"
                    f":x=(w-text_w)/2:y=h*0.09"
                )

            if item.media_type == MediaType.PHOTO:
                fps = 30
                frames = int(round(target_out_dur * fps))
                vf = (
                    f"scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,"
                    f"crop={width * 2}:{height * 2},"
                    f"zoompan=z='min(zoom+0.0012,1.12)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps},"
                    f"{grade}{vignette_f}{video_fade}{text_filter},format=yuv420p"
                )
                cmd = [
                    "ffmpeg", "-y", "-loop", "1", "-t", f"{target_out_dur:.3f}", "-i", str(src),
                    "-f", "lavfi", "-t", f"{target_out_dur:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                    "-filter_complex", f"[0:v]{vf}[vout];[1:a]aformat=sample_fmts=fltp:channel_layouts=stereo[aout]",
                    "-map", "[vout]", "-map", "[aout]",
                    "-t", f"{target_out_dur:.3f}",
                    "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
                    "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                    str(seg_out),
                ]
            else:
                pts_factor = 1.0 / speed
                vf = (
                    f"setpts={pts_factor:.4f}*PTS,"
                    f"scale={width}:{height}:force_original_aspect_ratio=increase,"
                    f"crop={width}:{height},fps=30,{grade}{vignette_f}{video_fade}{text_filter},format=yuv420p"
                )
                _, src_has_audio = _probe_duration_and_audio(src)
                use_orig_audio = bool(preserve_orig_global and clip.keep_original_audio and src_has_audio)
                if use_orig_audio:
                    any_orig_audio = True
                    af_parts = [
                        "[0:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo",
                        f"atempo={speed:.3f}",
                        f"volume={orig_vol:.2f}",
                        "afade=t=in:st=0:d=0.15",
                        f"afade=t=out:st={max(0.1, target_out_dur - 0.2):.2f}:d=0.20[aout]",
                    ]
                    cmd = [
                        "ffmpeg", "-y", "-ss", f"{clip.trim_start:.3f}", "-t", f"{input_dur:.3f}", "-i", str(src),
                        "-filter_complex", f"[0:v]{vf}[vout];{','.join(af_parts)}",
                        "-map", "[vout]", "-map", "[aout]",
                        "-t", f"{target_out_dur:.3f}",
                        "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
                        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                        str(seg_out),
                    ]
                else:
                    cmd = [
                        "ffmpeg", "-y", "-ss", f"{clip.trim_start:.3f}", "-t", f"{input_dur:.3f}", "-i", str(src),
                        "-f", "lavfi", "-t", f"{target_out_dur:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                        "-filter_complex", f"[0:v]{vf}[vout];[1:a]aformat=sample_fmts=fltp:channel_layouts=stereo[aout]",
                        "-map", "[vout]", "-map", "[aout]",
                        "-t", f"{target_out_dur:.3f}",
                        "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
                        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                        str(seg_out),
                    ]

            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            if proc.returncode == 0 and seg_out.exists():
                actual_seg_dur, _ = _probe_duration_and_audio(seg_out)
                segment_paths.append(seg_out)
                segment_durations.append(actual_seg_dur if actual_seg_dur > 0.2 else target_out_dur)
                segment_transitions.append(clip.transition)
            else:
                logger.warning("Segment %s render error: %s", idx, proc.stderr[-250:])

        if not segment_paths:
            raise RuntimeError("No segments could be rendered for this reel.")

        video_only = tmp / "video_only.mp4"
        xfade_dur = style_cfg["xfade_dur"]
        use_xfade = len(segment_paths) >= 2 and all(d > xfade_dur + 0.35 for d in segment_durations)

        if use_xfade:
            inputs: list[str] = []
            for p in segment_paths:
                inputs.extend(["-i", str(p)])
            filter_parts: list[str] = []
            prev_v = "[0:v]"
            prev_a = "[0:a]"
            running_offset = segment_durations[0] - xfade_dur
            for i in range(1, len(segment_paths)):
                tr = segment_transitions[i - 1]
                xf_name = _TRANSITION_TO_XFADE.get(tr, style_cfg["xfade_name"])
                xf_d = 0.05 if tr == TransitionType.CUT else xfade_dur
                out_v = "[vout]" if i == len(segment_paths) - 1 else f"[vx{i}]"
                out_a = "[aorig_mix]" if i == len(segment_paths) - 1 else f"[ax{i}]"
                filter_parts.append(
                    f"{prev_v}[{i}:v]xfade=transition={xf_name}:duration={xf_d:.3f}:offset={max(0.1, running_offset):.3f}{out_v}"
                )
                filter_parts.append(
                    f"{prev_a}[{i}:a]acrossfade=d={xf_d:.3f}:c1=tri:c2=tri{out_a}"
                )
                prev_v = out_v
                prev_a = out_a
                running_offset += segment_durations[i] - xf_d

            xf_cmd = [
                "ffmpeg", "-y", *inputs,
                "-filter_complex", ";".join(filter_parts),
                "-map", "[vout]", "-map", "[aorig_mix]",
                "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                str(video_only),
            ]
            p_xf = subprocess.run(xf_cmd, capture_output=True, text=True, timeout=240)
            if p_xf.returncode != 0 or not video_only.exists():
                logger.warning("xfade fallback to concat: %s", p_xf.stderr[-250:])
                use_xfade = False

        if not use_xfade:
            concat_list = tmp / "concat.txt"
            concat_list.write_text("\n".join(f"file '{p.as_posix()}'" for p in segment_paths), encoding="utf-8")
            p_concat = subprocess.run(
                ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(video_only)],
                capture_output=True, text=True, timeout=120,
            )
            if p_concat.returncode != 0 or not video_only.exists():
                raise RuntimeError(f"Concat failed: {p_concat.stderr[-250:]}")

        actual_total_dur, _ = _probe_duration_and_audio(video_only)
        total_dur = actual_total_dur if actual_total_dur > 0.5 else max(1.5, sum(segment_durations))
        track = get_track_by_id(project.id, reel.music.track_id) if reel.music.track_id else None

        if track and track.file_path.exists():
            fade_out_start = max(0.3, total_dur - reel.music.fade_out)
            eff_music_vol = music_vol * 0.65 if (any_orig_audio and duck_music) else music_vol
            music_filter = (
                f"[1:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"volume={eff_music_vol:.2f},"
                f"afade=t=in:st=0:d={min(reel.music.fade_in, total_dur * 0.3):.2f},"
                f"afade=t=out:st={fade_out_start:.2f}:d={min(reel.music.fade_out, total_dur * 0.3):.2f}"
            )
            if any_orig_audio:
                fc = (
                    f"[0:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo[aorig];"
                    f"{music_filter}[amusic];"
                    f"[aorig][amusic]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[aout]"
                )
            else:
                fc = f"{music_filter},alimiter=limit=0.95[aout]"

            mux_cmd = [
                "ffmpeg", "-y", "-i", str(video_only), "-stream_loop", "-1", "-i", str(track.file_path),
                "-t", f"{total_dur:.3f}",
                "-filter_complex", fc,
                "-map", "0:v:0", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                "-shortest", "-movflags", "+faststart",
                str(output_path),
            ]
            p_mux = subprocess.run(mux_cmd, capture_output=True, text=True, timeout=120)
            if p_mux.returncode == 0 and output_path.exists():
                return output_path

        subprocess.run(
            ["ffmpeg", "-y", "-i", str(video_only), "-c", "copy", "-movflags", "+faststart", str(output_path)],
            capture_output=True, text=True, timeout=60,
        )
        return output_path

