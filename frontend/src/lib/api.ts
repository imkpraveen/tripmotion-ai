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

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

const TOKEN_STORAGE_KEY = "tripmotion_studio_token";

export function getStudioToken(): string {
  if (typeof window === "undefined") return "";
  return window.localStorage.getItem(TOKEN_STORAGE_KEY) || "";
}

export function setStudioToken(token: string): void {
  if (typeof window === "undefined") return;
  if (token.trim()) {
    window.localStorage.setItem(TOKEN_STORAGE_KEY, token.trim());
  } else {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

export class UnauthorizedError extends Error {
  constructor(message = "Studio access token required.") {
    super(message);
    this.name = "UnauthorizedError";
  }
}

export function mediaUrl(path: string | null | undefined): string {
  if (!path) return "";
  const full = path.startsWith("http://") || path.startsWith("https://") ? path : `${API_BASE}${path}`;
  const tok = getStudioToken();
  if (tok && path.includes("/media/")) {
    const sep = full.includes("?") ? "&" : "?";
    return `${full}${sep}token=${encodeURIComponent(tok)}`;
  }
  return full;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const tok = getStudioToken();
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(tok ? { "X-Studio-Token": tok } : {}),
      ...(init?.headers || {}),
    },
  });
  if (res.status === 401) {
    throw new UnauthorizedError("Studio access token required.");
  }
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
  retryJob: (jobId: string) => request<JobResponse>(`/api/jobs/${jobId}/retry`, { method: "POST" }),

  uploadResumableFile: async (
    projectId: string,
    file: File,
    onProgress: (pct: number) => void
  ): Promise<MediaItem> => {
    const CHUNK_SIZE = 2 * 1024 * 1024; // 2MB chunks for resilient mobile uploads
    const totalChunks = Math.max(1, Math.ceil(file.size / CHUNK_SIZE));
    const init = await request<{ upload_id: string; total_chunks: number }>(
      `/api/projects/${projectId}/media/upload/init`,
      {
        method: "POST",
        body: JSON.stringify({ filename: file.name, file_size: file.size, total_chunks: totalChunks }),
      }
    );

    for (let idx = 0; idx < totalChunks; idx++) {
      const start = idx * CHUNK_SIZE;
      const end = Math.min(file.size, start + CHUNK_SIZE);
      const slice = file.slice(start, end);
      let attempt = 0;
      while (attempt < 3) {
        try {
          const form = new FormData();
          form.append("chunk_index", String(idx));
          form.append("chunk", slice, file.name);
          const tok = getStudioToken();
          const res = await fetch(`${API_BASE}/api/projects/${projectId}/media/upload/chunk/${init.upload_id}`, {
            method: "PUT",
            headers: tok ? { "X-Studio-Token": tok } : undefined,
            body: form,
          });
          if (!res.ok) throw new Error(`Chunk ${idx} failed`);
          break;
        } catch (err) {
          attempt += 1;
          if (attempt >= 3) throw err;
          await new Promise((r) => setTimeout(r, 800 * attempt));
        }
      }
      onProgress(Math.round(((idx + 1) / totalChunks) * 95));
    }

    const item = await request<MediaItem>(
      `/api/projects/${projectId}/media/upload/complete/${init.upload_id}`,
      { method: "POST" }
    );
    onProgress(100);
    return item;
  },
};

export function requestNotificationPermission(): void {
  if (typeof window !== "undefined" && "Notification" in window && Notification.permission === "default") {
    Notification.requestPermission().catch(() => {});
  }
}

export function notifyJobDone(title: string, body: string): void {
  if (typeof window !== "undefined" && "Notification" in window && Notification.permission === "granted") {
    try {
      new Notification(title, { body, icon: "/icons/icon-192.png" });
    } catch {
      // Ignore on restricted mobile browsers
    }
  }
}

export async function pollJobUntilDone(
  jobId: string,
  onUpdate: (job: JobResponse) => void,
  intervalMs = 1500
): Promise<JobResponse> {
  while (true) {
    const job = await api.getJob(jobId);
    onUpdate(job);
    if (job.status === "completed" || job.status === "failed" || job.status === "cancelled") {
      if (job.status === "completed") {
        notifyJobDone("TripMotion AI", job.message || "Your travel video is ready!");
      }
      return job;
    }
    await new Promise((r) => setTimeout(r, intervalMs));
  }
}
