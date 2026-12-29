"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { MapPin, Sparkles, X } from "lucide-react";
import type { CaptionStyle, EditingStyle } from "@/types";

interface Props {
  open: boolean;
  onClose: () => void;
  onCreate: (payload: {
    name: string;
    locations: string[];
    travel_dates: string;
    description: string;
    default_style: EditingStyle;
    default_caption_style: CaptionStyle;
  }) => Promise<void>;
}

export function CreateProjectModal({ open, onClose, onCreate }: Props) {
  const [name, setName] = useState("");
  const [locationsText, setLocationsText] = useState("");
  const [travelDates, setTravelDates] = useState("");
  const [description, setDescription] = useState("");
  const [defaultStyle, setDefaultStyle] = useState<EditingStyle>("cinematic_travel");
  const [defaultCaptionStyle, setDefaultCaptionStyle] = useState<CaptionStyle>("cinematic");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;
    setSubmitting(true);
    try {
      const locations = locationsText
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      await onCreate({
        name: name.trim(),
        locations,
        travel_dates: travelDates.trim(),
        description: description.trim(),
        default_style: defaultStyle,
        default_caption_style: defaultCaptionStyle,
      });
      setName("");
      setLocationsText("");
      setTravelDates("");
      setDescription("");
      onClose();
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-md"
        >
          <motion.div
            initial={{ scale: 0.96, opacity: 0, y: 12 }}
            animate={{ scale: 1, opacity: 1, y: 0 }}
            exit={{ scale: 0.96, opacity: 0, y: 12 }}
            className="w-full max-w-lg rounded-2xl border border-zinc-800/80 bg-[#0e1018] p-6 shadow-2xl"
          >
            <div className="mb-5 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-500/15 text-amber-400">
                  <Sparkles className="h-5 w-5" />
                </div>
                <div>
                  <h2 className="text-lg font-semibold text-white">Create Travel Project</h2>
                  <p className="text-xs text-zinc-400">Organize your trip media for AI editing</p>
                </div>
              </div>
              <button
                onClick={onClose}
                className="rounded-lg p-1.5 text-zinc-400 transition hover:bg-zinc-800 hover:text-white"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="mb-1.5 block text-xs font-medium text-zinc-300">Trip Name *</label>
                <input
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Kerala Solo Trip"
                  className="w-full rounded-xl border border-zinc-800 bg-zinc-900/70 px-3.5 py-2.5 text-sm text-white placeholder-zinc-500 outline-none focus:border-amber-500/60"
                />
              </div>

              <div>
                <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium text-zinc-300">
                  <MapPin className="h-3.5 w-3.5 text-amber-400" />
                  Locations (comma-separated)
                </label>
                <input
                  value={locationsText}
                  onChange={(e) => setLocationsText(e.target.value)}
                  placeholder="Fort Kochi, Munnar, Alleppey, Waterfalls"
                  className="w-full rounded-xl border border-zinc-800 bg-zinc-900/70 px-3.5 py-2.5 text-sm text-white placeholder-zinc-500 outline-none focus:border-amber-500/60"
                />
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1.5 block text-xs font-medium text-zinc-300">Travel Dates</label>
                  <input
                    value={travelDates}
                    onChange={(e) => setTravelDates(e.target.value)}
                    placeholder="Dec 2026"
                    className="w-full rounded-xl border border-zinc-800 bg-zinc-900/70 px-3.5 py-2.5 text-sm text-white placeholder-zinc-500 outline-none focus:border-amber-500/60"
                  />
                </div>
                <div>
                  <label className="mb-1.5 block text-xs font-medium text-zinc-300">Default Editing Style</label>
                  <select
                    value={defaultStyle}
                    onChange={(e) => setDefaultStyle(e.target.value as EditingStyle)}
                    className="w-full rounded-xl border border-zinc-800 bg-zinc-900/70 px-3 py-2.5 text-sm text-white outline-none focus:border-amber-500/60"
                  >
                    <option value="cinematic_travel">Cinematic Travel</option>
                    <option value="instagram_trending">Instagram Trending</option>
                    <option value="emotional_memories">Emotional Memories</option>
                    <option value="adventure_style">Adventure Style</option>
                    <option value="minimal_aesthetic">Minimal Aesthetic</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-zinc-300">Caption Tone</label>
                <select
                  value={defaultCaptionStyle}
                  onChange={(e) => setDefaultCaptionStyle(e.target.value as CaptionStyle)}
                  className="w-full rounded-xl border border-zinc-800 bg-zinc-900/70 px-3 py-2.5 text-sm text-white outline-none focus:border-amber-500/60"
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

              <div>
                <label className="mb-1.5 block text-xs font-medium text-zinc-300">Trip Description</label>
                <textarea
                  rows={2}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Highlights, mood, or moments you want to emphasize..."
                  className="w-full rounded-xl border border-zinc-800 bg-zinc-900/70 px-3.5 py-2 text-sm text-white placeholder-zinc-500 outline-none focus:border-amber-500/60"
                />
              </div>

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={onClose}
                  className="rounded-xl border border-zinc-800 px-4 py-2 text-sm text-zinc-300 hover:bg-zinc-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting || !name.trim()}
                  className="rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 px-5 py-2 text-sm font-semibold text-zinc-950 shadow-lg shadow-amber-500/20 transition hover:brightness-110 disabled:opacity-50"
                >
                  {submitting ? "Creating..." : "Create Project"}
                </button>
              </div>
            </form>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
