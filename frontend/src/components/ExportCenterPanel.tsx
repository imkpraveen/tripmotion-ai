"use client";

import { Download, Film, RefreshCw, XCircle } from "lucide-react";
import { mediaUrl } from "@/lib/api";
import type { ExportRecord, JobResponse } from "@/types";

interface Props {
  exportsList: ExportRecord[];
  activeExportJob: JobResponse | null;
  onCancelExport: (jobId: string) => Promise<void>;
  onRetryExport?: (jobId: string) => Promise<void>;
}

function formatSize(bytes: number): string {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function ExportCenterPanel({ exportsList, activeExportJob, onCancelExport, onRetryExport }: Props) {
  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-zinc-800/80 bg-[#0d1018] p-5">
        <h3 className="text-lg font-semibold text-white">Exported Videos</h3>
        <p className="text-xs text-zinc-400">
          High-quality H.264 / AAC MP4 exports for Instagram Reels (1080×1920), Stories (1080×1920), and Landscape (1920×1080).
        </p>
      </div>

      {activeExportJob && (activeExportJob.status === "running" || activeExportJob.status === "queued") && (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-amber-500/40 bg-amber-500/10 p-4">
          <div className="flex-1 min-w-[220px]">
            <div className="mb-1 flex justify-between text-xs font-medium text-amber-200">
              <span>{activeExportJob.message}</span>
              <span>{Math.round(activeExportJob.progress)}%</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-zinc-800">
              <div
                className="h-full bg-gradient-to-r from-amber-500 to-orange-500 transition-all"
                style={{ width: `${activeExportJob.progress}%` }}
              />
            </div>
          </div>
          <button
            onClick={() => onCancelExport(activeExportJob.job_id)}
            className="flex min-h-[40px] items-center gap-1.5 rounded-xl border border-rose-500/40 bg-rose-500/15 px-3 py-1.5 text-xs font-medium text-rose-300 hover:bg-rose-500/25"
          >
            <XCircle className="h-3.5 w-3.5" />
            Cancel
          </button>
        </div>
      )}

      {activeExportJob && activeExportJob.status === "failed" && onRetryExport && (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-rose-500/40 bg-rose-500/10 p-4">
          <p className="text-xs text-rose-200">{activeExportJob.message}</p>
          <button
            onClick={() => onRetryExport(activeExportJob.job_id)}
            className="flex min-h-[40px] items-center gap-1.5 rounded-xl bg-rose-500 px-3.5 py-1.5 text-xs font-semibold text-white"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Retry Export
          </button>
        </div>
      )}

      {exportsList.length === 0 ? (
        <div className="rounded-2xl border border-zinc-800/70 bg-[#0c0e15] p-12 text-center">
          <Film className="mx-auto mb-3 h-8 w-8 text-zinc-600" />
          <p className="text-sm font-medium text-zinc-300">No exported videos yet</p>
          <p className="mt-1 text-xs text-zinc-500">
            Generate a Reel or Story sequence and click Export to render your final 1080p MP4.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
          {exportsList.map((exp) => (
            <div
              key={exp.id}
              className="flex flex-col overflow-hidden rounded-2xl border border-zinc-800/80 bg-[#0d1018]"
            >
              <video
                src={mediaUrl(exp.download_url)}
                controls
                playsInline
                preload="metadata"
                className="aspect-video w-full bg-black object-contain"
              />
              <div className="flex flex-1 flex-col justify-between p-4">
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded-md bg-amber-500/15 px-2 py-0.5 text-[10px] font-semibold uppercase text-amber-300">
                      {exp.export_format.replaceAll("_", " ")}
                    </span>
                    <span className="text-xs text-zinc-400">
                      {exp.width}×{exp.height} • {exp.duration.toFixed(1)}s
                    </span>
                  </div>
                  <p className="mt-2 truncate text-sm font-medium text-white">{exp.filename}</p>
                  <p className="text-xs text-zinc-500">Size: {formatSize(exp.file_size)}</p>
                </div>

                <div className="mt-4 space-y-2">
                  <a
                    href={mediaUrl(exp.download_url)}
                    download={exp.filename}
                    className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 px-4 py-2 text-xs font-semibold text-zinc-950 transition hover:brightness-110"
                  >
                    <Download className="h-4 w-4" />
                    Download MP4
                  </a>

                  {exp.slide_urls.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {exp.slide_urls.map((sUrl, i) => (
                        <a
                          key={sUrl}
                          href={mediaUrl(sUrl)}
                          download={`story_slide_${i + 1}.mp4`}
                          className="rounded-lg border border-zinc-700 bg-zinc-900 px-2.5 py-1 text-[11px] text-zinc-300 hover:bg-zinc-800"
                        >
                          Slide {i + 1}
                        </a>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
