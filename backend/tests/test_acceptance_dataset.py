"""Priority 6: Real-World Acceptance Test Suite with diverse travel dataset and ffprobe verification."""

import json
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.core.config import settings


def _wait_for_job(client: TestClient, job_id: str, timeout: float = 120.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        j = client.get(f"/api/jobs/{job_id}").json()
        if j["status"] in ("completed", "failed", "cancelled"):
            return j
        time.sleep(0.5)
    raise TimeoutError(f"Job {job_id} timed out")


def _ffprobe_verify(mp4_path: Path, expected_w: int, expected_h: int, require_audio: bool = True) -> dict:
    assert mp4_path.exists(), f"Missing MP4: {mp4_path}"
    proc = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries",
            "stream=codec_type,codec_name,width,height:format=duration",
            "-of", "json", str(mp4_path),
        ],
        capture_output=True, text=True, check=True,
    )
    info = json.loads(proc.stdout)
    streams = info.get("streams", [])
    v_streams = [s for s in streams if s.get("codec_type") == "video"]
    a_streams = [s for s in streams if s.get("codec_type") == "audio"]
    assert len(v_streams) == 1
    assert v_streams[0]["codec_name"] == "h264"
    assert int(v_streams[0]["width"]) == expected_w
    assert int(v_streams[0]["height"]) == expected_h
    if require_audio:
        assert len(a_streams) == 1
        assert a_streams[0]["codec_name"] == "aac"
    dur = float(info["format"]["duration"])
    assert dur > 1.0
    return {"width": expected_w, "height": expected_h, "duration": dur, "has_audio": len(a_streams) > 0}


