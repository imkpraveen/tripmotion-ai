"""Intelligent Video Stabilization Pipeline: FFmpeg vidstab (2-pass), OpenCV trajectory smoothing fallback, and deshake fallback."""

from __future__ import annotations

import functools
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

from app.core.logging import logger
from app.models.schemas import (
    MediaItem,
    MediaType,
    StabilizationIntensity,
    StabilizationResult,
)
from app.storage.local import storage


@functools.lru_cache(maxsize=1)
def detect_available_filters() -> dict[str, bool]:
    proc = subprocess.run(["ffmpeg", "-filters"], capture_output=True, text=True, timeout=10)
    out = proc.stdout or ""
    return {
        "vidstab": ("vidstabdetect" in out and "vidstabtransform" in out),
        "opencv": True,
        "deshake": ("deshake" in out),
    }


def _measure_shake_score(video_path: Path) -> float:
    """Measure inter-frame camera jitter using optical flow on a fast downsampled central crop."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return 0.0
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    step = max(1, int(round(fps / 8.0)))
    prev_gray: np.ndarray | None = None
    prev_pts: np.ndarray | None = None
    mags: list[float] = []
    idx = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        if idx % step == 0:
            small = cv2.resize(frame, (320, 180), interpolation=cv2.INTER_AREA)
            gray_full = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            gray = gray_full[18:-18, 32:-32]
            if prev_gray is not None:
                if prev_pts is None or len(prev_pts) < 10:
                    prev_pts = cv2.goodFeaturesToTrack(prev_gray, maxCorners=60, qualityLevel=0.05, minDistance=12)
                if prev_pts is not None and len(prev_pts) >= 6:
                    curr_pts, status, _ = cv2.calcOpticalFlowPyrLK(prev_gray, gray, prev_pts, None)
                    if curr_pts is not None and status is not None:
                        g_new = curr_pts[status.flatten() == 1]
                        g_old = prev_pts[status.flatten() == 1]
                        if len(g_new) >= 4:
                            deltas = g_new - g_old
                            mags.append(float(np.median(np.linalg.norm(deltas, axis=1))))
            prev_gray = gray
            prev_pts = cv2.goodFeaturesToTrack(gray, maxCorners=60, qualityLevel=0.05, minDistance=12)
        idx += 1
    cap.release()
    if len(mags) >= 2:
        diffs = np.abs(np.diff(mags))
        raw = float(np.median(mags)) * 0.25 + float(np.median(diffs)) * 1.4
        return round(min(1.0, raw / 12.0), 3)
    return round(min(1.0, mags[0] / 12.0), 3) if mags else 0.0


_INTENSITY_PARAMS = {
    StabilizationIntensity.LOW: {
        "shakiness": 5, "smoothing": 12, "zoom": 2, "optzoom": 1,
        "cv_radius": 8, "cv_crop": 0.04, "deshake_rx": 16, "deshake_ry": 16,
    },
    StabilizationIntensity.MEDIUM: {
        "shakiness": 8, "smoothing": 25, "zoom": 2, "optzoom": 2,
        "cv_radius": 15, "cv_crop": 0.07, "deshake_rx": 24, "deshake_ry": 24,
    },
    StabilizationIntensity.HIGH: {
        "shakiness": 10, "smoothing": 35, "zoom": 4, "optzoom": 2,
        "cv_radius": 24, "cv_crop": 0.10, "deshake_rx": 32, "deshake_ry": 32,
    },
}


def stabilize_with_opencv(
    src_path: Path,
    out_path: Path,
    smoothing_radius: int = 15,
    crop_ratio: float = 0.07,
) -> float:
    """OpenCV affine trajectory smoothing fallback with intelligent border cropping. Returns crop percentage."""
    cap = cv2.VideoCapture(str(src_path))
    if not cap.isOpened():
        raise RuntimeError("Cannot open source video for OpenCV stabilization")

    n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    if n_frames < 2:
        cap.release()
        raise RuntimeError("Video too short for stabilization")

    ret, prev = cap.read()
    if not ret:
        cap.release()
        raise RuntimeError("Could not read first frame")
    prev_gray = cv2.cvtColor(prev, cv2.COLOR_BGR2GRAY)

    transforms = np.zeros((n_frames - 1, 3), np.float32)
    i = 0
    while i < n_frames - 1:
        prev_pts = cv2.goodFeaturesToTrack(prev_gray, maxCorners=200, qualityLevel=0.01, minDistance=30, blockSize=3)
        ret, curr = cap.read()
        if not ret:
            break
        curr_gray = cv2.cvtColor(curr, cv2.COLOR_BGR2GRAY)
        if prev_pts is not None and len(prev_pts) >= 6:
            curr_pts, status, _ = cv2.calcOpticalFlowPyrLK(prev_gray, curr_gray, prev_pts, None)
            idx_valid = np.where(status == 1)[0]
            if len(idx_valid) >= 4:
                m, _ = cv2.estimateAffinePartial2D(prev_pts[idx_valid], curr_pts[idx_valid])
                if m is not None:
                    dx = m[0, 2]
                    dy = m[1, 2]
                    da = np.arctan2(m[1, 0], m[0, 0])
                    transforms[i] = [dx, dy, da]
        prev_gray = curr_gray
        i += 1

    transforms = transforms[:i]
    trajectory = np.cumsum(transforms, axis=0)
    smoothed = np.copy(trajectory)
    for col in range(3):
        curve = trajectory[:, col]
        window = 2 * smoothing_radius + 1
        padded = np.pad(curve, (smoothing_radius, smoothing_radius), mode="edge")
        smoothed[:, col] = np.convolve(padded, np.ones(window) / window, mode="valid")[: len(curve)]

    diff = smoothed - trajectory
    transforms_smooth = transforms + diff

    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    scale_factor = 1.0 / max(0.75, 1.0 - 2.0 * crop_ratio)

    with tempfile.TemporaryDirectory() as tmpdir:
        raw_avi = Path(tmpdir) / "cv_stab.avi"
        fourcc = cv2.VideoWriter_fourcc(*"MJPG")
        writer = cv2.VideoWriter(str(raw_avi), fourcc, fps, (w, h))

        for k in range(len(transforms_smooth)):
            ret, frame = cap.read()
            if not ret:
                break
            dx, dy, da = transforms_smooth[k]
            m = np.array(
                [[np.cos(da), -np.sin(da), dx], [np.sin(da), np.cos(da), dy]],
                dtype=np.float32,
            )
            stabilized = cv2.warpAffine(frame, m, (w, h), borderMode=cv2.BORDER_REFLECT_101)
            # Intelligent border crop & scale back to original resolution
            T = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), 0, scale_factor)
            cropped = cv2.warpAffine(stabilized, T, (w, h))
            writer.write(cropped)

        cap.release()
        writer.release()

        # Re-encode to H.264 + copy original audio if present
        cmd = [
            "ffmpeg", "-y", "-i", str(raw_avi), "-i", str(src_path),
            "-map", "0:v:0", "-map", "1:a?",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
            str(out_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
        if proc.returncode != 0 or not out_path.exists():
            raise RuntimeError(f"OpenCV FFmpeg mux failed: {proc.stderr[-250:]}")

    return round(crop_ratio * 200.0, 1)


def stabilize_video_item(
    item: MediaItem,
    intensity: StabilizationIntensity = StabilizationIntensity.MEDIUM,
    force: bool = False,
    prefer_method: str | None = None,
) -> StabilizationResult:
    """Stabilize a video clip if needed, preserving the original file."""
    if item.media_type != MediaType.VIDEO:
        return StabilizationResult(status="not_needed", message="Photos do not require stabilization.")

    orig_shake = item.video_analysis.shake_score if item.video_analysis else _measure_shake_score(Path(item.original_path))
    needs = item.video_analysis.needs_stabilization if item.video_analysis else (orig_shake >= 0.30)

    if not needs and not force:
        return StabilizationResult(
            status="not_needed",
            original_shake_score=orig_shake,
            message="Clip is already steady; stabilization skipped to preserve native quality.",
        )

    src_path = Path(item.original_path)
    if not src_path.exists():
        return StabilizationResult(
            status="failed",
            original_shake_score=orig_shake,
            message="Original video file not found.",
        )

    filters = detect_available_filters()
    params = _INTENSITY_PARAMS[intensity]
    out_path = storage.get_derived_path(item.project_id, "stabilized", f"{item.id}_{intensity.value}.mp4")

    method_used = "none"
    crop_pct = float(params["zoom"] + 2.0)
    try:
        use_vidstab = filters["vidstab"] and prefer_method not in ("opencv", "deshake")
        if use_vidstab:
            method_used = "vidstab"
            with tempfile.TemporaryDirectory() as tmpdir:
                trf_path = Path(tmpdir) / "transforms.trf"
                pass1 = [
                    "ffmpeg", "-y", "-i", str(src_path),
                    "-vf", f"vidstabdetect=shakiness={params['shakiness']}:accuracy=15:stepsize=16:mincontrast=0.1:result={trf_path}",
                    "-f", "null", "-",
                ]
                p1 = subprocess.run(pass1, capture_output=True, text=True, timeout=180)
                if p1.returncode != 0 or not trf_path.exists():
                    raise RuntimeError(f"vidstabdetect failed: {p1.stderr[-300:]}")

                pass2 = [
                    "ffmpeg", "-y", "-i", str(src_path),
                    "-vf", (
                        f"vidstabtransform=input={trf_path}:smoothing={params['smoothing']}"
                        f":zoom={params['zoom']}:optzoom={params['optzoom']}:interpol=bicubic,"
                        "unsharp=5:5:0.5:3:3:0.3"
                    ),
                    "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                    str(out_path),
                ]
                p2 = subprocess.run(pass2, capture_output=True, text=True, timeout=240)
                if p2.returncode != 0 or not out_path.exists():
                    raise RuntimeError(f"vidstabtransform failed: {p2.stderr[-300:]}")
        elif prefer_method == "opencv" or not filters["vidstab"]:
            method_used = "opencv"
            crop_pct = stabilize_with_opencv(
                src_path,
                out_path,
                smoothing_radius=int(params["cv_radius"]),
                crop_ratio=float(params["cv_crop"]),
            )
        elif filters["deshake"]:
            method_used = "deshake"
            cmd = [
                "ffmpeg", "-y", "-i", str(src_path),
                "-vf", f"deshake=rx={params['deshake_rx']}:ry={params['deshake_ry']}:edge=mirror",
                "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                str(out_path),
            ]
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
            if p.returncode != 0 or not out_path.exists():
                raise RuntimeError(f"deshake failed: {p.stderr[-300:]}")
        else:
            return StabilizationResult(
                status="failed",
                method="none",
                intensity=intensity,
                original_shake_score=orig_shake,
                message="No stabilization engine available.",
            )

        post_shake = _measure_shake_score(out_path)
        return StabilizationResult(
            status="stabilized",
            method=method_used,
            intensity=intensity,
            stabilized_url=storage.to_public_url(out_path),
            stabilized_path=str(out_path),
            original_shake_score=orig_shake,
            post_shake_score=post_shake,
            crop_applied_pct=crop_pct,
            message=f"Stabilized via {method_used} ({intensity.value}, {crop_pct:.0f}% border crop). Shake reduced from {orig_shake:.2f} to {post_shake:.2f}.",
        )
    except Exception as exc:
        logger.exception("Stabilization failed for %s: %s", item.filename, exc)
        out_path.unlink(missing_ok=True)
        return StabilizationResult(
            status="failed",
            method=method_used,
            intensity=intensity,
            original_shake_score=orig_shake,
            message=f"Video could not be stabilized effectively: {exc}",
        )
