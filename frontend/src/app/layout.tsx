import type { Metadata, Viewport } from "next";
import { PwaRegistrar } from "@/components/PwaRegistrar";
import "./globals.css";

export const metadata: Metadata = {
  title: "TripMotion AI — Travel Reel & Story Studio",
  description:
    "AI-powered travel video editor transforming raw travel photos and shaky handheld clips into cinematic Instagram Reels and Stories.",
  manifest: "/manifest.webmanifest",
  appleWebApp: {
    capable: true,
    statusBarStyle: "black-translucent",
    title: "TripMotion AI",
  },
  icons: {
    icon: "/icons/icon-192.png",
    apple: "/icons/apple-touch-icon.png",
  },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  maximumScale: 1,
  viewportFit: "cover",
  themeColor: "#07080c",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-[#07080c] text-zinc-100 antialiased selection:bg-amber-500/30 selection:text-amber-200">
        {children}
        <PwaRegistrar />
      </body>
    </html>
  );
}
