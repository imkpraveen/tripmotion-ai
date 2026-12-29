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
from app.storage.local import storage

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


def compute_aesthetic_score(bgr_img: np.ndarray, blur_score: float, face_count: int) -> float:
    """Compute visual attractiveness using Hasler-Susstrunk colorfulness, dynamic range, and rule-of-thirds balance."""
    b, g, r = cv2.split(bgr_img.astype(np.float32))
    rg = np.abs(r - g)
    yb = np.abs(0.5 * (r + g) - b)
    std_root = np.sqrt(np.std(rg) ** 2 + np.std(yb) ** 2)
    mean_root = np.sqrt(np.mean(rg) ** 2 + np.mean(yb) ** 2)
    colorfulness = float(std_root + 0.3 * mean_root)  # typically 0..100+

    gray = cv2.cvtColor(bgr_img, cv2.COLOR_BGR2GRAY)
    p5, p95 = np.percentile(gray, [5, 95])
    dynamic_range = float(p95 - p5) / 255.0 * 100.0

    # Rule-of-thirds subject energy: check edge density near the 4 power points
    edges = cv2.Canny(gray, 70, 160)
    h, w = gray.shape
    thirds_band = np.zeros_like(edges, dtype=bool)
    for ry in (h // 3, (2 * h) // 3):
        thirds_band[max(0, ry - h // 10) : min(h, ry + h // 10), :] = True
    for rx in (w // 3, (2 * w) // 3):
        thirds_band[:, max(0, rx - w // 10) : min(w, rx + w // 10)] = True
    thirds_energy = float(np.mean(edges[thirds_band] > 0)) if np.any(thirds_band) else 0.0

    color_pts = min(colorfulness / 65.0, 1.0) * 35.0
    dr_pts = min(dynamic_range / 75.0, 1.0) * 25.0
    comp_pts = min(thirds_energy / 0.12, 1.0) * 20.0
    sharp_pts = min(blur_score / 200.0, 1.0) * 15.0
    face_pts = 5.0 if face_count > 0 else 0.0
    return round(min(100.0, color_pts + dr_pts + comp_pts + sharp_pts + face_pts), 1)


def classify_scene_tags(bgr_img: np.ndarray, face_count: int) -> list[str]:
    """Classify travel scene categories: beach, waterfront, mountains, nature, temples, architecture, sunset, night."""
    tags: list[str] = []
    hsv = cv2.cvtColor(bgr_img, cv2.COLOR_BGR2HSV)
    h, s, v = cv2.split(hsv)
    height, width = bgr_img.shape[:2]

    mean_v = float(np.mean(v))
    top_h = h[: height // 3, :]
    top_s = s[: height // 3, :]
    top_v = v[: height // 3, :]
    bot_h = h[2 * height // 3 :, :]

    blue_top_ratio = float(np.mean((top_h >= 90) & (top_h <= 130) & (top_s > 40) & (top_v > 70)))
    blue_bot_ratio = float(np.mean((bot_h >= 85) & (bot_h <= 130) & (s[2 * height // 3 :, :] > 35)))
    green_ratio = float(np.mean((h >= 35) & (h <= 85) & (s > 35) & (v > 35)))
    warm_ratio = float(np.mean(((h <= 28) | (h >= 165)) & (s > 80) & (v > 90)))
    ochre_stone_ratio = float(np.mean((h >= 10) & (h <= 30) & (s >= 45) & (s <= 170) & (v >= 60)))

    gray = cv2.cvtColor(bgr_img, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 80, 180)
    edge_density = float(np.mean(edges > 0))
    # Left-right symmetry check for temples/monuments
    left_half = gray[:, : width // 2]
    right_flipped = cv2.flip(gray[:, width - width // 2 :], 1)
    sym_diff = float(np.mean(cv2.absdiff(left_half, right_flipped))) / 255.0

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
    if edge_density > 0.08 and ochre_stone_ratio > 0.22 and sym_diff < 0.28:
        tags.append("temple")
        tags.append("architecture")
    elif edge_density > 0.11 and green_ratio < 0.25:
        tags.append("architecture")
    if not tags:
        tags.append("travel_moment")
    if blue_top_ratio > 0.20 or green_ratio > 0.25:
        if "landscape" not in tags:
            tags.append("landscape")

    return list(dict.fromkeys(tags))


def analyze_photo(item: MediaItem) -> PhotoAnalysis:
    """Analyze a photograph for blur, brightness, contrast, vibrancy, aesthetic score, faces, scene, and dHash."""
    path = Path(item.original_path)
    with Image.open(path) as pil_img:
        pil_img = ImageOps.exif_transpose(pil_img).convert("RGB")
        rgb = np.array(pil_img)

    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    max_dim = 640
    h_orig, w_orig = bgr.shape[:2]
    scale = min(max_dim / max(h_orig, w_orig), 1.0)
    bgr_small = (
        cv2.resize(bgr, (int(w_orig * scale), int(h_orig * scale)), interpolation=cv2.INTER_AREA)
        if scale < 1.0
        else bgr
    )

    gray = cv2.cvtColor(bgr_small, cv2.COLOR_BGR2GRAY)
    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    is_blurry = blur_score < settings.blur_threshold

    hsv = cv2.cvtColor(bgr_small, cv2.COLOR_BGR2HSV)
    brightness = float(np.mean(hsv[:, :, 2])) / 255.0 * 100.0
    contrast = float(np.std(gray)) / 128.0 * 100.0
    color_vibrancy = float(np.mean(hsv[:, :, 1])) / 255.0 * 100.0

    faces = _face_cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=5, minSize=(28, 28))
    face_count = int(len(faces)) if faces is not None else 0

    aesthetic_score = compute_aesthetic_score(bgr_small, blur_score, face_count)
    scene_tags = classify_scene_tags(bgr_small, face_count)
    orientation = "portrait" if item.height > item.width else ("square" if item.height == item.width else "landscape")
    dhash = compute_dhash(gray)

    sharpness_pts = min(blur_score / 220.0, 1.0) * 35.0
    exposure_pts = max(0.0, 1.0 - abs(brightness - 52.0) / 52.0) * 15.0
    aesthetic_pts = (aesthetic_score / 100.0) * 35.0
    subject_pts = 15.0 if (face_count > 0 or any(t in scene_tags for t in ("landscape", "sunset", "temple", "beach"))) else 7.0
    quality_score = round(min(100.0, sharpness_pts + exposure_pts + aesthetic_pts + subject_pts), 1)
    if is_blurry:
        quality_score = round(min(quality_score, 42.0), 1)

    return PhotoAnalysis(
        blur_score=round(blur_score, 2),
        is_blurry=is_blurry,
        brightness=round(brightness, 1),
        contrast=round(contrast, 1),
        color_vibrancy=round(color_vibrancy, 1),
        aesthetic_score=aesthetic_score,
        face_count=face_count,
        scene_tags=scene_tags,
        orientation=orientation,
        perceptual_hash=dhash,
        quality_score=quality_score,
    )


def analyze_video(item: MediaItem) -> VideoAnalysis:
    """Analyze a video for scene changes, camera shake, motion pattern, important frames, and best moments."""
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
    frame_candidates: list[tuple[float, float, np.ndarray]] = []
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
            score = min(lap / 200.0, 1.0) * 60.0 + min(vibrancy / 60.0, 1.0) * 40.0
            frame_candidates.append((t_sec, score, frame.copy()))

            if not sample_tags:
                faces = _face_cascade.detectMultiScale(gray, 1.2, 4, minSize=(20, 20))
                sample_tags = classify_scene_tags(small, int(len(faces)) if faces is not None else 0)

            if prev_gray is not None:
                prev_c = prev_gray[18:-18, 32:-32]
                curr_c = gray[18:-18, 32:-32]
                if prev_pts is None or len(prev_pts) < 12:
                    prev_pts = cv2.goodFeaturesToTrack(prev_c, maxCorners=60, qualityLevel=0.05, minDistance=12)
                if prev_pts is not None and len(prev_pts) >= 6:
                    curr_pts, status, _ = cv2.calcOpticalFlowPyrLK(prev_c, curr_c, prev_pts, None)
                    if curr_pts is not None and status is not None:
                        good_new = curr_pts[status.flatten() == 1]
                        good_old = prev_pts[status.flatten() == 1]
                        if len(good_new) >= 4:
                            deltas = good_new - good_old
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
    if len(shake_magnitudes) >= 2:
        diffs = np.abs(np.diff(shake_magnitudes))
        med_mag = float(np.median(shake_magnitudes))
        med_diff = float(np.median(diffs))
        raw_shake = med_mag * 0.25 + med_diff * 1.4
        shake_score = round(min(1.0, raw_shake / 12.0), 3)
        if shake_score >= settings.shake_threshold:
            motion_pattern = "shaky_handheld"
        elif med_mag >= 1.5:
            motion_pattern = "smooth_pan"
        else:
            motion_pattern = "static"
    elif shake_magnitudes:
        shake_score = round(min(1.0, shake_magnitudes[0] / 12.0), 3)
        motion_pattern = "shaky_handheld" if shake_score >= settings.shake_threshold else "static"
    else:
        shake_score = 0.0
        motion_pattern = "static"

    needs_stabilization = shake_score >= settings.shake_threshold
    is_low_quality = avg_blur < (settings.blur_threshold * 0.65)

    # Extract up to 3 visually distinct important key frames
    important_frames: list[str] = []
    if frame_candidates:
        sorted_cands = sorted(frame_candidates, key=lambda x: x[1], reverse=True)
        picked_times: list[float] = []
        for t_sec, _, kf in sorted_cands:
            if all(abs(t_sec - pt) >= 0.7 for pt in picked_times):
                picked_times.append(t_sec)
                kf_path = storage.get_derived_path(item.project_id, "keyframes", f"{item.id}_kf{len(important_frames)}.jpg")
                h_f, w_f = kf.shape[:2]
                sc = min(480 / max(h_f, w_f), 1.0)
                kf_small = cv2.resize(kf, (int(w_f * sc), int(h_f * sc))) if sc < 1.0 else kf
                cv2.imwrite(str(kf_path), kf_small, [cv2.IMWRITE_JPEG_QUALITY, 85])
                important_frames.append(storage.to_public_url(kf_path))
                if len(important_frames) >= 3:
                    break

    seg_len = min(3.5, max(1.5, duration)) if duration > 0 else 3.0
    if frame_candidates:
        best_t, _, _ = max(frame_candidates, key=lambda x: x[1])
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
        important_frames=important_frames,
        best_segment_start=best_start,
        best_segment_end=best_end,
        shake_score=shake_score,
        motion_pattern=motion_pattern,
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

    photos = [m for m in items if m.media_type == MediaType.PHOTO and m.photo_analysis]
    photos.sort(key=lambda m: m.photo_analysis.quality_score if m.photo_analysis else 0.0, reverse=True)
    seen_hashes: list[tuple[str, str]] = []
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


def _narrative_rank(item: MediaItem) -> int:
    """Assign a storytelling arc stage: 0=opening landscape/architecture, 1=exploration/nature/temple, 2=people/moments, 3=sunset/closing."""
    tags = (
        item.photo_analysis.scene_tags
        if item.photo_analysis
        else (item.video_analysis.scene_tags if item.video_analysis else [])
    )
    if any(t in tags for t in ("sunset", "night")):
        return 3
    if any(t in tags for t in ("people", "portrait")):
        return 2
    if any(t in tags for t in ("temple", "nature", "beach", "waterfront")):
        return 1
    return 0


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
        key=lambda m: (1000.0 if m.user_override_include else 0.0)
        + (m.photo_analysis.quality_score if m.photo_analysis else (m.video_analysis.quality_score if m.video_analysis else 0.0)),
        reverse=True,
    )

    # Order recommended items into a storytelling arc for editing
    top_for_seq = recommended[:16]
    seq_ordered = sorted(top_for_seq, key=_narrative_rank)
    recommended_sequence = [m.id for m in seq_ordered]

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
        recommended_sequence=recommended_sequence,
        detected_scenes=detected_scenes,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )
