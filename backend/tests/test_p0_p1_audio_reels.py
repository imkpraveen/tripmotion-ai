"""Phase 5 verification tests for Story audio normalization, 30/45/60s Reels, slow-mo xfade, and original audio mixing."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

from app.models.schemas import (
    EditingStyle,
    ExportFormat,
    MediaItem,
    MusicConfig,
    ProjectCreate,
    ReelFormat,
)
from app.services.export_engine import export_reel, export_story_sequence
from app.services.media_service import ingest_uploaded_media
from app.services.project_store import project_store
from app.services.reel_generator import build_reel_project, render_reel_video
from app.services.story_generator import generate_story_sequence


def _make_photo(path: Path, color: tuple[int, int, int], label: str) -> None:
    img = np.zeros((720, 1280, 3), dtype=np.uint8)
    img[:] = color
    cv2.rectangle(img, (80, 80), (1200, 640), (240, 240, 240), 6)
    cv2.putText(img, label, (160, 360), cv2.FONT_HERSHEY_SIMPLEX, 2.0, (255, 255, 255), 5)
    cv2.imwrite(str(path), img)


def _make_video_with_audio(path: Path, dur_s: float = 4.0, fps: int = 30) -> None:
    raw = path.with_suffix(".raw.mp4")
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(raw), fourcc, fps, (720, 1280))
    for i in range(int(dur_s * fps)):
        frame = np.zeros((1280, 720, 3), dtype=np.uint8)
        frame[:] = (30, 90 + (i % 100), 150)
        cv2.circle(frame, (360, 400 + (i * 3) % 400), 70, (255, 220, 100), -1)
        writer.write(frame)
    writer.release()

    # Mux a clean 440Hz sine tone so original video audio stream exists
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(raw),
            "-f", "lavfi", "-t", f"{dur_s:.2f}", "-i", "sine=frequency=440:sample_rate=44100",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-shortest", str(path),
        ],
        check=True, capture_output=True,
    )
    raw.unlink(missing_ok=True)


def _ffprobe(path: Path) -> dict:
    proc = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate",
            "-of", "json", str(path),
        ],
        check=True, capture_output=True, text=True,
    )
    return json.loads(proc.stdout)


def _assert_av_streams(path: Path, width: int, height: int, min_dur: float, max_dur: float) -> dict:
    info = _ffprobe(path)
    streams = info["streams"]
    v = next((s for s in streams if s["codec_type"] == "video"), None)
    a = next((s for s in streams if s["codec_type"] == "audio"), None)
    assert v is not None, f"Missing video stream in {path}"
    assert a is not None, f"Missing audio stream in {path}"
    assert v["codec_name"] == "h264"
    assert a["codec_name"] == "aac"
    assert (v["width"], v["height"]) == (width, height)
    assert v["r_frame_rate"] in ("30/1", "30000/1001")
    dur = float(info["format"]["duration"])
    assert min_dur <= dur <= max_dur, f"Duration {dur}s outside [{min_dur}, {max_dur}] for {path}"
    return info


def test_story_photos_videos_and_mixed_audio(tmp_path: Path) -> None:
    p_photo_only = project_store.create_project(ProjectCreate(name="Story Photos Only", locations=["Kochi"], travel_dates="Dec 2026"))
    p_video_only = project_store.create_project(ProjectCreate(name="Story Videos Only", locations=["Munnar"], travel_dates="Dec 2026"))
    p_mixed = project_store.create_project(ProjectCreate(name="Story Mixed", locations=["Alleppey"], travel_dates="Dec 2026"))

    try:
        photos: list[MediaItem] = []
        for idx, col in enumerate([(40, 120, 40), (120, 80, 40), (40, 80, 180)]):
            fp = tmp_path / f"p_{idx}.jpg"
            _make_photo(fp, col, f"KERALA_{idx}")
            with open(fp, "rb") as f:
                photos.append(ingest_uploaded_media(p_photo_only.id, fp.name, f, fp.stat().st_size))

        v1_path = tmp_path / "v1.mp4"
        v2_path = tmp_path / "v2.mp4"
        _make_video_with_audio(v1_path, dur_s=4.0)
        _make_video_with_audio(v2_path, dur_s=4.0)

        # 1. Photos only Story
        p_photo_only.media_items = photos
        project_store.save_project(p_photo_only)
        s_photos = generate_story_sequence(p_photo_only, max_slides=3, music_track_id="quiet_coast")
        rec_p = export_story_sequence(p_photo_only, s_photos, ExportFormat.STORY_9_16_SLIDES)
        comb_p = Path(p_photo_only.media_items[0].original_path).parents[1] / "exports" / rec_p.filename
        _assert_av_streams(comb_p, 1080, 1920, 10.0, 14.0)

        # 2. Videos only Story
        v_items = []
        for vp in (v1_path, v2_path):
            with open(vp, "rb") as f:
                v_items.append(ingest_uploaded_media(p_video_only.id, vp.name, f, vp.stat().st_size))
        p_video_only.media_items = v_items
        project_store.save_project(p_video_only)
        s_videos = generate_story_sequence(p_video_only, max_slides=3, music_track_id="golden_horizon")
        rec_v = export_story_sequence(p_video_only, s_videos, ExportFormat.STORY_9_16_SLIDES)
        comb_v = Path(p_video_only.media_items[0].original_path).parents[1] / "exports" / rec_v.filename
        _assert_av_streams(comb_v, 1080, 1920, 8.0, 16.0)

        # 3. Mixed Photos + Videos Story
        mixed_items = []
        for fp in (tmp_path / "p_0.jpg", tmp_path / "p_1.jpg"):
            with open(fp, "rb") as f:
                mixed_items.append(ingest_uploaded_media(p_mixed.id, fp.name, f, fp.stat().st_size))
        for vp in (v1_path, v2_path):
            with open(vp, "rb") as f:
                mixed_items.append(ingest_uploaded_media(p_mixed.id, vp.name, f, vp.stat().st_size))
        p_mixed.media_items = mixed_items
        project_store.save_project(p_mixed)
        s_mixed = generate_story_sequence(p_mixed, max_slides=4, music_track_id="quiet_coast")
        rec_m = export_story_sequence(p_mixed, s_mixed, ExportFormat.STORY_9_16_SLIDES)
        comb_m = Path(p_mixed.media_items[0].original_path).parents[1] / "exports" / rec_m.filename
        _assert_av_streams(comb_m, 1080, 1920, 14.0, 18.0)
    finally:
        for pid in (p_photo_only.id, p_video_only.id, p_mixed.id):
            project_store.delete_project(pid)


def test_reels_30_45_60_slowmo_and_original_audio(tmp_path: Path) -> None:
    proj = project_store.create_project(ProjectCreate(name="Kerala 60s Reel Test", locations=["Munnar", "Alleppey"], travel_dates="Dec 2026"))
    try:
        items: list[MediaItem] = []
        for idx in range(6):
            fp = tmp_path / f"scenic_{idx}.jpg"
            _make_photo(fp, (30 + idx * 30, 100, 160 - idx * 20), f"SCENE_{idx}")
            with open(fp, "rb") as f:
                items.append(ingest_uploaded_media(proj.id, fp.name, f, fp.stat().st_size))

        for v_idx in range(2):
            vp = tmp_path / f"clip_{v_idx}.mp4"
            _make_video_with_audio(vp, dur_s=5.0)
            with open(vp, "rb") as f:
                items.append(ingest_uploaded_media(proj.id, vp.name, f, vp.stat().st_size))

        proj.media_items = items
        project_store.save_project(proj)

        # Test 30s, 45s, and 60s Reel durations + slow-motion Cinematic style + original audio mixing
        for target_sec in (30.0, 45.0, 60.0):
            reel = build_reel_project(
                proj,
                style=EditingStyle.CINEMATIC_TRAVEL,  # speed=0.85 slow-mo on video clips
                aspect_ratio=ReelFormat.INSTAGRAM_REEL,
                target_duration=target_sec,
                auto_stabilize=False,
                beat_sync=True,
            )
            reel.music = MusicConfig(
                track_id="golden_horizon",
                track_name="Golden Horizon",
                volume=0.75,
                fade_in=1.0,
                fade_out=1.5,
                preserve_original_audio=True,
                original_audio_volume=0.40,
                duck_music=True,
            )
            out_preview = tmp_path / f"reel_{int(target_sec)}.mp4"
            render_reel_video(proj, reel, out_preview, width=720, height=1280, crf=24, preset="ultrafast")
            _assert_av_streams(out_preview, 720, 1280, target_sec - 5.0, target_sec + 5.0)

        # Verify 1080x1920 full HD export on 30s reel
        reel_hd = build_reel_project(
            proj,
            style=EditingStyle.INSTAGRAM_TRENDING,
            aspect_ratio=ReelFormat.INSTAGRAM_REEL,
            target_duration=30.0,
            auto_stabilize=False,
            beat_sync=True,
        )
        rec_hd = export_reel(proj, reel_hd, ExportFormat.REEL_9_16)
        hd_path = Path(proj.media_items[0].original_path).parents[1] / "exports" / rec_hd.filename
        _assert_av_streams(hd_path, 1080, 1920, 25.0, 35.0)
    finally:
        project_store.delete_project(proj.id)