def test_real_world_travel_acceptance_pipeline(client: TestClient, tmp_path: Path):
    # 1. Build diverse sample travel dataset
    ds = tmp_path / "travel_dataset"
    ds.mkdir()

    # Landscape beach photo (1280x720)
    beach = np.zeros((720, 1280, 3), dtype=np.uint8)
    beach[:280, :] = (215, 165, 70)
    beach[280:460, :] = (70, 175, 220)
    beach[460:, :] = (185, 135, 55)
    for x in range(80, 1200, 90):
        cv2.line(beach, (x, 280), (x + 40, 440), (245, 245, 245), 3)
    cv2.imwrite(str(ds / "landscape_beach.jpg"), beach)

    # Portrait temple photo (720x1280, warm ochre symmetrical heritage)
    temple = np.full((1280, 720, 3), (65, 120, 185), dtype=np.uint8)
    cv2.rectangle(temple, (180, 350), (540, 1050), (80, 140, 200), -1)
    for y in range(400, 1000, 60):
        cv2.rectangle(temple, (220, y), (500, y + 25), (40, 80, 130), 3)
    cv2.imwrite(str(ds / "portrait_temple.jpg"), temple)

    # Square nature photo (800x800)
    nature = np.full((800, 800, 3), (45, 150, 55), dtype=np.uint8)
    for x in range(50, 750, 70):
        cv2.circle(nature, (x, 400), 45, (30, 190, 80), 4)
    cv2.imwrite(str(ds / "square_nature.jpg"), nature)

    # Low-light night scene (1280x720)
    night = np.full((720, 1280, 3), (25, 20, 30), dtype=np.uint8)
    for x in range(150, 1150, 160):
        cv2.circle(night, (x, 360), 18, (80, 210, 250), -1)
    cv2.imwrite(str(ds / "night_city.jpg"), night)

    # Smooth pan 720p @ 24fps
    fourcc = cv2.VideoWriter_fourcc(*"MJPG")
    pan_avi = ds / "pan.avi"
    w_pan = cv2.VideoWriter(str(pan_avi), fourcc, 24.0, (640, 360))
    canvas = cv2.resize(beach, (960, 360))
    for i in range(48):
        x0 = i * 4
        w_pan.write(canvas[:, x0 : x0 + 640])
    w_pan.release()
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(pan_avi), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(ds / "smooth_pan_24fps.mp4")],
        check=True, capture_output=True,
    )

    # Vertical static 30fps (360x640)
    vert_avi = ds / "vert.avi"
    w_vert = cv2.VideoWriter(str(vert_avi), fourcc, 30.0, (360, 640))
    v_frame = cv2.resize(temple, (360, 640))
    for _ in range(60):
        w_vert.write(v_frame)
    w_vert.release()
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(vert_avi), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(ds / "vertical_30fps.mp4")],
        check=True, capture_output=True,
    )

    # Shaky handheld 480p @ 30fps
    shaky_avi = ds / "shaky.avi"
    w_shaky = cv2.VideoWriter(str(shaky_avi), fourcc, 30.0, (640, 480))
    large = cv2.resize(beach, (800, 620))
    rng = np.random.default_rng(7)
    for i in range(75):
        dx = int(18 * np.sin(i * 1.1) + rng.integers(-8, 8))
        dy = int(14 * np.cos(i * 1.3) + rng.integers(-6, 6))
        w_shaky.write(large[70 + dy : 70 + dy + 480, 80 + dx : 80 + dx + 640])
    w_shaky.release()
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(shaky_avi), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(ds / "shaky_handheld_30fps.mp4")],
        check=True, capture_output=True,
    )

    # 2. Create project & upload dataset
    proj = client.post(
        "/api/projects",
        json={
            "name": "South India Heritage & Coast",
            "locations": ["Fort Kochi", "Madurai", "Munnar"],
            "travel_dates": "Dec 2026",
            "description": "Temples, coast, and misty hills.",
        },
    ).json()
    pid = proj["id"]

    upload_files = [
        ("landscape_beach.jpg", "image/jpeg"),
        ("portrait_temple.jpg", "image/jpeg"),
        ("square_nature.jpg", "image/jpeg"),
        ("night_city.jpg", "image/jpeg"),
        ("smooth_pan_24fps.mp4", "video/mp4"),
        ("vertical_30fps.mp4", "video/mp4"),
        ("shaky_handheld_30fps.mp4", "video/mp4"),
    ]
    opened = []
    try:
        multipart = []
        for fn, mime in upload_files:
            f = open(ds / fn, "rb")
            opened.append(f)
            multipart.append(("files", (fn, f, mime)))
        up = client.post(f"/api/projects/{pid}/media/upload", files=multipart)
        assert up.status_code == 200
        assert len(up.json()["uploaded"]) == 7
    finally:
        for f in opened:
            f.close()

    # 3. Run AI Media Intelligence
    report = client.post(f"/api/projects/{pid}/analysis/run-sync").json()
    assert report["total_media"] == 7
    assert len(report["recommended_sequence"]) >= 4
    assert any(m["filename"] == "shaky_handheld_30fps.mp4" for m in report["shaky_clips"])

    proj_data = client.get(f"/api/projects/{pid}").json()
    shaky_item = next(m for m in proj_data["media_items"] if m["filename"] == "shaky_handheld_30fps.mp4")
    assert shaky_item["video_analysis"]["motion_pattern"] == "shaky_handheld"
    assert len(shaky_item["video_analysis"]["important_frames"]) >= 1

    # 4. Test OpenCV stabilization fallback explicitly
    cv_stab = client.post(
        f"/api/projects/{pid}/stabilize/clip/{shaky_item['id']}",
        json={"intensity": "medium", "force": True, "prefer_method": "opencv"},
    ).json()["stabilization"]
    assert cv_stab["status"] == "stabilized"
    assert cv_stab["method"] == "opencv"
    assert cv_stab["crop_applied_pct"] > 0

    # 5. Generate 3 distinct creative variations
    var_job = client.post(
        f"/api/projects/{pid}/reels/variations",
        json={"aspect_ratio": "9:16", "target_duration": 10.0, "music_track_id": "golden_horizon"},
    ).json()
    var_done = _wait_for_job(client, var_job["job_id"], timeout=150.0)
    assert var_done["status"] == "completed", var_done.get("error")
    variations = var_done["result"]["variations"]
    assert len(variations) == 3
    styles_seen = {v["style"] for v in variations}
    assert styles_seen == {"cinematic_travel", "instagram_trending", "emotional_memories"}

    # 6. Test scene regeneration on the first reel
    reel_id = variations[0]["id"]
    first_clip_id = variations[0]["clips"][0]["clip_id"]
    regen = client.post(f"/api/projects/{pid}/reels/{reel_id}/clips/{first_clip_id}/regenerate")
    assert regen.status_code == 200

    # 7. Export 9:16 Reel (1080x1920) & 16:9 Landscape (1920x1080) & verify with ffprobe
    exp_reel = client.post(
        f"/api/projects/{pid}/exports",
        json={"reel_id": reel_id, "export_format": "reel_9_16"},
    ).json()
    done_reel_exp = _wait_for_job(client, exp_reel["job_id"], timeout=150.0)
    assert done_reel_exp["status"] == "completed", done_reel_exp.get("error")
    reel_rel = done_reel_exp["result"]["download_url"].replace("/media/", "")
    _ffprobe_verify(settings.data_dir / reel_rel, 1080, 1920, require_audio=True)

    exp_land = client.post(
        f"/api/projects/{pid}/exports",
        json={"reel_id": reel_id, "export_format": "landscape_16_9"},
    ).json()
    done_land_exp = _wait_for_job(client, exp_land["job_id"], timeout=150.0)
    assert done_land_exp["status"] == "completed", done_land_exp.get("error")
    land_rel = done_land_exp["result"]["download_url"].replace("/media/", "")
    _ffprobe_verify(settings.data_dir / land_rel, 1920, 1080, require_audio=True)

    # 8. Generate Story sequence with warm_editorial theme & export 1080x1920 slides
    story = client.post(
        f"/api/projects/{pid}/stories/generate",
        json={"caption_style": "aesthetic", "theme": "warm_editorial", "max_slides": 4},
    ).json()
    assert story["theme"] == "warm_editorial"
    exp_story = client.post(
        f"/api/projects/{pid}/exports",
        json={"story_id": story["id"], "export_format": "story_9_16_slides"},
    ).json()
    done_story_exp = _wait_for_job(client, exp_story["job_id"], timeout=150.0)
    assert done_story_exp["status"] == "completed", done_story_exp.get("error")
    first_slide_rel = done_story_exp["result"]["slide_urls"][0].replace("/media/", "")
    _ffprobe_verify(settings.data_dir / first_slide_rel, 1080, 1920, require_audio=False)

    client.delete(f"/api/projects/{pid}")
