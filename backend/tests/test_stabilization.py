"""Tests for Intelligent Video Stabilization Pipeline."""

from pathlib import Path
from fastapi.testclient import TestClient

from tests.conftest import sha256_file


def test_shaky_video_stabilization_and_steady_skip(client: TestClient, synthetic_media_dir: Path):
    proj = client.post("/api/projects", json={"name": "Stabilization Test", "locations": ["Kochi"]}).json()
    pid = proj["id"]

    with open(synthetic_media_dir / "shaky_handheld.mp4", "rb") as f1, open(
        synthetic_media_dir / "steady_clip.mp4", "rb"
    ) as f2:
        up = client.post(
            f"/api/projects/{pid}/media/upload",
            files=[
                ("files", ("shaky_handheld.mp4", f1, "video/mp4")),
                ("files", ("steady_clip.mp4", f2, "video/mp4")),
            ],
        )
    assert up.status_code == 200

    client.post(f"/api/projects/{pid}/analysis/run-sync")
    proj_full = client.get(f"/api/projects/{pid}").json()
    shaky_item = next(m for m in proj_full["media_items"] if m["filename"] == "shaky_handheld.mp4")
    steady_item = next(m for m in proj_full["media_items"] if m["filename"] == "steady_clip.mp4")

    orig_hash = sha256_file(Path(shaky_item["original_path"]))

    # Stabilize shaky clip
    stab_res = client.post(
        f"/api/projects/{pid}/stabilize/clip/{shaky_item['id']}",
        json={"intensity": "medium", "force": False},
    )
    assert stab_res.status_code == 200
    stab_data = stab_res.json()["stabilization"]
    assert stab_data["status"] == "stabilized"
    assert stab_data["method"] in ("vidstab", "deshake")
    assert Path(stab_data["stabilized_path"]).exists()
    assert stab_data["post_shake_score"] <= stab_data["original_shake_score"]

    # Verify original file untouched
    assert sha256_file(Path(shaky_item["original_path"])) == orig_hash

    # Steady clip without force should be skipped
    steady_res = client.post(
        f"/api/projects/{pid}/stabilize/clip/{steady_item['id']}",
        json={"intensity": "medium", "force": False},
    )
    assert steady_res.status_code == 200
    assert steady_res.json()["stabilization"]["status"] == "not_needed"

    client.delete(f"/api/projects/{pid}")
