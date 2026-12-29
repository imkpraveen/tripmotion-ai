import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "TripMotion AI — Travel Reel & Story Studio",
  description:
    "AI-powered travel video editor transforming raw travel photos and shaky handheld clips into cinematic Instagram Reels and Stories.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-[#07080c] text-zinc-100 antialiased selection:bg-amber-500/30 selection:text-amber-200">
        {children}
      </body>
    </html>
  );
}
