import type {
  AnalysisReport,
  CaptionBundle,
  CaptionStyle,
  EditingStyle,
  ExportFormat,
  JobResponse,
  MediaItem,
  MusicConfig,
  MusicTrack,
  Project,
  ReelFormat,
  ReelProject,
  StabilizationIntensity,
  StorySequence,
  StorySlide,
  TimelineClip,
} from "@/types";

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export function mediaUrl(path: string | null | undefined): string {
  if (!path) return "";
  if (path.startsWith("http://") || path.startsWith("https://")) return path;
  return `${API_BASE}${path}`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    const errText = await res.text();
    let msg = `Request failed (${res.status})`;
    try {
      const parsed = JSON.parse(errText);
      msg = parsed.detail || msg;
    } catch {
      if (errText) msg = errText;
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; stabilization_filters: Record<string, boolean> }>("/api/health"),

  listProjects: () => request<Project[]>("/api/projects"),
  getProject: (id: string) => request<Project>(`/api/projects/${id}`),
  createProject: (payload: {
    name: string;
    locations: string[];
    travel_dates: string;
    description: string;
    default_style: EditingStyle;
    default_caption_style: CaptionStyle;
  }) => request<Project>("/api/projects", { method: "POST", body: JSON.stringify(payload) }),
  deleteProject: (id: string) => request<{ deleted: boolean }>(`/api/projects/${id}`, { method: "DELETE" }),

  uploadMediaWithProgress: (
    projectId: string,
    files: File[],
    onProgress: (pct: number) => void
  ): Promise<{ uploaded: MediaItem[]; errors: Array<{ filename: string; error: string }> }> =>
    new Promise((resolve, reject) => {
      const form = new FormData();
      files.forEach((f) => form.append("files", f));
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${API_BASE}/api/projects/${projectId}/media/upload`);
      xhr.upload.onprogress = (ev) => {
        if (ev.lengthComputable) {
          onProgress(Math.round((ev.loaded / ev.total) * 100));
        }
      };
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(JSON.parse(xhr.responseText));
        } else {
          reject(new Error(xhr.responseText || `Upload failed (${xhr.status})`));
        }
      };
      xhr.onerror = () => reject(new Error("Network error during upload"));
      xhr.send(form);
    }),

  setMediaOverride: (projectId: string, mediaId: string, include: boolean | null) =>
    request<MediaItem>(`/api/projects/${projectId}/media/${mediaId}/override`, {
      method: "PATCH",
      body: JSON.stringify({ include }),
    }),

  deleteMedia: (projectId: string, mediaId: string) =>
    request<{ deleted: boolean }>(`/api/projects/${projectId}/media/${mediaId}`, { method: "DELETE" }),

  runAnalysis: (projectId: string) =>
    request<JobResponse>(`/api/projects/${projectId}/analysis/run`, { method: "POST" }),
  getAnalysisReport: (projectId: string) =>
    request<AnalysisReport>(`/api/projects/${projectId}/analysis/report`),

  stabilizeClip: (projectId: string, mediaId: string, intensity: StabilizationIntensity, force = false) =>
    request<MediaItem>(`/api/projects/${projectId}/stabilize/clip/${mediaId}`, {
      method: "POST",
      body: JSON.stringify({ intensity, force }),
    }),
  stabilizeAllShaky: (projectId: string, intensity: StabilizationIntensity, force = false) =>
    request<JobResponse>(`/api/projects/${projectId}/stabilize/all-shaky`, {
      method: "POST",
      body: JSON.stringify({ intensity, force }),
    }),

  listMusicTracks: (projectId?: string) =>
    request<MusicTrack[]>(`/api/music/tracks${projectId ? `?project_id=${projectId}` : ""}`),
  uploadCustomMusic: (projectId: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<MusicTrack>(`/api/projects/${projectId}/music/upload`, { method: "POST", body: form });
  },

  generateReel: (
    projectId: string,
    payload: {
      style: EditingStyle;
      aspect_ratio: ReelFormat;
      target_duration: number;
      music_track_id?: string | null;
      caption_style: CaptionStyle;
      auto_stabilize: boolean;
      beat_sync: boolean;
    }
  ) => request<JobResponse>(`/api/projects/${projectId}/reels/generate`, { method: "POST", body: JSON.stringify(payload) }),

  generateVariations: (
    projectId: string,
    payload: { aspect_ratio: ReelFormat; target_duration: number; music_track_id?: string | null }
  ) => request<JobResponse>(`/api/projects/${projectId}/reels/variations`, { method: "POST", body: JSON.stringify(payload) }),

  updateReel: (
    projectId: string,
    reelId: string,
    payload: { name?: string; clips?: TimelineClip[]; music?: MusicConfig; captions?: CaptionBundle | null }
  ) => request<ReelProject>(`/api/projects/${projectId}/reels/${reelId}`, { method: "PATCH", body: JSON.stringify(payload) }),

  regenerateClip: (projectId: string, reelId: string, clipId: string) =>
    request<ReelProject>(`/api/projects/${projectId}/reels/${reelId}/clips/${clipId}/regenerate`, {
      method: "POST",
    }),

  generateCaptions: (projectId: string, style: CaptionStyle) =>
    request<CaptionBundle>(`/api/projects/${projectId}/captions/generate`, {
      method: "POST",
      body: JSON.stringify({ style }),
    }),

  generateStory: (
    projectId: string,
    payload: { caption_style: CaptionStyle; theme?: string; max_slides: number; music_track_id?: string | null }
  ) => request<StorySequence>(`/api/projects/${projectId}/stories/generate`, { method: "POST", body: JSON.stringify(payload) }),

  updateStory: (
    projectId: string,
    storyId: string,
    payload: { title?: string; theme?: string; slides?: StorySlide[]; music?: MusicConfig }
  ) => request<StorySequence>(`/api/projects/${projectId}/stories/${storyId}`, { method: "PATCH", body: JSON.stringify(payload) }),

  startExport: (
    projectId: string,
    payload: { reel_id?: string | null; story_id?: string | null; export_format: ExportFormat }
  ) => request<JobResponse>(`/api/projects/${projectId}/exports`, { method: "POST", body: JSON.stringify(payload) }),

  getJob: (jobId: string) => request<JobResponse>(`/api/jobs/${jobId}`),
  cancelJob: (jobId: string) => request<{ cancelled: boolean }>(`/api/jobs/${jobId}/cancel`, { method: "POST" }),
};

export async function pollJobUntilDone(
  jobId: string,
  onUpdate: (job: JobResponse) => void,
  intervalMs = 900
): Promise<JobResponse> {
  while (true) {
    const job = await api.getJob(jobId);
    onUpdate(job);
    if (job.status === "completed" || job.status === "failed" || job.status === "cancelled") {
      return job;
    }
    await new Promise((r) => setTimeout(r, intervalMs));
  }
}
