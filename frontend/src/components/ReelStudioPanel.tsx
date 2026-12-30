"use client";

import { useEffect, useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  Film,
  Layers,
  Music,
  Play,
  Redo2,
  RefreshCw,
  Sliders,
  Sparkles,
  Trash2,
  Type,
  Undo2,
  Upload,
} from "lucide-react";
import { api, mediaUrl, pollJobUntilDone } from "@/lib/api";
import type {
  CaptionStyle,
  ColorGradePreset,
  EditingStyle,
  ExportFormat,
  MusicTrack,
  Project,
  ReelFormat,
  ReelProject,
  TimelineClip,
  TransitionType,
} from "@/types";

interface Props {
  project: Project;
  onProjectUpdated: () => Promise<void>;
  onExportRequested: (reelId: string, format: ExportFormat) => Promise<void>;
}

export function ReelStudioPanel({ project, onProjectUpdated, onExportRequested }: Props) {
  const [style, setStyle] = useState<EditingStyle>(project.default_style || "cinematic_travel");
  const [aspectRatio, setAspectRatio] = useState<ReelFormat>("9:16");
  const [duration, setDuration] = useState(18);
  const [captionStyle, setCaptionStyle] = useState<CaptionStyle>(project.default_caption_style || "cinematic");
  const [autoStabilize, setAutoStabilize] = useState(true);
  const [beatSync, setBeatSync] = useState(true);

  const [tracks, setTracks] = useState<MusicTrack[]>([]);
  const [selectedTrackId, setSelectedTrackId] = useState<string>("golden_horizon");
  const [generating, setGenerating] = useState(false);
  const [jobMessage, setJobMessage] = useState<string | null>(null);

  const [activeReelId, setActiveReelId] = useState<string | null>(project.reels[0]?.id ?? null);
  const activeReel: ReelProject | undefined =
    project.reels.find((r) => r.id === activeReelId) || project.reels[0];

  // Manual Editor state + Undo/Redo stack
  const [clips, setClips] = useState<TimelineClip[]>(activeReel?.clips || []);
  const [history, setHistory] = useState<TimelineClip[][]>([]);
  const [future, setFuture] = useState<TimelineClip[][]>([]);
  const [selectedClipIdx, setSelectedClipIdx] = useState(0);
  const [igCaption, setIgCaption] = useState(activeReel?.captions?.instagram_caption || "");
  const [musicVolume, setMusicVolume] = useState(activeReel?.music.volume ?? 0.75);
  const [preserveOriginalAudio, setPreserveOriginalAudio] = useState(
    activeReel?.music.preserve_original_audio ?? true
  );
  const [originalAudioVolume, setOriginalAudioVolume] = useState(
    activeReel?.music.original_audio_volume ?? 0.35
  );
  const [duckMusic, setDuckMusic] = useState(activeReel?.music.duck_music ?? true);
  const [fadeIn, setFadeIn] = useState(activeReel?.music.fade_in ?? 1.0);
  const [fadeOut, setFadeOut] = useState(activeReel?.music.fade_out ?? 1.5);
  const [renderingPreview, setRenderingPreview] = useState(false);

  useEffect(() => {
    api.listMusicTracks(project.id).then((list) => {
      setTracks(list);
      if (list.length > 0 && !list.some((t) => t.id === selectedTrackId)) {
        setSelectedTrackId(list[0].id);
      }
    });
  }, [project.id, selectedTrackId]);

  useEffect(() => {
    if (activeReel) {
      setClips(activeReel.clips);
      setHistory([]);
      setFuture([]);
      setSelectedClipIdx(0);
      setIgCaption(activeReel.captions?.instagram_caption || "");
      setMusicVolume(activeReel.music.volume ?? 0.75);
      setPreserveOriginalAudio(activeReel.music.preserve_original_audio ?? true);
      setOriginalAudioVolume(activeReel.music.original_audio_volume ?? 0.35);
      setDuckMusic(activeReel.music.duck_music ?? true);
      setFadeIn(activeReel.music.fade_in ?? 1.0);
      setFadeOut(activeReel.music.fade_out ?? 1.5);
      if (activeReel.music.track_id) setSelectedTrackId(activeReel.music.track_id);
    }
  }, [activeReel?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  function commitClips(next: TimelineClip[]) {
    setHistory((h) => [...h.slice(-19), clips]);
    setFuture([]);
    setClips(next);
  }

  function undo() {
    if (history.length === 0) return;
    const prev = history[history.length - 1];
    setHistory((h) => h.slice(0, -1));
    setFuture((f) => [clips, ...f]);
    setClips(prev);
  }

  function redo() {
    if (future.length === 0) return;
    const next = future[0];
    setFuture((f) => f.slice(1));
    setHistory((h) => [...h, clips]);
    setClips(next);
  }

  async function handleGenerateReel() {
    setGenerating(true);
    setJobMessage("Starting AI Reel Engine...");
    try {
      const job = await api.generateReel(project.id, {
        style,
        aspect_ratio: aspectRatio,
        target_duration: duration,
        music_track_id: selectedTrackId,
        caption_style: captionStyle,
        auto_stabilize: autoStabilize,
        beat_sync: beatSync,
      });
      const finalJob = await pollJobUntilDone(job.job_id, (j) => {
        setJobMessage(`${j.message} (${Math.round(j.progress)}%)`);
      });
      if (finalJob.status === "completed" && finalJob.result && typeof finalJob.result === "object" && "id" in finalJob.result) {
        setActiveReelId((finalJob.result as ReelProject).id);
      }
      await onProjectUpdated();
      setJobMessage(finalJob.status === "completed" ? "Reel generated & preview ready!" : finalJob.message);
    } catch (err) {
      setJobMessage(err instanceof Error ? err.message : "Failed to generate reel");
    } finally {
      setGenerating(false);
    }
  }

  async function handleGenerateVariations() {
    setGenerating(true);
    setJobMessage("Generating 3 creative variations (Cinematic, Trending, Emotional)...");
    try {
      const job = await api.generateVariations(project.id, {
        aspect_ratio: aspectRatio,
        target_duration: duration,
        music_track_id: selectedTrackId,
      });
      const finalJob = await pollJobUntilDone(job.job_id, (j) => {
        setJobMessage(`${j.message} (${Math.round(j.progress)}%)`);
      });
      await onProjectUpdated();
      setJobMessage(finalJob.status === "completed" ? "All 3 creative variations ready!" : finalJob.message);
    } catch (err) {
      setJobMessage(err instanceof Error ? err.message : "Failed to generate variations");
    } finally {
      setGenerating(false);
    }
  }

  async function handleCustomAudioUpload(file: File | undefined) {
    if (!file) return;
    const track = await api.uploadCustomMusic(project.id, file);
    setTracks((prev) => [...prev, track]);
    setSelectedTrackId(track.id);
  }

  async function handleRegeneratePreview() {
    if (!activeReel) return;
    setRenderingPreview(true);
    try {
      const chosenTrack = tracks.find((t) => t.id === selectedTrackId);
      const updatedCaptions = activeReel.captions
        ? { ...activeReel.captions, instagram_caption: igCaption }
        : null;
      await api.updateReel(project.id, activeReel.id, {
        clips,
        music: {
          ...activeReel.music,
          track_id: selectedTrackId,
          track_name: chosenTrack?.name || activeReel.music.track_name,
          track_url: chosenTrack?.url || activeReel.music.track_url,
          volume: musicVolume,
          fade_in: fadeIn,
          fade_out: fadeOut,
          preserve_original_audio: preserveOriginalAudio,
          original_audio_volume: originalAudioVolume,
          duck_music: duckMusic,
        },
        captions: updatedCaptions,
      });
      await onProjectUpdated();
    } finally {
      setRenderingPreview(false);
    }
  }

  function updateClip(idx: number, patch: Partial<TimelineClip>) {
    const next = clips.map((c, i) => (i === idx ? { ...c, ...patch } : c));
    commitClips(next);
  }

  function moveClip(idx: number, dir: -1 | 1) {
    const target = idx + dir;
    if (target < 0 || target >= clips.length) return;
    const next = [...clips];
    const [item] = next.splice(idx, 1);
    next.splice(target, 0, item);
    commitClips(next);
    setSelectedClipIdx(target);
  }

  function removeClip(idx: number) {
    if (clips.length <= 1) return;
    const next = clips.filter((_, i) => i !== idx);
    commitClips(next);
    setSelectedClipIdx(Math.max(0, idx - 1));
  }

  const selectedClip = clips[selectedClipIdx];
  const selectedTrackObj = tracks.find((t) => t.id === selectedTrackId);

  return (
    <div className="space-y-6">
      {/* AI Reel Generator Controls */}
      <div className="rounded-2xl border border-zinc-800/80 bg-[#0d1018] p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-lg font-semibold text-white">AI Travel Reel Studio</h3>
            <p className="text-xs text-zinc-400">
              Select a creative direction — AI selects top scenes, stabilizes shaky clips, syncs beats, and grades color.
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5">
            <button
              onClick={handleGenerateVariations}
              disabled={generating || project.media_items.length === 0}
              className="flex items-center gap-2 rounded-xl border border-zinc-700 bg-zinc-900 px-4 py-2 text-xs font-semibold text-zinc-100 transition hover:bg-zinc-800 disabled:opacity-40"
            >
              <Layers className="h-4 w-4 text-amber-400" />
              Generate 3 Variations
            </button>
            <button
              onClick={handleGenerateReel}
              disabled={generating || project.media_items.length === 0}
              className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 px-5 py-2 text-xs font-semibold text-zinc-950 shadow-lg shadow-amber-500/20 transition hover:brightness-110 disabled:opacity-40"
            >
              <Sparkles className="h-4 w-4" />
              {generating ? "Generating..." : "Generate AI Reel"}
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label className="mb-1 block text-[11px] font-medium text-zinc-400">Editing Style</label>
            <select
              value={style}
              onChange={(e) => setStyle(e.target.value as EditingStyle)}
              className="w-full rounded-xl border border-zinc-800 bg-zinc-900 px-3 py-2 text-xs text-white outline-none"
            >
              <option value="cinematic_travel">Cinematic Travel</option>
              <option value="instagram_trending">Instagram Trending</option>
              <option value="emotional_memories">Emotional Memories</option>
              <option value="adventure_style">Adventure Style</option>
              <option value="minimal_aesthetic">Minimal Aesthetic</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-[11px] font-medium text-zinc-400">Format</label>
            <select
              value={aspectRatio}
              onChange={(e) => setAspectRatio(e.target.value as ReelFormat)}
              className="w-full rounded-xl border border-zinc-800 bg-zinc-900 px-3 py-2 text-xs text-white outline-none"
            >
              <option value="9:16">Instagram Reel (9:16)</option>
              <option value="16:9">Landscape Video (16:9)</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-[11px] font-medium text-zinc-400">
              Target Duration: {duration}s
            </label>
            <input
              type="range"
              min={8}
              max={60}
              value={duration}
              onChange={(e) => setDuration(Number(e.target.value))}
              className="mt-1.5 w-full accent-amber-500"
            />
            <div className="mt-1.5 flex gap-1.5">
              {[30, 45, 60].map((sec) => (
                <button
                  key={sec}
                  type="button"
                  onClick={() => setDuration(sec)}
                  className={`rounded-md px-2 py-0.5 text-[10px] font-medium transition ${
                    duration === sec
                      ? "bg-amber-500 text-zinc-950"
                      : "bg-zinc-800 text-zinc-300 hover:bg-zinc-700"
                  }`}
                >
                  {sec}s
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="mb-1 block text-[11px] font-medium text-zinc-400">Caption Tone</label>
            <select
              value={captionStyle}
              onChange={(e) => setCaptionStyle(e.target.value as CaptionStyle)}
              className="w-full rounded-xl border border-zinc-800 bg-zinc-900 px-3 py-2 text-xs text-white outline-none"
            >
              <option value="cinematic">Cinematic</option>
              <option value="aesthetic">Aesthetic</option>
              <option value="emotional">Emotional</option>
              <option value="minimal">Minimal</option>
              <option value="adventurous">Adventurous</option>
              <option value="travel_influencer">Travel Influencer</option>
              <option value="devotional">Devotional</option>
            </select>
          </div>

          <div className="flex flex-col justify-center gap-2">
            <label className="flex items-center gap-2 text-xs text-zinc-300">
              <input
                type="checkbox"
                checked={autoStabilize}
                onChange={(e) => setAutoStabilize(e.target.checked)}
                className="rounded accent-amber-500"
              />
              Auto-stabilize shaky clips
            </label>
            <label className="flex items-center gap-2 text-xs text-zinc-300">
              <input
                type="checkbox"
                checked={beatSync}
                onChange={(e) => setBeatSync(e.target.checked)}
                className="rounded accent-amber-500"
              />
              Beat-sync transitions
            </label>
          </div>
        </div>

        {/* Music Selector */}
        <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-zinc-800/80 pt-4">
          <div className="flex items-center gap-2 text-xs font-medium text-zinc-300">
            <Music className="h-4 w-4 text-amber-400" />
            Soundtrack:
          </div>
          <select
            value={selectedTrackId}
            onChange={(e) => setSelectedTrackId(e.target.value)}
            className="min-w-[230px] rounded-xl border border-zinc-800 bg-zinc-900 px-3 py-1.5 text-xs text-white outline-none"
          >
            {tracks.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name} ({t.bpm} BPM)
              </option>
            ))}
          </select>
          {selectedTrackObj && (
            <audio controls src={mediaUrl(selectedTrackObj.url)} className="h-8 max-w-[240px]" />
          )}
          <label className="flex cursor-pointer items-center gap-1.5 rounded-xl border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs text-zinc-200 hover:bg-zinc-800">
            <Upload className="h-3.5 w-3.5" />
            Upload Audio
            <input
              type="file"
              accept=".mp3,.wav,.m4a,.aac,.ogg"
              className="hidden"
              onChange={(e) => handleCustomAudioUpload(e.target.files?.[0])}
            />
          </label>
        </div>

        {jobMessage && (
          <div className="mt-3 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-2 text-xs text-amber-200">
            {jobMessage}
          </div>
        )}
      </div>

      {/* Generated Reels Switcher */}
      {project.reels.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          {project.reels.map((r) => (
            <button
              key={r.id}
              onClick={() => setActiveReelId(r.id)}
              className={`rounded-xl border px-3.5 py-2 text-xs font-medium transition ${
                activeReel?.id === r.id
                  ? "border-amber-500 bg-amber-500/15 text-amber-300"
                  : "border-zinc-800 bg-[#0d1018] text-zinc-400 hover:text-white"
              }`}
            >
              {r.name} ({r.target_duration.toFixed(1)}s)
            </button>
          ))}
        </div>
      )}

      {/* Preview + Manual Timeline Studio */}
      {activeReel ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Video Preview Column */}
          <div className="space-y-4 lg:col-span-4">
            <div className="rounded-2xl border border-zinc-800/80 bg-[#0d1018] p-4">
              <div className="mb-3 flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-xs font-semibold text-white">
                  <Play className="h-3.5 w-3.5 text-amber-400" />
                  Studio Preview
                </span>
                <span className="rounded-md bg-zinc-800 px-2 py-0.5 text-[10px] text-zinc-300">
                  {activeReel.aspect_ratio} • {activeReel.target_duration.toFixed(1)}s
                </span>
              </div>
              {activeReel.preview_url ? (
                <video
                  key={activeReel.preview_url}
                  src={mediaUrl(activeReel.preview_url)}
                  controls
                  className={`w-full rounded-xl bg-black ${
                    activeReel.aspect_ratio === "9:16" ? "aspect-[9/16] max-h-[520px] mx-auto" : "aspect-video"
                  }`}
                />
              ) : (
                <div className="flex aspect-[9/16] items-center justify-center rounded-xl bg-zinc-900 text-xs text-zinc-500">
                  No preview rendered yet
                </div>
              )}

              <div className="mt-4 grid grid-cols-2 gap-2">
                <button
                  onClick={() => onExportRequested(activeReel.id, "reel_9_16")}
                  className="rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 px-3 py-2 text-xs font-semibold text-zinc-950 transition hover:brightness-110"
                >
                  Export 1080p Reel
                </button>
                <button
                  onClick={() => onExportRequested(activeReel.id, "landscape_16_9")}
                  className="rounded-xl border border-zinc-700 bg-zinc-900 px-3 py-2 text-xs font-medium text-zinc-200 transition hover:bg-zinc-800"
                >
                  Export 16:9 HD
                </button>
              </div>
            </div>

            {/* Instagram Post Caption */}
            <div className="rounded-2xl border border-zinc-800/80 bg-[#0d1018] p-4">
              <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-white">
                <Type className="h-3.5 w-3.5 text-amber-400" />
                Instagram Post Caption & Hashtags
              </div>
              <textarea
                rows={5}
                value={igCaption}
                onChange={(e) => setIgCaption(e.target.value)}
                className="w-full rounded-xl border border-zinc-800 bg-zinc-900/70 p-2.5 text-xs text-zinc-200 outline-none focus:border-amber-500/50"
              />
            </div>
          </div>

          {/* Manual Timeline Editor Column */}
          <div className="space-y-4 lg:col-span-8">
            <div className="rounded-2xl border border-zinc-800/80 bg-[#0d1018] p-5">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Sliders className="h-4 w-4 text-amber-400" />
                  <h4 className="text-sm font-semibold text-white">Timeline Editor ({clips.length} clips)</h4>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={undo}
                    disabled={history.length === 0}
                    className="rounded-lg border border-zinc-800 p-1.5 text-zinc-300 hover:bg-zinc-800 disabled:opacity-30"
                    title="Undo"
                  >
                    <Undo2 className="h-3.5 w-3.5" />
                  </button>
                  <button
                    onClick={redo}
                    disabled={future.length === 0}
                    className="rounded-lg border border-zinc-800 p-1.5 text-zinc-300 hover:bg-zinc-800 disabled:opacity-30"
                    title="Redo"
                  >
                    <Redo2 className="h-3.5 w-3.5" />
                  </button>
                  <button
                    onClick={handleRegeneratePreview}
                    disabled={renderingPreview}
                    className="flex items-center gap-1.5 rounded-xl bg-indigo-500 px-3.5 py-1.5 text-xs font-semibold text-white transition hover:bg-indigo-400 disabled:opacity-50"
                  >
                    <RefreshCw className={`h-3.5 w-3.5 ${renderingPreview ? "animate-spin" : ""}`} />
                    {renderingPreview ? "Rendering..." : "Apply & Render Preview"}
                  </button>
                </div>
              </div>

              <div className="space-y-2 max-h-[270px] overflow-y-auto pr-1">
                {clips.map((c, idx) => (
                  <div
                    key={c.clip_id}
                    onClick={() => setSelectedClipIdx(idx)}
                    className={`flex cursor-pointer items-center justify-between gap-3 rounded-xl border p-2.5 transition ${
                      selectedClipIdx === idx
                        ? "border-amber-500/60 bg-amber-500/10"
                        : "border-zinc-800/80 bg-zinc-900/50 hover:border-zinc-700"
                    }`}
                  >
                    <div className="flex min-w-0 items-center gap-3">
                      <span className="w-5 text-center text-xs font-semibold text-zinc-500">{idx + 1}</span>
                      <img
                        src={mediaUrl(c.thumbnail_url)}
                        alt={c.filename}
                        className="h-11 w-11 shrink-0 rounded-lg object-cover bg-zinc-800"
                      />
                      <div className="min-w-0">
                        <p className="truncate text-xs font-medium text-white">{c.filename}</p>
                        <p className="truncate text-[11px] text-zinc-400">
                          {c.duration.toFixed(1)}s • {c.transition} • {c.caption || "No caption"}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
                      <button
                        onClick={() => moveClip(idx, -1)}
                        disabled={idx === 0}
                        className="rounded p-1 text-zinc-400 hover:bg-zinc-800 hover:text-white disabled:opacity-30"
                      >
                        <ArrowUp className="h-3.5 w-3.5" />
                      </button>
                      <button
                        onClick={() => moveClip(idx, 1)}
                        disabled={idx === clips.length - 1}
                        className="rounded p-1 text-zinc-400 hover:bg-zinc-800 hover:text-white disabled:opacity-30"
                      >
                        <ArrowDown className="h-3.5 w-3.5" />
                      </button>
                      <button
                        onClick={() => removeClip(idx)}
                        disabled={clips.length <= 1}
                        className="rounded p-1 text-zinc-400 hover:bg-zinc-800 hover:text-rose-400 disabled:opacity-30"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>

              {selectedClip && (
                <div className="mt-5 border-t border-zinc-800/80 pt-4">
                  <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                    <h5 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                      Clip #{selectedClipIdx + 1} Adjustments — {selectedClip.filename}
                    </h5>
                    <div className="flex items-center gap-2">
                      <select
                        value={selectedClip.media_id}
                        onChange={(e) => {
                          const m = project.media_items.find((x) => x.id === e.target.value);
                          if (!m) return;
                          updateClip(selectedClipIdx, {
                            media_id: m.id,
                            media_type: m.media_type,
                            filename: m.filename,
                            source_url: m.stabilization.stabilized_url || m.original_url,
                            thumbnail_url: m.thumbnail_url,
                          });
                        }}
                        className="rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 py-1 text-[11px] text-zinc-200"
                        title="Replace this clip with another uploaded file"
                      >
                        {project.media_items.map((m) => (
                          <option key={m.id} value={m.id}>
                            Replace: {m.filename}
                          </option>
                        ))}
                      </select>
                      <button
                        onClick={async () => {
                          if (!activeReel) return;
                          setRenderingPreview(true);
                          try {
                            await api.regenerateClip(project.id, activeReel.id, selectedClip.clip_id);
                            await onProjectUpdated();
                          } finally {
                            setRenderingPreview(false);
                          }
                        }}
                        disabled={renderingPreview}
                        className="flex items-center gap-1 rounded-lg border border-amber-500/40 bg-amber-500/10 px-2.5 py-1 text-[11px] font-medium text-amber-300 hover:bg-amber-500/20 disabled:opacity-40"
                      >
                        <Sparkles className="h-3 w-3" />
                        Regenerate Scene
                      </button>
                    </div>
                  </div>
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                    <div>
                      <label className="mb-1 block text-[11px] text-zinc-400">Caption Overlay</label>
                      <input
                        value={selectedClip.caption}
                        onChange={(e) => updateClip(selectedClipIdx, { caption: e.target.value })}
                        className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 py-1.5 text-xs text-white"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] text-zinc-400">Location Tag</label>
                      <input
                        value={selectedClip.location_label}
                        onChange={(e) => updateClip(selectedClipIdx, { location_label: e.target.value })}
                        className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 py-1.5 text-xs text-white"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] text-zinc-400">Duration (sec)</label>
                      <input
                        type="number"
                        step="0.2"
                        min="1"
                        max="10"
                        value={selectedClip.duration}
                        onChange={(e) =>
                          updateClip(selectedClipIdx, { duration: Math.max(1, Number(e.target.value)) })
                        }
                        className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 py-1.5 text-xs text-white"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] text-zinc-400">Color Grade</label>
                      <select
                        value={selectedClip.color_grade}
                        onChange={(e) =>
                          updateClip(selectedClipIdx, { color_grade: e.target.value as ColorGradePreset })
                        }
                        className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 py-1.5 text-xs text-white"
                      >
                        <option value="natural">Natural</option>
                        <option value="cinematic_teal_orange">Cinematic Teal & Orange</option>
                        <option value="warm_golden_hour">Warm Golden Hour</option>
                        <option value="moody_film">Moody Film</option>
                        <option value="vibrant_travel">Vibrant Travel</option>
                      </select>
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] text-zinc-400">Transition</label>
                      <select
                        value={selectedClip.transition}
                        onChange={(e) =>
                          updateClip(selectedClipIdx, { transition: e.target.value as TransitionType })
                        }
                        className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 py-1.5 text-xs text-white"
                      >
                        <option value="crossfade">Crossfade</option>
                        <option value="slide_left">Slide Left</option>
                        <option value="zoom_in">Zoom In</option>
                        <option value="dip_to_black">Dip to Black</option>
                        <option value="cut">Hard Cut</option>
                      </select>
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] text-zinc-400">
                        Music Volume: {Math.round(musicVolume * 100)}%
                      </label>
                      <input
                        type="range"
                        min={0}
                        max={1}
                        step={0.05}
                        value={musicVolume}
                        onChange={(e) => setMusicVolume(Number(e.target.value))}
                        className="mt-1.5 w-full accent-amber-500"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] text-zinc-400">
                        Original Video Audio: {Math.round(originalAudioVolume * 100)}%
                      </label>
                      <input
                        type="range"
                        min={0}
                        max={1}
                        step={0.05}
                        disabled={!preserveOriginalAudio}
                        value={originalAudioVolume}
                        onChange={(e) => setOriginalAudioVolume(Number(e.target.value))}
                        className="mt-1.5 w-full accent-amber-500 disabled:opacity-40"
                      />
                    </div>
                    <div className="flex flex-col justify-center gap-1.5 sm:col-span-2">
                      <label className="flex items-center gap-2 text-xs text-zinc-300">
                        <input
                          type="checkbox"
                          checked={preserveOriginalAudio}
                          onChange={(e) => setPreserveOriginalAudio(e.target.checked)}
                          className="rounded accent-amber-500"
                        />
                        Preserve original video audio
                      </label>
                      <label className="flex items-center gap-2 text-xs text-zinc-300">
                        <input
                          type="checkbox"
                          checked={duckMusic}
                          disabled={!preserveOriginalAudio}
                          onChange={(e) => setDuckMusic(e.target.checked)}
                          className="rounded accent-amber-500 disabled:opacity-40"
                        />
                        Duck background music when video audio plays
                      </label>
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] text-zinc-400">
                        Music Fade In: {fadeIn.toFixed(1)}s
                      </label>
                      <input
                        type="range"
                        min={0}
                        max={3}
                        step={0.2}
                        value={fadeIn}
                        onChange={(e) => setFadeIn(Number(e.target.value))}
                        className="mt-1.5 w-full accent-amber-500"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] text-zinc-400">
                        Music Fade Out: {fadeOut.toFixed(1)}s
                      </label>
                      <input
                        type="range"
                        min={0}
                        max={3}
                        step={0.2}
                        value={fadeOut}
                        onChange={(e) => setFadeOut(Number(e.target.value))}
                        className="mt-1.5 w-full accent-amber-500"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] text-zinc-400">
                        Brightness: {selectedClip.brightness.toFixed(2)}
                      </label>
                      <input
                        type="range"
                        min={-0.3}
                        max={0.3}
                        step={0.05}
                        value={selectedClip.brightness}
                        onChange={(e) => updateClip(selectedClipIdx, { brightness: Number(e.target.value) })}
                        className="w-full accent-amber-500"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] text-zinc-400">
                        Contrast: {selectedClip.contrast.toFixed(2)}
                      </label>
                      <input
                        type="range"
                        min={0.7}
                        max={1.5}
                        step={0.05}
                        value={selectedClip.contrast}
                        onChange={(e) => updateClip(selectedClipIdx, { contrast: Number(e.target.value) })}
                        className="w-full accent-amber-500"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] text-zinc-400">
                        Saturation: {selectedClip.saturation.toFixed(2)}
                      </label>
                      <input
                        type="range"
                        min={0.5}
                        max={1.8}
                        step={0.05}
                        value={selectedClip.saturation}
                        onChange={(e) => updateClip(selectedClipIdx, { saturation: Number(e.target.value) })}
                        className="w-full accent-amber-500"
                      />
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      ) : (
        <div className="rounded-2xl border border-zinc-800/70 bg-[#0c0e15] p-12 text-center">
          <Film className="mx-auto mb-3 h-8 w-8 text-zinc-600" />
          <p className="text-sm font-medium text-zinc-300">No reels generated yet for this trip</p>
          <p className="mt-1 text-xs text-zinc-500">
            Click &ldquo;Generate AI Reel&rdquo; or &ldquo;Generate 3 Variations&rdquo; above to create your travel reel.
          </p>
        </div>
      )}
    </div>
  );
}
