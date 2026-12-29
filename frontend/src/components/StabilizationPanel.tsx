"use client";

import { useState } from "react";
import { CheckCircle2, ShieldAlert, Sparkles, Waves } from "lucide-react";
import { api, mediaUrl, pollJobUntilDone } from "@/lib/api";
import type { MediaItem, StabilizationIntensity } from "@/types";

interface Props {
  projectId: string;
  mediaItems: MediaItem[];
  onUpdated: () => Promise<void>;
}

export function StabilizationPanel({ projectId, mediaItems, onUpdated }: Props) {
  const [intensity, setIntensity] = useState<StabilizationIntensity>("medium");
  const [busyClipId, setBusyClipId] = useState<string | null>(null);
  const [batchMsg, setBatchMsg] = useState<string | null>(null);
  const [batchRunning, setBatchRunning] = useState(false);

  const videos = mediaItems.filter((m) => m.media_type === "video");
  const shakyCount = videos.filter((v) => v.video_analysis?.needs_stabilization).length;

  async function stabilizeOne(mediaId: string, force = false) {
    setBusyClipId(mediaId);
    try {
      await api.stabilizeClip(projectId, mediaId, intensity, force);
      await onUpdated();
    } finally {
      setBusyClipId(null);
    }
  }

  async function stabilizeAll() {
    setBatchRunning(true);
    setBatchMsg("Starting stabilization pipeline...");
    try {
      const job = await api.stabilizeAllShaky(projectId, intensity, false);
      const finalJob = await pollJobUntilDone(job.job_id, (j) => {
        setBatchMsg(`${j.message} (${Math.round(j.progress)}%)`);
      });
      setBatchMsg(finalJob.message);
      await onUpdated();
    } catch (err) {
      setBatchMsg(err instanceof Error ? err.message : "Stabilization failed");
    } finally {
      setBatchRunning(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-zinc-800/80 bg-[#0d1018] p-5">
        <div>
          <h3 className="text-lg font-semibold text-white">Intelligent Video Stabilization Lab</h3>
          <p className="text-xs text-zinc-400">
            2-pass FFmpeg vidstab (with deshake fallback) smooths handheld shake while preserving originals.
            {shakyCount > 0 ? ` ${shakyCount} shaky clip(s) detected.` : " All analyzed clips look steady."}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <select
            value={intensity}
            onChange={(e) => setIntensity(e.target.value as StabilizationIntensity)}
            className="rounded-xl border border-zinc-800 bg-zinc-900 px-3 py-2 text-xs text-white outline-none"
          >
            <option value="low">Low Intensity (Minimal Crop)</option>
            <option value="medium">Medium Intensity (Balanced)</option>
            <option value="high">High Intensity (Strong Smooth)</option>
          </select>

          <button
            onClick={stabilizeAll}
            disabled={batchRunning || shakyCount === 0}
            className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 px-4 py-2 text-xs font-semibold text-zinc-950 transition hover:brightness-110 disabled:opacity-40"
          >
            <Waves className="h-4 w-4" />
            {batchRunning ? "Stabilizing..." : `Stabilize Shaky Clips (${shakyCount})`}
          </button>
        </div>
      </div>

      {batchMsg && (
        <div className="rounded-xl border border-zinc-800 bg-zinc-900/70 px-4 py-2.5 text-xs text-zinc-200">
          {batchMsg}
        </div>
      )}

      {videos.length === 0 ? (
        <div className="rounded-2xl border border-zinc-800/70 bg-[#0c0e15] p-10 text-center text-sm text-zinc-400">
          Upload video clips to inspect camera shake and run stabilization.
        </div>
      ) : (
        <div className="space-y-4">
          {videos.map((v) => {
            const stab = v.stabilization;
            const shake = v.video_analysis?.shake_score ?? stab.original_shake_score ?? 0;
            const isShaky = v.video_analysis?.needs_stabilization ?? false;
            return (
              <div
                key={v.id}
                className="rounded-2xl border border-zinc-800/80 bg-[#0d1018] p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h4 className="text-sm font-semibold text-white">{v.filename}</h4>
                      {stab.status === "stabilized" ? (
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-medium text-emerald-300">
                          <CheckCircle2 className="h-3 w-3" /> Stabilized ({stab.method})
                        </span>
                      ) : isShaky ? (
                        <span className="inline-flex items-center gap-1 rounded-full bg-orange-500/15 px-2.5 py-0.5 text-[11px] font-medium text-orange-300">
                          <ShieldAlert className="h-3 w-3" /> Shake Detected ({shake.toFixed(2)})
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 rounded-full bg-zinc-800 px-2.5 py-0.5 text-[11px] text-zinc-300">
                          Steady ({shake.toFixed(2)})
                        </span>
                      )}
                    </div>
                    <p className="mt-1 text-xs text-zinc-400">
                      {stab.message || `Original shake score: ${shake.toFixed(2)}`}
                    </p>
                  </div>

                  <button
                    onClick={() => stabilizeOne(v.id, true)}
                    disabled={busyClipId === v.id}
                    className="flex items-center gap-1.5 rounded-xl border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-medium text-zinc-200 transition hover:bg-zinc-800 disabled:opacity-50"
                  >
                    <Sparkles className="h-3.5 w-3.5 text-amber-400" />
                    {busyClipId === v.id ? "Processing..." : stab.status === "stabilized" ? "Re-Stabilize" : "Stabilize Clip"}
                  </button>
                </div>

                {stab.status === "stabilized" && stab.stabilized_url && (
                  <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
                    <div>
                      <p className="mb-1.5 text-[11px] font-medium uppercase tracking-wider text-zinc-400">
                        Before (Original • Shake {stab.original_shake_score.toFixed(2)})
                      </p>
                      <video
                        src={mediaUrl(v.original_url)}
                        controls
                        muted
                        className="aspect-video w-full rounded-xl border border-zinc-800 bg-black object-contain"
                      />
                    </div>
                    <div>
                      <p className="mb-1.5 text-[11px] font-medium uppercase tracking-wider text-emerald-400">
                        After (Stabilized • Shake {(stab.post_shake_score ?? 0).toFixed(2)})
                      </p>
                      <video
                        src={mediaUrl(stab.stabilized_url)}
                        controls
                        muted
                        className="aspect-video w-full rounded-xl border border-emerald-500/30 bg-black object-contain"
                      />
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
