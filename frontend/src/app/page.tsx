"use client";

import { useCallback, useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  Brain,
  Compass,
  Download,
  Film,
  FolderKanban,
  Layers,
  MapPin,
  Plus,
  Sparkles,
  Trash2,
  UploadCloud,
  Waves,
} from "lucide-react";
import { CreateProjectModal } from "@/components/CreateProjectModal";
import { ExportCenterPanel } from "@/components/ExportCenterPanel";
import { IntelligencePanel } from "@/components/IntelligencePanel";
import { MediaUploadPanel } from "@/components/MediaUploadPanel";
import { ReelStudioPanel } from "@/components/ReelStudioPanel";
import { StabilizationPanel } from "@/components/StabilizationPanel";
import { StoryStudioPanel } from "@/components/StoryStudioPanel";
import { api, pollJobUntilDone, setStudioToken, UnauthorizedError } from "@/lib/api";
import type {
  AnalysisReport,
  CaptionStyle,
  EditingStyle,
  ExportFormat,
  JobResponse,
  Project,
} from "@/types";

type NavSection =
  | "projects"
  | "upload"
  | "intelligence"
  | "stabilization"
  | "reel_studio"
  | "story_studio"
  | "exports";

export default function HomePage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProject, setActiveProject] = useState<Project | null>(null);
  const [report, setReport] = useState<AnalysisReport | null>(null);
  const [section, setSection] = useState<NavSection>("projects");
  const [createOpen, setCreateOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);
  const [activeExportJob, setActiveExportJob] = useState<JobResponse | null>(null);
  const [backendError, setBackendError] = useState<string | null>(null);
  const [authRequired, setAuthRequired] = useState(false);
  const [tokenInput, setTokenInput] = useState("");

  const loadProjects = useCallback(async (selectId?: string) => {
    try {
      setBackendError(null);
      setAuthRequired(false);
      const list = await api.listProjects();
      setProjects(list);
      const targetId = selectId || activeProject?.id || list[0]?.id;
      if (targetId) {
        const full = await api.getProject(targetId);
        setActiveProject(full);
        if (full.media_items.some((m) => m.analyzed)) {
          const rep = await api.getAnalysisReport(full.id);
          setReport(rep);
        } else {
          setReport(null);
        }
      } else {
        setActiveProject(null);
        setReport(null);
      }
    } catch (err) {
      if (err instanceof UnauthorizedError) {
        setAuthRequired(true);
      } else {
        setBackendError(
          err instanceof Error ? err.message : "Unable to connect to TripMotion AI backend"
        );
      }
    } finally {
      setLoading(false);
    }
  }, [activeProject?.id]);

  useEffect(() => {
    loadProjects();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  async function handleCreateProject(payload: {
    name: string;
    locations: string[];
    travel_dates: string;
    description: string;
    default_style: EditingStyle;
    default_caption_style: CaptionStyle;
  }) {
    const created = await api.createProject(payload);
    await loadProjects(created.id);
    setSection("upload");
  }

  async function handleSelectProject(id: string) {
    setLoading(true);
    await loadProjects(id);
    setSection("upload");
  }

  async function handleDeleteProject(id: string) {
    await api.deleteProject(id);
    await loadProjects();
  }

  async function handleRunAnalysis() {
    if (!activeProject) return;
    setAnalyzing(true);
    try {
      const job = await api.runAnalysis(activeProject.id);
      await pollJobUntilDone(job.job_id, () => {});
      await loadProjects(activeProject.id);
      setSection("intelligence");
    } finally {
      setAnalyzing(false);
    }
  }

  async function handleStartExport(
    opts: { reelId?: string; storyId?: string },
    format: ExportFormat
  ) {
    if (!activeProject) return;
    setSection("exports");
    if (typeof window !== "undefined" && "Notification" in window && Notification.permission === "default") {
      Notification.requestPermission().catch(() => {});
    }
    const job = await api.startExport(activeProject.id, {
      reel_id: opts.reelId ?? null,
      story_id: opts.storyId ?? null,
      export_format: format,
    });
    setActiveExportJob(job);
    await pollJobUntilDone(job.job_id, (j) => setActiveExportJob(j));
    await loadProjects(activeProject.id);
  }

  const navItems: Array<{ id: NavSection; label: string; shortLabel: string; icon: React.ComponentType<{ className?: string }> }> = [
    { id: "projects", label: "Recent Projects", shortLabel: "Trips", icon: FolderKanban },
    { id: "upload", label: "Upload Media", shortLabel: "Upload", icon: UploadCloud },
    { id: "intelligence", label: "My Travel Memories", shortLabel: "Memories", icon: Brain },
    { id: "stabilization", label: "Stabilization Lab", shortLabel: "Stabilize", icon: Waves },
    { id: "reel_studio", label: "AI Editing Studio", shortLabel: "Studio", icon: Film },
    { id: "story_studio", label: "Instagram Stories", shortLabel: "Stories", icon: Layers },
    { id: "exports", label: "Exported Videos", shortLabel: "Exports", icon: Download },
  ];

  const mobilePrimaryTabs: NavSection[] = ["projects", "upload", "reel_studio", "story_studio", "exports"];

  return (
    <div className="flex min-h-screen flex-col bg-[#07080c] text-zinc-100 lg:flex-row">
      {/* Sidebar (compact header on mobile, full sidebar on desktop) */}
      <aside className="w-full shrink-0 border-b border-zinc-800/80 bg-[#0a0c12] p-3.5 sm:p-4 lg:w-64 lg:border-b-0 lg:border-r">
        <div className="flex items-center justify-between lg:mb-6 lg:justify-start lg:gap-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-amber-400 to-orange-500 text-zinc-950 shadow-lg shadow-amber-500/20">
              <Compass className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-sm font-bold tracking-tight text-white">TripMotion AI</h1>
              <p className="text-[10px] text-zinc-400">Travel Reel & Story Studio</p>
            </div>
          </div>
          <div className="flex items-center gap-2 lg:hidden">
            {activeProject && (
              <>
                <button
                  onClick={() => setSection("intelligence")}
                  className={`rounded-lg px-2.5 py-1.5 text-[11px] font-medium ${
                    section === "intelligence" ? "bg-amber-500/20 text-amber-300" : "bg-zinc-900 text-zinc-300"
                  }`}
                >
                  AI
                </button>
                <button
                  onClick={() => setSection("stabilization")}
                  className={`rounded-lg px-2.5 py-1.5 text-[11px] font-medium ${
                    section === "stabilization" ? "bg-amber-500/20 text-amber-300" : "bg-zinc-900 text-zinc-300"
                  }`}
                >
                  Stabilize
                </button>
              </>
            )}
            <button
              onClick={() => setCreateOpen(true)}
              className="rounded-xl bg-amber-500 p-2 text-zinc-950"
              title="Create New Project"
            >
              <Plus className="h-4 w-4" />
            </button>
          </div>
        </div>

        <button
          onClick={() => setCreateOpen(true)}
          className="mb-5 hidden w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 px-4 py-2.5 text-xs font-semibold text-zinc-950 shadow-lg shadow-amber-500/20 transition hover:brightness-110 lg:flex"
        >
          <Plus className="h-4 w-4" />
          Create New Project
        </button>

        <nav className="hidden gap-1.5 lg:flex lg:flex-col">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = section === item.id;
            const disabled = item.id !== "projects" && !activeProject;
            return (
              <button
                key={item.id}
                disabled={disabled}
                onClick={() => setSection(item.id)}
                className={`flex shrink-0 items-center gap-2.5 rounded-xl px-3 py-2.5 text-xs font-medium transition ${
                  active
                    ? "bg-amber-500/15 text-amber-300 border border-amber-500/30"
                    : "text-zinc-400 hover:bg-zinc-900 hover:text-zinc-100"
                } disabled:opacity-35`}
              >
                <Icon className="h-4 w-4" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        {activeProject && (
          <div className="mt-6 hidden rounded-2xl border border-zinc-800/80 bg-[#0d1018] p-3.5 lg:block">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
              Active Trip
            </p>
            <p className="mt-1 truncate text-sm font-semibold text-white">{activeProject.name}</p>
            {activeProject.locations.length > 0 && (
              <p className="mt-1 flex items-center gap-1 truncate text-[11px] text-amber-300">
                <MapPin className="h-3 w-3 shrink-0" />
                {activeProject.locations.join(", ")}
              </p>
            )}
            <div className="mt-3 grid grid-cols-3 gap-1 text-center text-[10px] text-zinc-400">
              <div className="rounded-lg bg-zinc-900 py-1.5">
                <span className="block font-bold text-white">{activeProject.media_items.length}</span>
                Media
              </div>
              <div className="rounded-lg bg-zinc-900 py-1.5">
                <span className="block font-bold text-white">{activeProject.reels.length}</span>
                Reels
              </div>
              <div className="rounded-lg bg-zinc-900 py-1.5">
                <span className="block font-bold text-white">{activeProject.exports.length}</span>
                Exports
              </div>
            </div>
          </div>
        )}
      </aside>

      {/* Main Content */}
      <main className="flex-1 overflow-y-auto p-4 pb-24 lg:p-8 lg:pb-8">
        {authRequired && (
          <div className="mx-auto my-12 max-w-md rounded-2xl border border-amber-500/40 bg-[#0d1018] p-6 text-center shadow-2xl">
            <h2 className="text-lg font-semibold text-white">Studio Access Key Required</h2>
            <p className="mt-1 text-xs text-zinc-400">
              Enter the access token printed by your personal TripMotion AI backend server.
            </p>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                setStudioToken(tokenInput);
                setLoading(true);
                await loadProjects();
              }}
              className="mt-4 space-y-3"
            >
              <input
                type="password"
                required
                value={tokenInput}
                onChange={(e) => setTokenInput(e.target.value)}
                placeholder="Paste TRIPMOTION_ACCESS_TOKEN"
                className="w-full rounded-xl border border-zinc-800 bg-zinc-900 px-3.5 py-2.5 text-sm text-white outline-none focus:border-amber-500/60"
              />
              <button
                type="submit"
                className="w-full rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 py-2.5 text-sm font-semibold text-zinc-950"
              >
                Unlock Studio
              </button>
            </form>
          </div>
        )}

        {backendError && (
          <div className="mb-6 rounded-2xl border border-amber-500/35 bg-amber-500/10 p-4 text-xs text-amber-200">
            <span className="font-semibold text-amber-300">Frontend Studio Mode:</span>{" "}
            No video-processing backend is connected yet ({backendError}). The UI and PWA are active; set{" "}
            <code className="rounded bg-black/40 px-1.5 py-0.5 text-[11px]">NEXT_PUBLIC_API_URL</code> in Vercel
            (or run your local backend) to enable uploads and FFmpeg rendering.
          </div>
        )}

        {loading && !activeProject && projects.length === 0 ? (
          <div className="flex h-64 items-center justify-center text-sm text-zinc-400">
            Loading TripMotion AI Studio...
          </div>
        ) : (
          <motion.div
            key={section}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.2 }}
            className="mx-auto max-w-7xl space-y-6"
          >
            {section === "projects" && (
              <div className="space-y-6">
                <div className="relative overflow-hidden rounded-3xl border border-zinc-800/80 bg-gradient-to-br from-[#121624] via-[#0d1018] to-[#090b10] p-7">
                  <div className="max-w-2xl">
                    <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/30 bg-amber-500/10 px-3 py-1 text-[11px] font-medium text-amber-300">
                      <Sparkles className="h-3.5 w-3.5" />
                      100% Local AI & FFmpeg Creative Studio
                    </span>
                    <h2 className="mt-3 text-2xl font-bold tracking-tight text-white sm:text-3xl">
                      Turn raw travel footage into cinematic Reels & Stories.
                    </h2>
                    <p className="mt-2 text-sm text-zinc-400">
                      Upload hundreds of travel photos and shaky handheld clips. TripMotion AI scores quality,
                      stabilizes shaky footage, syncs cuts to music beats, and writes grounded travel captions.
                    </p>
                    <button
                      onClick={() => setCreateOpen(true)}
                      className="mt-5 inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 px-5 py-2.5 text-sm font-semibold text-zinc-950 shadow-lg shadow-amber-500/20 transition hover:brightness-110"
                    >
                      <Plus className="h-4 w-4" />
                      Create New Project
                    </button>
                  </div>
                </div>

                <div>
                  <h3 className="mb-3 text-sm font-semibold uppercase tracking-wider text-zinc-400">
                    Recent Projects ({projects.length})
                  </h3>
                  {projects.length === 0 ? (
                    <div className="rounded-2xl border border-zinc-800/70 bg-[#0c0e15] p-12 text-center">
                      <p className="text-sm font-medium text-zinc-300">No travel projects yet</p>
                      <p className="mt-1 text-xs text-zinc-500">
                        Create your first trip (e.g. &ldquo;Kerala Solo Trip&rdquo;) to start editing.
                      </p>
                    </div>
                  ) : (
                    <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
                      {projects.map((p) => (
                        <div
                          key={p.id}
                          onClick={() => handleSelectProject(p.id)}
                          className={`group cursor-pointer rounded-2xl border p-5 transition ${
                            activeProject?.id === p.id
                              ? "border-amber-500/50 bg-amber-500/5"
                              : "border-zinc-800/80 bg-[#0d1018] hover:border-zinc-700"
                          }`}
                        >
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <h4 className="text-base font-semibold text-white">{p.name}</h4>
                              <p className="mt-0.5 text-xs text-amber-300/90">
                                {p.locations.length > 0 ? p.locations.join(" • ") : "No locations set"}
                              </p>
                            </div>
                            <button
                              onClick={(e) => {
                                e.stopPropagation();
                                handleDeleteProject(p.id);
                              }}
                              className="rounded-lg p-1.5 text-zinc-500 opacity-0 transition hover:bg-zinc-800 hover:text-rose-400 group-hover:opacity-100"
                            >
                              <Trash2 className="h-4 w-4" />
                            </button>
                          </div>
                          {p.description && (
                            <p className="mt-2 line-clamp-2 text-xs text-zinc-400">{p.description}</p>
                          )}
                          <div className="mt-4 flex items-center justify-between text-[11px] text-zinc-500">
                            <span>{p.media_items.length} media files</span>
                            <span>{p.reels.length} reels • {p.stories.length} stories</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}

            {section === "upload" && activeProject && (
              <MediaUploadPanel
                projectId={activeProject.id}
                mediaItems={activeProject.media_items}
                onMediaChanged={() => loadProjects(activeProject.id)}
                onRunAnalysis={handleRunAnalysis}
              />
            )}

            {section === "intelligence" && activeProject && (
              <IntelligencePanel
                projectId={activeProject.id}
                report={report}
                analyzing={analyzing}
                onRunAnalysis={handleRunAnalysis}
                onOverrideChanged={() => loadProjects(activeProject.id)}
              />
            )}

            {section === "stabilization" && activeProject && (
              <StabilizationPanel
                projectId={activeProject.id}
                mediaItems={activeProject.media_items}
                onUpdated={() => loadProjects(activeProject.id)}
              />
            )}

            {section === "reel_studio" && activeProject && (
              <ReelStudioPanel
                project={activeProject}
                onProjectUpdated={() => loadProjects(activeProject.id)}
                onExportRequested={(reelId, format) => handleStartExport({ reelId }, format)}
              />
            )}

            {section === "story_studio" && activeProject && (
              <StoryStudioPanel
                project={activeProject}
                onProjectUpdated={() => loadProjects(activeProject.id)}
                onExportStory={(storyId, format) => handleStartExport({ storyId }, format)}
              />
            )}

            {section === "exports" && activeProject && (
              <ExportCenterPanel
                exportsList={activeProject.exports}
                activeExportJob={activeExportJob}
                onCancelExport={async (jobId) => {
                  await api.cancelJob(jobId);
                  setActiveExportJob(null);
                }}
                onRetryExport={async (jobId) => {
                  const retried = await api.retryJob(jobId);
                  setActiveExportJob(retried);
                  await pollJobUntilDone(retried.job_id, (j) => setActiveExportJob(j));
                  await loadProjects(activeProject.id);
                }}
              />
            )}
          </motion.div>
        )}
      </main>

      {/* Mobile Bottom Navigation Bar */}
      <nav className="fixed bottom-0 left-0 right-0 z-30 flex items-center justify-around border-t border-zinc-800/90 bg-[#0a0c12]/95 px-2 py-2 backdrop-blur-lg lg:hidden">
        {navItems
          .filter((item) => mobilePrimaryTabs.includes(item.id))
          .map((item) => {
            const Icon = item.icon;
            const active = section === item.id;
            const disabled = item.id !== "projects" && !activeProject;
            return (
              <button
                key={item.id}
                disabled={disabled}
                onClick={() => setSection(item.id)}
                className={`flex min-w-[56px] flex-col items-center gap-0.5 rounded-xl px-2 py-1 text-[10px] font-medium transition ${
                  active ? "text-amber-400" : "text-zinc-400"
                } disabled:opacity-35`}
              >
                <Icon className="h-5 w-5" />
                <span>{item.shortLabel}</span>
              </button>
            );
          })}
      </nav>

      <CreateProjectModal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        onCreate={handleCreateProject}
      />
    </div>
  );
}
