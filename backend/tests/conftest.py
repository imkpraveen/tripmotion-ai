"""Pytest fixtures generating synthetic travel photos and shaky/steady videos."""

import hashlib
import subprocess
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client() -> TestClient:
    return TestClient(app)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


@pytest.fixture(scope="session")
def synthetic_media_dir(tmp_path_factory) -> Path:
    d = tmp_path_factory.mktemp("synthetic_media")

    # 1. Sharp scenic beach/mountain photo
    sharp = np.zeros((720, 1280, 3), dtype=np.uint8)
    sharp[:240, :] = (210, 150, 60)   # Blue sky (BGR)
    sharp[240:480, :] = (60, 160, 70) # Green hills
    sharp[480:, :] = (190, 130, 50)   # Water
    # Add crisp geometric details for high Laplacian variance
    for x in range(100, 1200, 80):
        cv2.rectangle(sharp, (x, 260), (x + 35, 440), (240, 240, 240), 3)
    cv2.imwrite(str(d / "sharp_beach.jpg"), sharp)

    # 2. Near-duplicate of sharp_beach
    dup = sharp.copy()
    cv2.putText(dup, ".", (20, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    cv2.imwrite(str(d / "sharp_beach_dup.jpg"), dup)

    # 3. Blurry photo
    blurry = cv2.GaussianBlur(sharp, (45, 45), 18)
    cv2.imwrite(str(d / "blurry_shot.jpg"), blurry)

    # 4. Steady video (3s, 24fps, 640x360)
    steady_raw = d / "steady_raw.avi"
    fourcc = cv2.VideoWriter_fourcc(*"MJPG")
    out = cv2.VideoWriter(str(steady_raw), fourcc, 24.0, (640, 360))
    base_frame = cv2.resize(sharp, (640, 360))
    for i in range(72):
        frame = base_frame.copy()
        cv2.circle(frame, (100 + i * 2, 180), 20, (0, 200, 255), -1)
        out.write(frame)
    out.release()
    steady_mp4 = d / "steady_clip.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(steady_raw), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(steady_mp4)],
        check=True,
        capture_output=True,
    )

    # 5. Shaky handheld video (3s, 24fps, strong random/oscillating camera jitter)
    shaky_raw = d / "shaky_raw.avi"
    out_s = cv2.VideoWriter(str(shaky_raw), fourcc, 24.0, (640, 360))
    rng = np.random.default_rng(42)
    large_canvas = cv2.resize(sharp, (800, 500))
    for i in range(72):
        dx = int(18 * np.sin(i * 1.1) + rng.integers(-8, 8))
        dy = int(14 * np.cos(i * 1.3) + rng.integers(-6, 6))
        x0 = max(0, min(160, 80 + dx))
        y0 = max(0, min(140, 70 + dy))
        crop = large_canvas[y0 : y0 + 360, x0 : x0 + 640].copy()
        out_s.write(crop)
    out_s.release()
    shaky_mp4 = d / "shaky_handheld.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(shaky_raw), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(shaky_mp4)],
        check=True,
        capture_output=True,
    )

    return d
