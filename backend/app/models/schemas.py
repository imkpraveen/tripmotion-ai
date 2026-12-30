"""Pydantic schemas for TripMotion AI."""

from __future__ import annotations

from enum import Enum
from typing import Any
from pydantic import BaseModel, Field


class MediaType(str, Enum):
    PHOTO = "photo"
    VIDEO = "video"


class EditingStyle(str, Enum):
    CINEMATIC_TRAVEL = "cinematic_travel"
    INSTAGRAM_TRENDING = "instagram_trending"
    EMOTIONAL_MEMORIES = "emotional_memories"
    ADVENTURE_STYLE = "adventure_style"
    MINIMAL_AESTHETIC = "minimal_aesthetic"


class CaptionStyle(str, Enum):
    AESTHETIC = "aesthetic"
    EMOTIONAL = "emotional"
    MINIMAL = "minimal"
    ADVENTUROUS = "adventurous"
    TRAVEL_INFLUENCER = "travel_influencer"
    DEVOTIONAL = "devotional"
    CINEMATIC = "cinematic"


class ReelFormat(str, Enum):
    INSTAGRAM_REEL = "9:16"
    LANDSCAPE_TRAVEL = "16:9"


class StabilizationIntensity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class TransitionType(str, Enum):
    CROSSFADE = "crossfade"
    SLIDE_LEFT = "slide_left"
    ZOOM_IN = "zoom_in"
    DIP_TO_BLACK = "dip_to_black"
    CUT = "cut"


class ColorGradePreset(str, Enum):
    NATURAL = "natural"
    CINEMATIC_TEAL_ORANGE = "cinematic_teal_orange"
    WARM_GOLDEN_HOUR = "warm_golden_hour"
    MOODY_FILM = "moody_film"
    VIBRANT_TRAVEL = "vibrant_travel"


class ExportFormat(str, Enum):
    REEL_9_16 = "reel_9_16"
    STORY_9_16_SLIDES = "story_9_16_slides"
    STORY_9_16_COMBINED = "story_9_16_combined"
    LANDSCAPE_16_9 = "landscape_16_9"
    PREVIEW_720P = "preview_720p"


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    locations: list[str] = Field(default_factory=list)
    travel_dates: str = Field(default="", max_length=120)
    description: str = Field(default="", max_length=1000)
    default_style: EditingStyle = EditingStyle.CINEMATIC_TRAVEL
    default_caption_style: CaptionStyle = CaptionStyle.CINEMATIC


class ProjectUpdate(BaseModel):
    name: str | None = None
    locations: list[str] | None = None
    travel_dates: str | None = None
    description: str | None = None
    default_style: EditingStyle | None = None
    default_caption_style: CaptionStyle | None = None


class PhotoAnalysis(BaseModel):
    blur_score: float = 0.0
    is_blurry: bool = False
    brightness: float = 0.0
    contrast: float = 0.0
    color_vibrancy: float = 0.0
    aesthetic_score: float = 0.0
    face_count: int = 0
    scene_tags: list[str] = Field(default_factory=list)
    orientation: str = "landscape"
    perceptual_hash: str = ""
    duplicate_of: str | None = None
    quality_score: float = 0.0


class VideoAnalysis(BaseModel):
    scene_timestamps: list[float] = Field(default_factory=list)
    important_frames: list[str] = Field(default_factory=list)
    best_segment_start: float = 0.0
    best_segment_end: float = 3.0
    shake_score: float = 0.0
    motion_pattern: str = "static"  # static, smooth_pan, shaky_handheld
    needs_stabilization: bool = False
    motion_blur_score: float = 0.0
    is_low_quality: bool = False
    quality_score: float = 0.0
    scene_tags: list[str] = Field(default_factory=list)
    orientation: str = "landscape"


class StabilizationResult(BaseModel):
    status: str = "not_needed"  # not_needed, stabilized, failed, pending
    method: str | None = None  # vidstab, opencv, deshake, none
    intensity: StabilizationIntensity = StabilizationIntensity.MEDIUM
    stabilized_url: str | None = None
    stabilized_path: str | None = None
    original_shake_score: float = 0.0
    post_shake_score: float | None = None
    crop_applied_pct: float = 0.0
    message: str = ""


class MediaItem(BaseModel):
    id: str
    project_id: str
    filename: str
    media_type: MediaType
    mime_type: str
    file_size: int
    width: int = 0
    height: int = 0
    duration: float | None = None
    fps: float | None = None
    original_path: str
    original_url: str
    thumbnail_url: str | None = None
    created_at: str
    analyzed: bool = False
    photo_analysis: PhotoAnalysis | None = None
    video_analysis: VideoAnalysis | None = None
    stabilization: StabilizationResult = Field(default_factory=StabilizationResult)
    user_override_include: bool | None = None  # None = AI decides, True = force include, False = exclude


class AnalysisReport(BaseModel):
    project_id: str
    total_media: int
    total_photos: int
    total_videos: int
    best_photos: list[MediaItem]
    best_videos: list[MediaItem]
    shaky_clips: list[MediaItem]
    blurry_clips: list[MediaItem]
    duplicate_photos: list[MediaItem]
    recommended_for_reel: list[MediaItem]
    recommended_sequence: list[str] = Field(default_factory=list)
    detected_scenes: list[str]
    generated_at: str


