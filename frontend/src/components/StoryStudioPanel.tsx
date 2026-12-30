"use client";

import { useEffect, useState } from "react";
import { Download, Layers, RefreshCw, Sparkles } from "lucide-react";
import { api, mediaUrl } from "@/lib/api";
import type { CaptionStyle, ExportFormat, MusicTrack, Project, StorySlide } from "@/types";

interface Props {
  project: Project;
  onProjectUpdated: () => Promise<void>;
  onExportStory: (storyId: string, format: ExportFormat) => Promise<void>;
}

export function StoryStudioPanel({ project, onProjectUpdated, onExportStory }: Props) {
  const [captionStyle, setCaptionStyle] = useState<CaptionStyle>("aesthetic");
  const [theme, setTheme] = useState<string>("cinematic_dark");
  const [maxSlides, setMaxSlides] = useState(6);
  const [tracks, setTracks] = useState<MusicTrack[]>([]);
  const [selectedTrackId, setSelectedTrackId] = useState<string>("quiet_coast");
  const [musicVolume, setMusicVolume] = useState<number>(0.65);
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);

  const activeStory = project.stories[0];
  const [slides, setSlides] = useState<StorySlide[]>(activeStory?.slides || []);

  useEffect(() => {
    api.listMusicTracks(project.id).then((list) => {
      setTracks(list);
    });
  }, [project.id]);

  async function handleGenerate() {
    setGenerating(true);
    try {
      const seq = await api.generateStory(project.id, {
        caption_style: captionStyle,
        theme,
        max_slides: maxSlides,
        music_track_id: selectedTrackId || undefined,
      });
      setSlides(seq.slides);
      await onProjectUpdated();
    } finally {
      setGenerating(false);
    }
  }

  async function handleSaveSlides() {
    if (!activeStory) return;
    setSaving(true);
    try {
      const chosenTrack = tracks.find((t) => t.id === selectedTrackId);
      const updated = await api.updateStory(project.id, activeStory.id, {
        theme,
        slides,
        music: {
          ...activeStory.music,
          track_id: selectedTrackId || null,
          track_name: chosenTrack?.name || activeStory.music.track_name,
          track_url: chosenTrack?.url || activeStory.music.track_url,
          volume: musicVolume,
        },
      });
      setSlides(updated.slides);
      await onProjectUpdated();
    } finally {
      setSaving(false);
    }
  }

  const displaySlides = slides.length > 0 ? slides : activeStory?.slides || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-zinc-800/80 bg-[#0d1018] p-5">
        <div>
          <h3 className="text-lg font-semibold text-white">Instagram Story Studio (9:16)</h3>
          <p className="text-xs text-zinc-400">
            Creates a coherent multi-slide travel story sequence with background music, editable headlines, and captions.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <select
            value={theme}
            onChange={(e) => setTheme(e.target.value)}
            className="rounded-xl border border-zinc-800 bg-zinc-900 px-3 py-2 text-xs text-white outline-none"
          >
            <option value="cinematic_dark">Cinematic Dark Theme</option>
            <option value="warm_editorial">Warm Editorial Theme</option>
            <option value="minimal_mono">Minimal Mono Theme</option>
            <option value="vibrant_pop">Vibrant Pop Theme</option>
          </select>

          <select
            value={captionStyle}
            onChange={(e) => setCaptionStyle(e.target.value as CaptionStyle)}
            className="rounded-xl border border-zinc-800 bg-zinc-900 px-3 py-2 text-xs text-white outline-none"
          >
            <option value="aesthetic">Aesthetic Tone</option>
            <option value="emotional">Emotional Tone</option>
            <option value="cinematic">Cinematic Tone</option>
            <option value="minimal">Minimal Tone</option>
            <option value="travel_influencer">Travel Influencer</option>
          </select>

          <select
            value={selectedTrackId}
            onChange={(e) => setSelectedTrackId(e.target.value)}
            className="rounded-xl border border-zinc-800 bg-zinc-900 px-3 py-2 text-xs text-white outline-none"
          >
            {tracks.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </select>

          <select
            value={maxSlides}
            onChange={(e) => setMaxSlides(Number(e.target.value))}
            className="rounded-xl border border-zinc-800 bg-zinc-900 px-3 py-2 text-xs text-white outline-none"
          >
            <option value={4}>4 Slides</option>
            <option value={6}>6 Slides</option>
            <option value={8}>8 Slides</option>
          </select>

          <button
            onClick={handleGenerate}
            disabled={generating || project.media_items.length === 0}
            className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 px-4 py-2 text-xs font-semibold text-zinc-950 transition hover:brightness-110 disabled:opacity-40"
          >
            <Sparkles className="h-4 w-4" />
            {generating ? "Generating Stories..." : "Generate Story Sequence"}
          </button>
        </div>
      </div>

      {activeStory && displaySlides.length > 0 ? (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm font-medium text-zinc-300">
              {activeStory.title} ({displaySlides.length} slides)
            </p>
            <div className="flex flex-wrap items-center gap-3">
              <label className="flex items-center gap-2 text-xs text-zinc-400">
                Music Vol: {Math.round(musicVolume * 100)}%
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.05}
                  value={musicVolume}
                  onChange={(e) => setMusicVolume(Number(e.target.value))}
                  className="w-20 accent-amber-500"
                />
              </label>
              <button
                onClick={handleSaveSlides}
                disabled={saving}
                className="flex items-center gap-1.5 rounded-xl border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-medium text-zinc-200 hover:bg-zinc-800 disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${saving ? "animate-spin" : ""}`} />
                {saving ? "Re-rendering..." : "Save & Re-render Slides"}
              </button>
              <button
                onClick={() => onExportStory(activeStory.id, "story_9_16_slides")}
                className="flex items-center gap-1.5 rounded-xl bg-indigo-500 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-400"
              >
                <Download className="h-3.5 w-3.5" />
                Export 1080p Slides + Combined
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {displaySlides.map((slide, idx) => (
              <div
                key={slide.slide_id}
                className="flex flex-col overflow-hidden rounded-2xl border border-zinc-800/80 bg-[#0d1018]"
              >
                <div className="border-b border-zinc-800/70 px-3.5 py-2 flex items-center justify-between">
                  <span className="text-[11px] font-semibold text-amber-400">
                    Slide {slide.order} • {slide.template_type}
                  </span>
                  <span className="text-[10px] text-zinc-500">{slide.duration}s</span>
                </div>

                <div className="relative aspect-[9/16] bg-black">
                  {slide.rendered_url ? (
                    <video
                      key={slide.rendered_url}
                      src={mediaUrl(slide.rendered_url)}
                      controls
                      playsInline
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <img
                      src={mediaUrl(slide.thumbnail_url)}
                      alt={slide.headline}
                      className="h-full w-full object-cover"
                    />
                  )}
                </div>

                <div className="space-y-2 p-3">
                  <input
                    value={slide.headline}
                    onChange={(e) => {
                      const next = displaySlides.map((s, i) =>
                        i === idx ? { ...s, headline: e.target.value } : s
                      );
                      setSlides(next);
                    }}
                    placeholder="Headline"
                    className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 py-1.5 text-xs font-medium text-white"
                  />
                  <input
                    value={slide.caption}
                    onChange={(e) => {
                      const next = displaySlides.map((s, i) =>
                        i === idx ? { ...s, caption: e.target.value } : s
                      );
                      setSlides(next);
                    }}
                    placeholder="Caption"
                    className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 py-1.5 text-xs text-zinc-300"
                  />
                  <input
                    value={slide.location_label}
                    onChange={(e) => {
                      const next = displaySlides.map((s, i) =>
                        i === idx ? { ...s, location_label: e.target.value } : s
                      );
                      setSlides(next);
                    }}
                    placeholder="Location label"
                    className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 py-1.5 text-[11px] text-amber-300"
                  />
                </div>
              </div>
            ))}
          </div>
        </>
      ) : (
        <div className="rounded-2xl border border-zinc-800/70 bg-[#0c0e15] p-12 text-center">
          <Layers className="mx-auto mb-3 h-8 w-8 text-zinc-600" />
          <p className="text-sm font-medium text-zinc-300">No Instagram Stories generated yet</p>
          <p className="mt-1 text-xs text-zinc-500">
            Click &ldquo;Generate Story Sequence&rdquo; to create a cohesive 9:16 travel story.
          </p>
        </div>
      )}
    </div>
  );
}
