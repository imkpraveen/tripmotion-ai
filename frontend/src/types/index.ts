export type MediaType = "photo" | "video";

export type EditingStyle =
  | "cinematic_travel"
  | "instagram_trending"
  | "emotional_memories"
  | "adventure_style"
  | "minimal_aesthetic";

export type CaptionStyle =
  | "aesthetic"
  | "emotional"
  | "minimal"
  | "adventurous"
  | "travel_influencer"
  | "devotional"
  | "cinematic";

export type ReelFormat = "9:16" | "16:9";
export type StabilizationIntensity = "low" | "medium" | "high";
export type TransitionType = "crossfade" | "slide_left" | "zoom_in" | "dip_to_black" | "cut";
export type ColorGradePreset =
  | "natural"
  | "cinematic_teal_orange"
  | "warm_golden_hour"
  | "moody_film"
  | "vibrant_travel";

export type ExportFormat =
  | "reel_9_16"
  | "story_9_16_slides"
  | "story_9_16_combined"
  | "landscape_16_9"
  | "preview_720p";

export interface PhotoAnalysis {
  blur_score: number;
  is_blurry: boolean;
  brightness: number;
  contrast: number;
  color_vibrancy: number;
  aesthetic_score?: number;
  face_count: number;
  scene_tags: string[];
  orientation: string;
  perceptual_hash: string;
  duplicate_of: string | null;
  quality_score: number;
}

export interface VideoAnalysis {
  scene_timestamps: number[];
  important_frames?: string[];
  best_segment_start: number;
  best_segment_end: number;
  shake_score: number;
  motion_pattern?: string;
  needs_stabilization: boolean;
  motion_blur_score: number;
  is_low_quality: boolean;
  quality_score: number;
  scene_tags: string[];
  orientation: string;
}

export interface StabilizationResult {
  status: string;
  method: string | null;
  intensity: StabilizationIntensity;
  stabilized_url: string | null;
  stabilized_path: string | null;
  original_shake_score: number;
  post_shake_score: number | null;
  crop_applied_pct?: number;
  message: string;
}

export interface MediaItem {
  id: string;
  project_id: string;
  filename: string;
  media_type: MediaType;
  mime_type: string;
  file_size: number;
  width: number;
  height: number;
  duration: number | null;
  fps: number | null;
  original_path: string;
  original_url: string;
  thumbnail_url: string | null;
  created_at: string;
  analyzed: boolean;
  photo_analysis: PhotoAnalysis | null;
  video_analysis: VideoAnalysis | null;
  stabilization: StabilizationResult;
  user_override_include: boolean | null;
}

export interface AnalysisReport {
  project_id: string;
  total_media: number;
  total_photos: number;
  total_videos: number;
  best_photos: MediaItem[];
  best_videos: MediaItem[];
  shaky_clips: MediaItem[];
  blurry_clips: MediaItem[];
  duplicate_photos: MediaItem[];
  recommended_for_reel: MediaItem[];
  detected_scenes: string[];
  generated_at: string;
}

export interface TimelineClip {
  clip_id: string;
  media_id: string;
  media_type: MediaType;
  filename: string;
  source_url: string;
  thumbnail_url: string | null;
  use_stabilized: boolean;
  trim_start: number;
  trim_end: number;
  duration: number;
  transition: TransitionType;
  caption: string;
  location_label: string;
  color_grade: ColorGradePreset;
  brightness: number;
  contrast: number;
  saturation: number;
  speed: number;
  keep_original_audio: boolean;
}

export interface MusicConfig {
  track_id: string | null;
  track_name: string;
  track_url: string | null;
  volume: number;
  fade_in: number;
  fade_out: number;
  beat_sync: boolean;
  preserve_original_audio?: boolean;
  original_audio_volume?: number;
  duck_music?: boolean;
}

export interface MusicTrack {
  id: string;
  name: string;
  mood: string;
  bpm: number;
  duration: number;
  url: string;
  is_custom: boolean;
}

export interface CaptionBundle {
  style: CaptionStyle;
  reel_title: string;
  opening_text: string;
  closing_text: string;
  location_captions: string[];
  short_captions: string[];
  instagram_caption: string;
  hashtags: string[];
}

export interface ReelProject {
  id: string;
  project_id: string;
  name: string;
  style: EditingStyle;
  aspect_ratio: ReelFormat;
  target_duration: number;
  clips: TimelineClip[];
  music: MusicConfig;
  captions: CaptionBundle | null;
  preview_url: string | null;
  created_at: string;
  updated_at: string;
}

export interface StorySlide {
  slide_id: string;
  order: number;
  template_type: string;
  media_id: string;
  media_type: MediaType;
  source_url: string;
  thumbnail_url: string | null;
  headline: string;
  caption: string;
  location_label: string;
  duration: number;
  transition: TransitionType;
  color_grade: ColorGradePreset;
  rendered_url: string | null;
}

export interface StorySequence {
  id: string;
  project_id: string;
  title: string;
  slides: StorySlide[];
  music: MusicConfig;
  combined_preview_url: string | null;
  created_at: string;
}

export interface ExportRecord {
  id: string;
  project_id: string;
  reel_id: string | null;
  story_id: string | null;
  export_format: ExportFormat;
  filename: string;
  download_url: string;
  slide_urls: string[];
  width: number;
  height: number;
  duration: number;
  file_size: number;
  created_at: string;
}

export interface Project {
  id: string;
  name: string;
  locations: string[];
  travel_dates: string;
  description: string;
  default_style: EditingStyle;
  default_caption_style: CaptionStyle;
  created_at: string;
  updated_at: string;
  media_items: MediaItem[];
  reels: ReelProject[];
  stories: StorySequence[];
  exports: ExportRecord[];
}

export interface JobResponse {
  job_id: string;
  job_type: string;
  project_id: string;
  status: "queued" | "running" | "completed" | "failed" | "cancelled";
  progress: number;
  message: string;
  result: unknown;
  error: string | null;
}