class TimelineClip(BaseModel):
    clip_id: str
    media_id: str
    media_type: MediaType
    filename: str
    source_url: str
    thumbnail_url: str | None = None
    use_stabilized: bool = True
    trim_start: float = 0.0
    trim_end: float = 3.0
    duration: float = 3.0
    transition: TransitionType = TransitionType.CROSSFADE
    caption: str = ""
    location_label: str = ""
    color_grade: ColorGradePreset = ColorGradePreset.CINEMATIC_TEAL_ORANGE
    brightness: float = 0.0  # -0.3 to 0.3
    contrast: float = 1.0    # 0.7 to 1.5
    saturation: float = 1.0  # 0.5 to 1.8
    speed: float = 1.0       # 0.5 to 2.0
    keep_original_audio: bool = False


class MusicConfig(BaseModel):
    track_id: str | None = None
    track_name: str = "None"
    track_url: str | None = None
    volume: float = 0.75
    fade_in: float = 1.0
    fade_out: float = 1.5
    beat_sync: bool = True
    preserve_original_audio: bool = True
    original_audio_volume: float = 0.35
    duck_music: bool = True


class CaptionBundle(BaseModel):
    style: CaptionStyle
    reel_title: str
    opening_text: str
    closing_text: str
    location_captions: list[str]
    short_captions: list[str]
    instagram_caption: str
    hashtags: list[str]


class ReelProject(BaseModel):
    id: str
    project_id: str
    name: str
    style: EditingStyle
    aspect_ratio: ReelFormat = ReelFormat.INSTAGRAM_REEL
    target_duration: float = 20.0
    clips: list[TimelineClip] = Field(default_factory=list)
    music: MusicConfig = Field(default_factory=MusicConfig)
    captions: CaptionBundle | None = None
    preview_url: str | None = None
    created_at: str
    updated_at: str


class StorySlide(BaseModel):
    slide_id: str
    order: int
    template_type: str
    media_id: str
    media_type: MediaType
    source_url: str
    thumbnail_url: str | None = None
    headline: str
    caption: str
    location_label: str = ""
    duration: float = 4.0
    transition: TransitionType = TransitionType.CROSSFADE
    color_grade: ColorGradePreset = ColorGradePreset.WARM_GOLDEN_HOUR
    rendered_url: str | None = None


class StorySequence(BaseModel):
    id: str
    project_id: str
    title: str
    theme: str = "cinematic_dark"  # cinematic_dark, warm_editorial, minimal_mono, vibrant_pop
    slides: list[StorySlide] = Field(default_factory=list)
    music: MusicConfig = Field(default_factory=MusicConfig)
    combined_preview_url: str | None = None
    created_at: str


class ExportRecord(BaseModel):
    id: str
    project_id: str
    reel_id: str | None = None
    story_id: str | None = None
    export_format: ExportFormat
    filename: str
    download_url: str
    slide_urls: list[str] = Field(default_factory=list)
    width: int
    height: int
    duration: float
    file_size: int
    created_at: str


class Project(BaseModel):
    id: str
    name: str
    locations: list[str] = Field(default_factory=list)
    travel_dates: str = ""
    description: str = ""
    default_style: EditingStyle = EditingStyle.CINEMATIC_TRAVEL
    default_caption_style: CaptionStyle = CaptionStyle.CINEMATIC
    created_at: str
    updated_at: str
    media_items: list[MediaItem] = Field(default_factory=list)
    reels: list[ReelProject] = Field(default_factory=list)
    stories: list[StorySequence] = Field(default_factory=list)
    exports: list[ExportRecord] = Field(default_factory=list)


class GenerateReelRequest(BaseModel):
    style: EditingStyle = EditingStyle.CINEMATIC_TRAVEL
    aspect_ratio: ReelFormat = ReelFormat.INSTAGRAM_REEL
    target_duration: float = Field(default=18.0, ge=5.0, le=90.0)
    music_track_id: str | None = None
    caption_style: CaptionStyle = CaptionStyle.CINEMATIC
    auto_stabilize: bool = True
    beat_sync: bool = True


class GenerateVariationsRequest(BaseModel):
    aspect_ratio: ReelFormat = ReelFormat.INSTAGRAM_REEL
    target_duration: float = Field(default=18.0, ge=5.0, le=90.0)
    music_track_id: str | None = None


class GenerateStoryRequest(BaseModel):
    caption_style: CaptionStyle = CaptionStyle.AESTHETIC
    theme: str = "cinematic_dark"
    max_slides: int = Field(default=8, ge=3, le=12)
    music_track_id: str | None = None


class ExportRequest(BaseModel):
    reel_id: str | None = None
    story_id: str | None = None
    export_format: ExportFormat = ExportFormat.REEL_9_16
    target_duration: float | None = None


class JobResponse(BaseModel):
    job_id: str
    job_type: str
    project_id: str
    status: str
    progress: float
    message: str
    result: Any = None
    error: str | None = None
