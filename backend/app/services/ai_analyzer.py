"""AI Media Intelligence Engine using OpenCV, PIL, and PySceneDetect (100% local, zero paid APIs)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps
from scenedetect import ContentDetector, detect

from app.core.config import settings
from app.core.logging import logger
from app.models.schemas import (
    AnalysisReport,
    MediaItem,
    MediaType,
    PhotoAnalysis,
    StabilizationResult,
    VideoAnalysis,
)

# Load OpenCV built-in Haar cascade for face detection
_FACE_CASCADE_PATH = str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml")
_face_cascade = cv2.CascadeClassifier(_FACE_CASCADE_PATH)


def compute_dhash(gray_img: np.ndarray, hash_size: int = 8) -> str:
    """Compute perceptual difference hash (dHash) for near-duplicate photo detection."""
    resized = cv2.resize(gray_img, (hash_size + 1, hash_size), interpolation=cv2.INTER_AREA)
    diff = resized[:, 1:] > resized[:, :-1]
    bits = "".join("1" if v else "0" for v in diff.flatten())
    return f"{int(bits, 2):016x}"


def hamming_distance(hex1: str, hex2: str) -> int:
    if not hex1 or not hex2 or len(hex1) != len(hex2):
        return 64
    return bin(int(hex1, 16) ^ int(hex2, 16)).count("1")


def classify_scene_tags(bgr_img: np.ndarray, face_count: int) -> list[str]:
    """Classify travel scene categories from color, texture, edge density, and spatial layout."""
    tags: list[str] = []
    hsv = cv2.cvtColor(bgr_img, cv2.COLOR_BGR2HSV)
    h, s, v = cv2.split(hsv)
    height, width = bgr_img.shape[:2]

    mean_v = float(np.mean(v))

    # Top third vs bottom third analysis
    top_h = h[: height // 3, :]
    top_s = s[: height // 3, :]
    top_v = v[: height // 3, :]
    bot_h = h[2 * height // 3 :, :]

    # Blue sky / water detection (OpenCV Hue for blue ~ 90-130)
    blue_top_ratio = float(np.mean((top_h >= 90) & (top_h <= 130) & (top_s > 40) & (top_v > 70)))
    blue_bot_ratio = float(np.mean((bot_h >= 85) & (bot_h <= 130) & (s[2 * height // 3 :, :] > 35)))

    # Green nature / foliage (Hue 35-85)
    green_ratio = float(np.mean((h >= 35) & (h <= 85) & (s > 35) & (v > 35)))

    # Warm golden / sunset tones (Hue 0-28 or 165-180)
    warm_ratio = float(np.mean(((h <= 28) | (h >= 165)) & (s > 80) & (v > 90)))

    # Edge density for architecture/temples/buildings
    gray = cv2.cvtColor(bgr_img, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 80, 180)
    edge_density = float(np.mean(edges > 0))

    if face_count > 0:
        tags.append("people" if face_count > 1 else "portrait")
    if blue_top_ratio > 0.25 and blue_bot_ratio > 0.20:
        tags.append("beach")
        tags.append("waterfront")
    elif blue_top_ratio > 0.28 and green_ratio > 0.18:
        tags.append("mountains")
        tags.append("landscape")
    if green_ratio > 0.25:
        tags.append("nature")
    if warm_ratio > 0.28 and mean_v < 165:
        tags.append("sunset")
    if mean_v < 65:
        tags.append("night")
    if edge_density > 0.11 and green_ratio < 0.25:
        tags.append("architecture")
    if not tags:
        tags.append("travel_moment")
    if blue_top_ratio > 0.20 or green_ratio > 0.25:
        if "landscape" not in tags:
            tags.append("landscape")

    # Preserve order, deduplicate
    return list(dict.fromkeys(tags))


def analyze_photo(item: MediaItem) -> PhotoAnalysis:
    """Analyze a photograph for blur, brightness, contrast, vibrancy, faces, scene, and dHash."""
    path = Path(item.original_path)
    with Image.open(path) as pil_img:
        pil_img = ImageOps.exif_transpose(pil_img).convert("RGB")
        rgb = np.array(pil_img)

    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    # Resize for fast, consistent analysis
    max_dim = 640
    h_orig, w_orig = bgr.shape[:2]
    scale = min(max_dim / max(h_orig, w_orig), 1.0)
    if scale < 1.0:
        bgr_small = cv2.resize(bgr, (int(w_orig * scale), int(h_orig * scale)), interpolation=cv2.INTER_AREA)
    else:
        bgr_small = bgr

    gray = cv2.cvtColor(bgr_small, cv2.COLOR_BGR2GRAY)
    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    is_blurry = blur_score < settings.blur_threshold

    hsv = cv2.cvtColor(bgr_small, cv2.COLOR_BGR2HSV)
    brightness = float(np.mean(hsv[:, :, 2])) / 255.0 * 100.0
    contrast = float(np.std(gray)) / 128.0 * 100.0
    color_vibrancy = float(np.mean(hsv[:, :, 1])) / 255.0 * 100.0

    faces = _face_cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=5, minSize=(28, 28))
    face_count = int(len(faces)) if faces is not None else 0

    scene_tags = classify_scene_tags(bgr_small, face_count)
    orientation = "portrait" if item.height > item.width else ("square" if item.height == item.width else "landscape")
    dhash = compute_dhash(gray)

    # Composite quality score (0..100)
    sharpness_pts = min(blur_score / 220.0, 1.0) * 40.0
    exposure_pts = max(0.0, 1.0 - abs(brightness - 52.0) / 52.0) * 20.0
    contrast_pts = min(contrast / 55.0, 1.0) * 15.0
    vibrancy_pts = min(color_vibrancy / 55.0, 1.0) * 15.0
    subject_pts = 10.0 if (face_count > 0 or "landscape" in scene_tags or "sunset" in scene_tags) else 5.0
    quality_score = round(min(100.0, sharpness_pts + exposure_pts + contrast_pts + vibrancy_pts + subject_pts), 1)
    if is_blurry:
        quality_score = round(min(quality_score, 42.0), 1)

    return PhotoAnalysis(
        blur_score=round(blur_score, 2),
        is_blurry=is_blurry,
        brightness=round(brightness, 1),
        contrast=round(contrast, 1),
        color_vibrancy=round(color_vibrancy, 1),
        face_count=face_count,
        scene_tags=scene_tags,
        orientation=orientation,
        perceptual_hash=dhash,
        quality_score=quality_score,
    )


def analyze_video(item: MediaItem) -> VideoAnalysis:
    """Analyze a video for scene changes, camera shake, motion blur, and best moments."""
    path = Path(item.original_path)
    scene_timestamps: list[float] = []

    try:
        scenes = detect(str(path), ContentDetector(threshold=27.0))
        scene_timestamps = [round(s[0].get_seconds(), 2) for s in scenes]
    except Exception as exc:
        logger.warning("PySceneDetect fallback for %s: %s", item.filename, exc)

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(f"Cannot open video {item.filename}")

    fps = cap.get(cv2.CAP_PROP_FPS) or item.fps or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    duration = item.duration or (total_frames / fps if fps > 0 else 0.0)

    # Sample at ~8 Hz regardless of video duration for consistent shake & blur estimation
    step = max(1, int(round(fps / 8.0)))
    prev_gray: np.ndarray | None = None
    prev_pts: np.ndarray | None = None
    shake_magnitudes: list[float] = []
    blur_scores: list[float] = []
    frame_scores: list[tuple[float, float]] = []
    sample_tags: list[str] = []

    frame_idx = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        if frame_idx % step == 0:
            small = cv2.resize(frame, (320, 180), interpolation=cv2.INTER_AREA)
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            lap = float(cv2.Laplacian(gray, cv2.CV_64F).var())
            blur_scores.append(lap)

            t_sec = frame_idx / fps if fps > 0 else 0.0
            hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
            vibrancy = float(np.mean(hsv[:, :, 1])) / 255.0 * 100.0
            frame_scores.append((t_sec, min(lap / 200.0, 1.0) * 60.0 + min(vibrancy / 60.0, 1.0) * 40.0))

            if not sample_tags:
                faces = _face_cascade.detectMultiScale(gray, 1.2, 4, minSize=(20, 20))
                sample_tags = classify_scene_tags(small, int(len(faces)) if faces is not None else 0)

            if prev_gray is not None:
                prev_c = prev_gray[18:-18, 32:-32]
                curr_c = gray[18:-18, 32:-32]
                # Optical flow corner tracking to measure inter-frame camera jitter
                if prev_pts is None or len(prev_pts) < 12:
                    prev_pts = cv2.goodFeaturesToTrack(prev_c, maxCorners=60, qualityLevel=0.05, minDistance=12)
                if prev_pts is not None and len(prev_pts) >= 6:
                    curr_pts, status, _ = cv2.calcOpticalFlowPyrLK(prev_c, curr_c, prev_pts, None)
                    if curr_pts is not None and status is not None:
                        good_new = curr_pts[status.flatten() == 1]
                        good_old = prev_pts[status.flatten() == 1]
                        if len(good_new) >= 4:
                            deltas = good_new - good_old
                            # High-frequency jitter = median displacement magnitude
                            mag = float(np.median(np.linalg.norm(deltas, axis=1)))
                            shake_magnitudes.append(mag)
                else:
                    diff = float(np.mean(cv2.absdiff(prev_c, curr_c)))
                    shake_magnitudes.append(diff * 0.5)

            prev_gray = gray
            prev_pts = cv2.goodFeaturesToTrack(gray[18:-18, 32:-32], maxCorners=60, qualityLevel=0.05, minDistance=12)
        frame_idx += 1

    cap.release()

    avg_blur = float(np.mean(blur_scores)) if blur_scores else 80.0
    # Estimate shake score 0.0 .. 1.0 (displacement > 12px on 320px width is very shaky)
    if len(shake_magnitudes) >= 2:
        diffs = np.abs(np.diff(shake_magnitudes))
        raw_shake = float(np.median(shake_magnitudes)) * 0.25 + float(np.median(diffs)) * 1.4
        shake_score = round(min(1.0, raw_shake / 12.0), 3)
    elif shake_magnitudes:
        shake_score = round(min(1.0, shake_magnitudes[0] / 12.0), 3)
    else:
        shake_score = 0.0

    needs_stabilization = shake_score >= settings.shake_threshold
    is_low_quality = avg_blur < (settings.blur_threshold * 0.65)

    # Best segment selection (default 3.0s window around highest-scoring frame)
    seg_len = min(3.5, max(1.5, duration)) if duration > 0 else 3.0
    if frame_scores:
        best_t, _ = max(frame_scores, key=lambda x: x[1])
        best_start = round(max(0.0, min(best_t - seg_len / 2.0, max(0.0, duration - seg_len))), 2)
        best_end = round(min(duration, best_start + seg_len), 2) if duration > 0 else round(best_start + seg_len, 2)
    else:
        best_start, best_end = 0.0, round(seg_len, 2)

    orientation = "portrait" if item.height > item.width else ("square" if item.height == item.width else "landscape")

    sharp_pts = min(avg_blur / 180.0, 1.0) * 50.0
    stability_pts = max(0.0, 1.0 - shake_score) * 35.0
    duration_pts = 15.0 if (duration >= 1.5) else 7.0
    quality_score = round(min(100.0, sharp_pts + stability_pts + duration_pts), 1)
    if is_low_quality:
        quality_score = round(min(quality_score, 40.0), 1)

    return VideoAnalysis(
        scene_timestamps=scene_timestamps,
        best_segment_start=best_start,
        best_segment_end=best_end,
        shake_score=shake_score,
        needs_stabilization=needs_stabilization,
        motion_blur_score=round(avg_blur, 2),
        is_low_quality=is_low_quality,
        quality_score=quality_score,
        scene_tags=sample_tags or ["travel_video"],
        orientation=orientation,
    )


def analyze_project_media(items: list[MediaItem]) -> list[MediaItem]:
    """Run AI analysis on all unanalyzed items and detect duplicate photos."""
    for item in items:
        if not item.analyzed:
            try:
                if item.media_type == MediaType.PHOTO:
                    item.photo_analysis = analyze_photo(item)
                else:
                    item.video_analysis = analyze_video(item)
                    if item.video_analysis.needs_stabilization and item.stabilization.status == "not_needed":
                        item.stabilization = StabilizationResult(
                            status="pending",
                            original_shake_score=item.video_analysis.shake_score,
                            message="Camera shake detected; stabilization recommended.",
                        )
                item.analyzed = True
            except Exception as exc:
                logger.exception("Analysis failed for %s: %s", item.filename, exc)

    # Duplicate photo detection via perceptual dHash
    photos = [m for m in items if m.media_type == MediaType.PHOTO and m.photo_analysis]
    photos.sort(key=lambda m: m.photo_analysis.quality_score if m.photo_analysis else 0.0, reverse=True)
    seen_hashes: list[tuple[str, str]] = []  # (media_id, dhash)
    for photo in photos:
        pa = photo.photo_analysis
        if not pa:
            continue
        pa.duplicate_of = None
        for seen_id, seen_hash in seen_hashes:
            if hamming_distance(pa.perceptual_hash, seen_hash) <= settings.duplicate_hamming_threshold:
                pa.duplicate_of = seen_id
                break
        if pa.duplicate_of is None:
            seen_hashes.append((photo.id, pa.perceptual_hash))

    return items


def build_analysis_report(project_id: str, items: list[MediaItem]) -> AnalysisReport:
    photos = [m for m in items if m.media_type == MediaType.PHOTO]
    videos = [m for m in items if m.media_type == MediaType.VIDEO]

    best_photos = sorted(
        [p for p in photos if p.photo_analysis and not p.photo_analysis.is_blurry and not p.photo_analysis.duplicate_of],
        key=lambda m: m.photo_analysis.quality_score if m.photo_analysis else 0.0,
        reverse=True,
    )
    best_videos = sorted(
        [v for v in videos if v.video_analysis and not v.video_analysis.is_low_quality],
        key=lambda m: m.video_analysis.quality_score if m.video_analysis else 0.0,
        reverse=True,
    )
    shaky_clips = [v for v in videos if v.video_analysis and v.video_analysis.needs_stabilization]
    blurry_clips = [
        m
        for m in items
        if (m.photo_analysis and m.photo_analysis.is_blurry)
        or (m.video_analysis and m.video_analysis.is_low_quality)
    ]
    duplicate_photos = [p for p in photos if p.photo_analysis and p.photo_analysis.duplicate_of]

    # Recommended clips for final reel (respecting user overrides)
    recommended: list[MediaItem] = []
    for m in items:
        if m.user_override_include is False:
            continue
        if m.user_override_include is True:
            recommended.append(m)
            continue
        if m.media_type == MediaType.PHOTO and m.photo_analysis:
            if not m.photo_analysis.is_blurry and not m.photo_analysis.duplicate_of and m.photo_analysis.quality_score >= 45:
                recommended.append(m)
        elif m.media_type == MediaType.VIDEO and m.video_analysis:
            if not m.video_analysis.is_low_quality and m.video_analysis.quality_score >= 40:
                recommended.append(m)

    recommended.sort(
        key=lambda m: (
            1000.0 if m.user_override_include else 0.0
        )
        + (m.photo_analysis.quality_score if m.photo_analysis else (m.video_analysis.quality_score if m.video_analysis else 0.0)),
        reverse=True,
    )

    all_tags: list[str] = []
    for m in items:
        if m.photo_analysis:
            all_tags.extend(m.photo_analysis.scene_tags)
        if m.video_analysis:
            all_tags.extend(m.video_analysis.scene_tags)
    detected_scenes = list(dict.fromkeys(all_tags))

    return AnalysisReport(
        project_id=project_id,
        total_media=len(items),
        total_photos=len(photos),
        total_videos=len(videos),
        best_photos=best_photos[:12],
        best_videos=best_videos[:12],
        shaky_clips=shaky_clips,
        blurry_clips=blurry_clips,
        duplicate_photos=duplicate_photos,
        recommended_for_reel=recommended[:16],
        detected_scenes=detected_scenes,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )
