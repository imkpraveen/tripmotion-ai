"use client";

import { useRef, useState } from "react";
import { Film, FolderUp, Image as ImageIcon, Trash2, UploadCloud, Sparkles } from "lucide-react";
import { api, mediaUrl } from "@/lib/api";
import type { MediaItem } from "@/types";

interface Props {
  projectId: string;
  mediaItems: MediaItem[];
  onMediaChanged: () => Promise<void>;
  onRunAnalysis: () => Promise<void>;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function MediaUploadPanel({ projectId, mediaItems, onMediaChanged, onRunAnalysis }: Props) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const folderInputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errors, setErrors] = useState<Array<{ filename: string; error: string }>>([]);

  async function handleFiles(fileList: FileList | null) {
    if (!fileList || fileList.length === 0) return;
    const files = Array.from(fileList);
    setUploading(true);
    setProgress(0);
    setErrors([]);

    const largeThreshold = 5 * 1024 * 1024; // 5MB
    const largeFiles = files.filter((f) => f.size >= largeThreshold);
    const smallFiles = files.filter((f) => f.size < largeThreshold);
    let uploadedCount = 0;
    const errList: Array<{ filename: string; error: string }> = [];

    try {
      if (smallFiles.length > 0) {
        setStatusMsg(`Uploading ${smallFiles.length} file(s)...`);
        const res = await api.uploadMediaWithProgress(projectId, smallFiles, (pct) => {
          setProgress(largeFiles.length > 0 ? Math.round(pct * 0.5) : pct);
        });
        uploadedCount += res.uploaded.length;
        errList.push(...(res.errors || []));
      }

      for (let i = 0; i < largeFiles.length; i++) {
        const lf = largeFiles[i];
        setStatusMsg(`Resumable upload (${i + 1}/${largeFiles.length}): ${lf.name}...`);
        try {
          await api.uploadResumableFile(projectId, lf, (pct) => {
            setProgress(pct);
          });
          uploadedCount += 1;
        } catch (err) {
          errList.push({
            filename: lf.name,
            error: err instanceof Error ? err.message : "Resumable upload failed",
          });
        }
      }

      setErrors(errList);
      setStatusMsg(`Uploaded ${uploadedCount} file(s). Originals preserved safely.`);
      await onMediaChanged();
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  }

  async function handleDelete(mediaId: string) {
    await api.deleteMedia(projectId, mediaId);
    await onMediaChanged();
  }

  return (
    <div className="space-y-6">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          handleFiles(e.dataTransfer.files);
        }}
        className={`relative flex flex-col items-center justify-center rounded-2xl border-2 border-dashed p-6 sm:p-10 text-center transition ${
          dragging
            ? "border-amber-400 bg-amber-500/10"
            : "border-zinc-800 bg-[#0d1018]/80 hover:border-zinc-700"
        }`}
      >
        <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-amber-500/20 to-orange-500/10 text-amber-400 sm:h-14 sm:w-14">
          <UploadCloud className="h-6 w-6 sm:h-7 sm:w-7" />
        </div>
        <h3 className="text-base font-semibold text-white sm:text-lg">Upload Travel Photos & Videos</h3>
        <p className="mt-1 max-w-md text-xs text-zinc-400">
          Pick directly from your phone gallery or desktop. Large videos use resumable chunked uploads. Originals are never modified.
        </p>

        <div className="mt-5 flex w-full flex-col justify-center gap-2.5 sm:w-auto sm:flex-row sm:flex-wrap">
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={uploading}
            className="flex min-h-[44px] items-center justify-center gap-2 rounded-xl bg-amber-500 px-5 py-2.5 text-sm font-semibold text-zinc-950 transition hover:bg-amber-400 disabled:opacity-50"
          >
            <UploadCloud className="h-4 w-4" />
            Select from Gallery / Files
          </button>
          <button
            type="button"
            onClick={() => folderInputRef.current?.click()}
            disabled={uploading}
            className="hidden min-h-[44px] items-center justify-center gap-2 rounded-xl border border-zinc-700 bg-zinc-900 px-4 py-2.5 text-sm font-medium text-zinc-200 transition hover:bg-zinc-800 disabled:opacity-50 sm:flex"
          >
            <FolderUp className="h-4 w-4 text-amber-400" />
            Upload Trip Folder
          </button>
          {mediaItems.length > 0 && (
            <button
              type="button"
              onClick={onRunAnalysis}
              className="flex min-h-[44px] items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-indigo-500 to-violet-500 px-4 py-2.5 text-sm font-semibold text-white shadow-lg shadow-indigo-500/20 transition hover:brightness-110"
            >
              <Sparkles className="h-4 w-4" />
              Analyze Media with AI
            </button>
          )}
        </div>

        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept="image/*,video/*,.heic,.heif,.mkv"
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
        />
        <input
          ref={folderInputRef}
          type="file"
          multiple
          webkitdirectory=""
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
        />

        {uploading && (
          <div className="mt-6 w-full max-w-md">
            <div className="mb-1 flex justify-between text-xs text-zinc-300">
              <span>Uploading media...</span>
              <span>{progress}%</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-zinc-800">
              <div
                className="h-full bg-gradient-to-r from-amber-500 to-orange-500 transition-all"
                style={{ width: `${progress}%` }}
              />
            </div>
          </div>
        )}

        {statusMsg && !uploading && <p className="mt-4 text-xs text-emerald-400">{statusMsg}</p>}
        {errors.length > 0 && (
          <div className="mt-3 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-2 text-left text-xs text-rose-300">
            {errors.map((e, i) => (
              <div key={i}>
                {e.filename}: {e.error}
              </div>
            ))}
          </div>
        )}
      </div>

      {mediaItems.length === 0 ? (
        <div className="rounded-2xl border border-zinc-800/70 bg-[#0c0e15] p-12 text-center">
          <p className="text-sm font-medium text-zinc-300">No travel memories uploaded yet</p>
          <p className="mt-1 text-xs text-zinc-500">
            Upload your raw photos and handheld videos above to begin AI analysis.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
          {mediaItems.map((item) => (
            <div
              key={item.id}
              className="group relative overflow-hidden rounded-2xl border border-zinc-800/80 bg-[#0d1018] transition hover:border-zinc-700"
            >
              <div className="relative aspect-[4/5] w-full bg-zinc-900">
                {item.thumbnail_url ? (
                  <img
                    src={mediaUrl(item.thumbnail_url)}
                    alt={item.filename}
                    className="h-full w-full object-cover"
                  />
                ) : (
                  <div className="flex h-full w-full items-center justify-center text-zinc-600">
                    {item.media_type === "video" ? <Film className="h-8 w-8" /> : <ImageIcon className="h-8 w-8" />}
                  </div>
                )}

                <div className="absolute left-2 top-2 flex items-center gap-1 rounded-full bg-black/70 px-2 py-0.5 text-[10px] font-medium text-zinc-200 backdrop-blur">
                  {item.media_type === "video" ? <Film className="h-3 w-3 text-amber-400" /> : <ImageIcon className="h-3 w-3 text-sky-400" />}
                  {item.media_type === "video" && item.duration ? `${item.duration.toFixed(1)}s` : "Photo"}
                </div>

                {item.analyzed && (
                  <div className="absolute right-2 top-2 rounded-full bg-emerald-500/85 px-2 py-0.5 text-[10px] font-bold text-zinc-950">
                    {Math.round(
                      item.photo_analysis?.quality_score ?? item.video_analysis?.quality_score ?? 0
                    )}
                  </div>
                )}

                <button
                  onClick={() => handleDelete(item.id)}
                  title="Remove from project"
                  className="absolute bottom-2 right-2 rounded-lg bg-black/75 p-1.5 text-zinc-400 opacity-0 transition hover:text-rose-400 group-hover:opacity-100"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>

              <div className="p-2.5">
                <p className="truncate text-xs font-medium text-zinc-200">{item.filename}</p>
                <p className="mt-0.5 text-[11px] text-zinc-500">
                  {item.width}x{item.height} • {formatBytes(item.file_size)}
                </p>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
