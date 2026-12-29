"""Tests for Reel Generation, Story Generation, Music Beat-Sync, Captions, and MP4 Export."""

import time
from pathlib import Path
from fastapi.testclient import TestClient

from app.services.audio_service import detect_beat_timestamps, ensure_builtin_tracks


def _wait_for_job(client: TestClient, job_id: str, timeout: float = 60.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        j = client.get(f"/api/jobs/{job_id}").json()
        if j["status"] in ("completed", "failed", "cancelled"):
            return j
        time.sleep(0.5)
    raise TimeoutError(f"Job {job_id} timed out")


def test_music_beats_reel_story_and_export(client: TestClient, synthetic_media_dir: Path):
    # 1. Verify built-in music tracks & beat detection
    tracks = ensure_builtin_tracks()
    assert len(tracks) >= 5
    beats = detect_beat_timestamps(tracks[0].file_path, max_duration=15.0)
    assert len(beats) >= 3

    # 2. Create project & upload photo + video
    proj = client.post(
        "/api/projects",
        json={
            "name": "Kerala Solo Trip",
            "locations": ["Fort Kochi", "Munnar"],
            "travel_dates": "Dec 2026",
            "description": "Coastal breeze and tea hills.",
        },
    ).json()
    pid = proj["id"]

    with open(synthetic_media_dir / "sharp_beach.jpg", "rb") as f1, open(
        synthetic_media_dir / "steady_clip.mp4", "rb"
    ) as f2:
        up = client.post(
            f"/api/projects/{pid}/media/upload",
            files=[
                ("files", ("sharp_beach.jpg", f1, "image/jpeg")),
                ("files", ("steady_clip.mp4", f2, "video/mp4")),
            ],
        )
    assert up.status_code == 200

    # 3. Generate Reel
    reel_job = client.post(
        f"/api/projects/{pid}/reels/generate",
        json={
            "style": "cinematic_travel",
            "aspect_ratio": "9:16",
            "target_duration": 8.0,
            "music_track_id": "golden_horizon",
            "caption_style": "cinematic",
            "auto_stabilize": True,
            "beat_sync": True,
        },
    ).json()
    done_reel = _wait_for_job(client, reel_job["job_id"], timeout=90.0)
    assert done_reel["status"] == "completed", done_reel.get("error")
    reel = done_reel["result"]
    assert len(reel["clips"]) >= 2
    assert reel["captions"]["reel_title"] == "Kerala Solo Trip"

    # 4. Export 9:16 Reel MP4 and verify with ffprobe
    exp_job = client.post(
        f"/api/projects/{pid}/exports",
        json={"reel_id": reel["id"], "export_format": "reel_9_16"},
    ).json()
    done_exp = _wait_for_job(client, exp_job["job_id"], timeout=90.0)
    assert done_exp["status"] == "completed", done_exp.get("error")
    exp_rec = done_exp["result"]
    assert exp_rec["width"] == 1080
    assert exp_rec["height"] == 1920
    assert exp_rec["file_size"] > 10000

    # Verify via download URL
    dl = client.get(exp_rec["download_url"])
    assert dl.status_code == 200
    assert len(dl.content) == exp_rec["file_size"]

    # 5. Generate Instagram Story Sequence
    st_res = client.post(
        f"/api/projects/{pid}/stories/generate",
        json={"caption_style": "aesthetic", "max_slides": 4},
    )
    assert st_res.status_code == 200
    story = st_res.json()
    assert len(story["slides"]) >= 2

    # 6. Export Story slides
    st_exp_job = client.post(
        f"/api/projects/{pid}/exports",
        json={"story_id": story["id"], "export_format": "story_9_16_slides"},
    ).json()
    done_st_exp = _wait_for_job(client, st_exp_job["job_id"], timeout=90.0)
    assert done_st_exp["status"] == "completed", done_st_exp.get("error")
    assert len(done_st_exp["result"]["slide_urls"]) >= 2

    client.delete(f"/api/projects/{pid}")
