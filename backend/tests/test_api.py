"""API, upload validation, and original-file preservation tests."""

from pathlib import Path
from fastapi.testclient import TestClient

from tests.conftest import sha256_file


def test_health_check(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert "stabilization_filters" in data


def test_project_crud_and_upload_validation(client: TestClient, synthetic_media_dir: Path):
    # Create project
    res = client.post(
        "/api/projects",
        json={
            "name": "Kerala Solo Trip",
            "locations": ["Fort Kochi", "Munnar", "Alleppey"],
            "travel_dates": "Dec 2026",
            "description": "Coastal sunsets and misty hills.",
        },
    )
    assert res.status_code == 201
    proj = res.json()
    pid = proj["id"]

    # Upload valid photo + video + invalid extension
    sharp_path = synthetic_media_dir / "sharp_beach.jpg"
    steady_path = synthetic_media_dir / "steady_clip.mp4"
    orig_photo_hash = sha256_file(sharp_path)

    with open(sharp_path, "rb") as f1, open(steady_path, "rb") as f2:
        up = client.post(
            f"/api/projects/{pid}/media/upload",
            files=[
                ("files", ("sharp_beach.jpg", f1, "image/jpeg")),
                ("files", ("steady_clip.mp4", f2, "video/mp4")),
                ("files", ("malicious.exe", b"MZ\x90\x00", "application/octet-stream")),
            ],
        )
    assert up.status_code == 200
    body = up.json()
    assert len(body["uploaded"]) == 2
    assert len(body["errors"]) == 1
    assert "Unsupported file extension" in body["errors"][0]["error"]

    # Verify original file on disk was preserved byte-for-byte
    saved_orig = Path(body["uploaded"][0]["original_path"])
    assert saved_orig.exists()
    assert sha256_file(saved_orig) == orig_photo_hash

    # Cleanup
    del_res = client.delete(f"/api/projects/{pid}")
    assert del_res.status_code == 200


def test_resumable_chunked_upload_and_job_retry(client: TestClient, synthetic_media_dir: Path):
    proj = client.post("/api/projects", json={"name": "Mobile Resumable Test", "locations": ["Goa"]}).json()
    pid = proj["id"]

    video_bytes = (synthetic_media_dir / "steady_clip.mp4").read_bytes()
    mid = len(video_bytes) // 2
    chunks = [video_bytes[:mid], video_bytes[mid:]]

    init_res = client.post(
        f"/api/projects/{pid}/media/upload/init",
        json={"filename": "mobile_clip.mp4", "file_size": len(video_bytes), "total_chunks": 2},
    )
    assert init_res.status_code == 200
    upload_id = init_res.json()["upload_id"]

    for idx, ch in enumerate(chunks):
        c_res = client.put(
            f"/api/projects/{pid}/media/upload/chunk/{upload_id}",
            data={"chunk_index": str(idx)},
            files={"chunk": ("mobile_clip.mp4", ch, "application/octet-stream")},
        )
        assert c_res.status_code == 200

    comp_res = client.post(f"/api/projects/{pid}/media/upload/complete/{upload_id}")
    assert comp_res.status_code == 200
    assert comp_res.json()["filename"] == "mobile_clip.mp4"

    # Trigger analysis job and test retry endpoint
    job = client.post(f"/api/projects/{pid}/analysis/run").json()
    retried = client.post(f"/api/jobs/{job['job_id']}/retry")
    assert retried.status_code == 200
    assert retried.json()["job_id"] != job["job_id"]

    client.delete(f"/api/projects/{pid}")


def test_access_token_security(client: TestClient, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "access_token", "secret-studio-key")

    # Health check remains accessible
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/health").json()["auth_required"] is True

    # Unauthenticated API & media requests are blocked with 401
    assert client.get("/api/projects").status_code == 401
    assert client.get("/media/nonexistent.jpg").status_code == 401

    # Authenticated API request succeeds
    assert client.get("/api/projects", headers={"X-Studio-Token": "secret-studio-key"}).status_code == 200
    assert client.get("/api/storage/status", headers={"X-Studio-Token": "secret-studio-key"}).status_code == 200


def test_storage_status_and_cleanup(client: TestClient):
    res = client.get("/api/storage/status")
    assert res.status_code == 200
    body = res.json()
    assert "used_mb" in body and "max_mb" in body and "cleanup_ttl_hours" in body


