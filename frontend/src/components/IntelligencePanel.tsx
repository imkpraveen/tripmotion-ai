"use client";

import { useState } from "react";
import { AlertTriangle, CheckCircle2, Copy, Eye, Sparkles, ThumbsDown, ThumbsUp, Waves } from "lucide-react";
import { api, mediaUrl } from "@/lib/api";
import type { AnalysisReport, MediaItem } from "@/types";

interface Props {
  projectId: string;
  report: AnalysisReport | null;
  analyzing: boolean;
  onRunAnalysis: () => Promise<void>;
  onOverrideChanged: () => Promise<void>;
}

type CategoryTab = "recommended" | "best_photos" | "best_videos" | "shaky" | "blurry" | "duplicates";

export function IntelligencePanel({
  projectId,
  report,
  analyzing,
  onRunAnalysis,
  onOverrideChanged,
}: Props) {
  const [tab, setTab] = useState<CategoryTab>("recommended");

  async function setOverride(mediaId: string, include: boolean | null) {
    await api.setMediaOverride(projectId, mediaId, include);
    await onOverrideChanged();
  }

  const activeItems: MediaItem[] = !report
    ? []
    : tab === "recommended"
    ? report.recommended_for_reel
    : tab === "best_photos"
    ? report.best_photos
    : tab === "best_videos"
    ? report.best_videos
    : tab === "shaky"
    ? report.shaky_clips
    : tab === "blurry"
    ? report.blurry_clips
    : report.duplicate_photos;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-zinc-800/80 bg-[#0d1018] p-5">
        <div>
          <h3 className="text-lg font-semibold text-white">AI Media Intelligence Engine</h3>
          <p className="text-xs text-zinc-400">
            Local OpenCV & PySceneDetect scoring for blur, shake, faces, duplicates, and scenic composition.
          </p>
        </div>
        <button
          onClick={onRunAnalysis}
          disabled={analyzing}
          className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-indigo-500 to-violet-500 px-5 py-2.5 text-sm font-semibold text-white shadow-lg shadow-indigo-500/20 transition hover:brightness-110 disabled:opacity-50"
        >
          <Sparkles className="h-4 w-4" />
          {analyzing ? "Analyzing Media..." : "Run AI Analysis"}
        </button>
      </div>

      {report && (
        <>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            {[
              { id: "recommended" as CategoryTab, label: "Recommended", count: report.recommended_for_reel.length, icon: Sparkles, color: "text-amber-400" },
              { id: "best_photos" as CategoryTab, label: "Best Photos", count: report.best_photos.length, icon: CheckCircle2, color: "text-emerald-400" },
              { id: "best_videos" as CategoryTab, label: "Best Videos", count: report.best_videos.length, icon: Eye, color: "text-sky-400" },
              { id: "shaky" as CategoryTab, label: "Shaky Clips", count: report.shaky_clips.length, icon: Waves, color: "text-orange-400" },
              { id: "blurry" as CategoryTab, label: "Low Quality", count: report.blurry_clips.length, icon: AlertTriangle, color: "text-rose-400" },
              { id: "duplicates" as CategoryTab, label: "Duplicates", count: report.duplicate_photos.length, icon: Copy, color: "text-zinc-400" },
            ].map((card) => {
              const Icon = card.icon;
              const selected = tab === card.id;
              return (
                <button
                  key={card.id}
                  onClick={() => setTab(card.id)}
                  className={`rounded-2xl border p-4 text-left transition ${
                    selected
                      ? "border-amber-500/60 bg-amber-500/10"
                      : "border-zinc-800/80 bg-[#0d1018] hover:border-zinc-700"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <Icon className={`h-4 w-4 ${card.color}`} />
                    <span className="text-lg font-bold text-white">{card.count}</span>
                  </div>
                  <p className="mt-2 text-xs font-medium text-zinc-300">{card.label}</p>
                </button>
              );
            })}
          </div>

          {report.detected_scenes.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 rounded-2xl border border-zinc-800/80 bg-[#0c0e15] px-4 py-3">
              <span className="text-xs font-medium text-zinc-400">Detected Visual Themes:</span>
              {report.detected_scenes.map((tag) => (
                <span
                  key={tag}
                  className="rounded-full border border-zinc-700/80 bg-zinc-900 px-2.5 py-0.5 text-[11px] capitalize text-zinc-200"
                >
                  {tag.replace("_", " ")}
                </span>
              ))}
            </div>
          )}

          {activeItems.length === 0 ? (
            <div className="rounded-2xl border border-zinc-800/70 bg-[#0c0e15] p-10 text-center text-sm text-zinc-400">
              No media items in this category.
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
              {activeItems.map((item) => {
                const score = item.photo_analysis?.quality_score ?? item.video_analysis?.quality_score ?? 0;
                const tags = item.photo_analysis?.scene_tags ?? item.video_analysis?.scene_tags ?? [];
                return (
                  <div
                    key={item.id}
                    className="flex gap-3.5 rounded-2xl border border-zinc-800/80 bg-[#0d1018] p-3.5"
                  >
                    <img
                      src={mediaUrl(item.thumbnail_url)}
                      alt={item.filename}
                      className="h-24 w-20 shrink-0 rounded-xl object-cover bg-zinc-900"
                    />
                    <div className="flex min-w-0 flex-1 flex-col justify-between">
                      <div>
                        <div className="flex items-center justify-between gap-2">
                          <p className="truncate text-sm font-medium text-white">{item.filename}</p>
                          <span className="shrink-0 rounded-lg bg-zinc-800 px-2 py-0.5 text-xs font-semibold text-amber-400">
                            {Math.round(score)}/100
                          </span>
                        </div>
                        <div className="mt-1 flex flex-wrap gap-1">
                          {tags.slice(0, 3).map((t) => (
                            <span key={t} className="rounded bg-zinc-800/90 px-1.5 py-0.5 text-[10px] text-zinc-300">
                              {t}
                            </span>
                          ))}
                          {item.video_analysis?.needs_stabilization && (
                            <span className="rounded bg-orange-500/20 px-1.5 py-0.5 text-[10px] text-orange-300">
                              Shake {item.video_analysis.shake_score.toFixed(2)}
                            </span>
                          )}
                          {item.photo_analysis?.duplicate_of && (
                            <span className="rounded bg-zinc-700 px-1.5 py-0.5 text-[10px] text-zinc-300">
                              Near-duplicate
                            </span>
                          )}
                        </div>
                      </div>

                      <div className="mt-2 flex items-center gap-2">
                        <button
                          onClick={() =>
                            setOverride(item.id, item.user_override_include === true ? null : true)
                          }
                          className={`flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] transition ${
                            item.user_override_include === true
                              ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                              : "bg-zinc-900 text-zinc-400 hover:text-white"
                          }`}
                        >
                          <ThumbsUp className="h-3 w-3" />
                          Include
                        </button>
                        <button
                          onClick={() =>
                            setOverride(item.id, item.user_override_include === false ? null : false)
                          }
                          className={`flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] transition ${
                            item.user_override_include === false
                              ? "bg-rose-500/20 text-rose-300 border border-rose-500/40"
                              : "bg-zinc-900 text-zinc-400 hover:text-white"
                          }`}
                        >
                          <ThumbsDown className="h-3 w-3" />
                          Exclude
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </>
      )}
    </div>
  );
}
