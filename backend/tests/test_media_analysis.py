"""Tests for AI Media Intelligence Engine: blur, duplicates, shake, and overrides."""

from pathlib import Path
from fastapi.testclient import TestClient


def test_media_analysis_and_overrides(client: TestClient, synthetic_media_dir: Path):
    proj = client.post(
        "/api/projects",
        json={"name": "Analysis Test Trip", "locations": ["Munnar"]},
    ).json()
    pid = proj["id"]

    files_to_upload = [
        ("sharp_beach.jpg", "image/jpeg"),
        ("sharp_beach_dup.jpg", "image/jpeg"),
        ("blurry_shot.jpg", "image/jpeg"),
        ("steady_clip.mp4", "video/mp4"),
        ("shaky_handheld.mp4", "video/mp4"),
    ]
    opened = []
    try:
        multipart = []
        for fname, mime in files_to_upload:
            f = open(synthetic_media_dir / fname, "rb")
            opened.append(f)
            multipart.append(("files", (fname, f, mime)))
        up = client.post(f"/api/projects/{pid}/media/upload", files=multipart)
        assert up.status_code == 200
        assert len(up.json()["uploaded"]) == 5
    finally:
        for f in opened:
            f.close()

    rep_res = client.post(f"/api/projects/{pid}/analysis/run-sync")
    assert rep_res.status_code == 200
    report = rep_res.json()

    assert report["total_media"] == 5
    assert report["total_photos"] == 3
    assert report["total_videos"] == 2
    assert len(report["duplicate_photos"]) >= 1
    assert len(report["blurry_clips"]) >= 1
    assert len(report["shaky_clips"]) >= 1
    assert any(m["filename"] == "shaky_handheld.mp4" for m in report["shaky_clips"])

    # Test user override on blurry photo
    blurry_id = report["blurry_clips"][0]["id"]
    ov = client.patch(f"/api/projects/{pid}/media/{blurry_id}/override", json={"include": True})
    assert ov.status_code == 200
    assert ov.json()["user_override_include"] is True

    client.delete(f"/api/projects/{pid}")
