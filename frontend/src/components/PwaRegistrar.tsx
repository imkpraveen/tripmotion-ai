"use client";

import { useEffect, useState } from "react";
import { Download, X } from "lucide-react";

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

export function PwaRegistrar() {
  const [installPrompt, setInstallPrompt] = useState<BeforeInstallPromptEvent | null>(null);
  const [dismissed, setDismissed] = useState(false);

  useEffect(() => {
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }

    const handler = (e: Event) => {
      e.preventDefault();
      setInstallPrompt(e as BeforeInstallPromptEvent);
    };
    window.addEventListener("beforeinstallprompt", handler);
    return () => window.removeEventListener("beforeinstallprompt", handler);
  }, []);

  if (!installPrompt || dismissed) return null;

  return (
    <div className="fixed bottom-20 left-3 right-3 z-40 flex items-center justify-between gap-3 rounded-2xl border border-amber-500/40 bg-[#10131e]/95 px-4 py-3 shadow-2xl backdrop-blur-md lg:bottom-5 lg:left-auto lg:right-5 lg:max-w-sm">
      <div className="min-w-0">
        <p className="text-xs font-semibold text-white">Install TripMotion AI</p>
        <p className="truncate text-[11px] text-zinc-400">Add to your Android home screen for full-screen studio access</p>
      </div>
      <div className="flex shrink-0 items-center gap-1.5">
        <button
          onClick={async () => {
            await installPrompt.prompt();
            await installPrompt.userChoice;
            setInstallPrompt(null);
          }}
          className="flex items-center gap-1 rounded-xl bg-amber-500 px-3 py-1.5 text-xs font-semibold text-zinc-950"
        >
          <Download className="h-3.5 w-3.5" />
          Install
        </button>
        <button
          onClick={() => setDismissed(true)}
          className="rounded-lg p-1 text-zinc-400 hover:text-white"
          aria-label="Dismiss install prompt"
        >
          <X className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}
