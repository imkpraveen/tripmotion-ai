# TripMotion AI

**An AI-Powered Travel Reel & Instagram Story Creator** built with Next.js, FastAPI, FFmpeg, OpenCV, and PySceneDetect.

TripMotion AI transforms raw travel photos and shaky handheld videos into cinematic Instagram Reels (9:16), Instagram Story sequences (9:16), and Landscape travel videos (16:9) — **100% locally with zero mandatory paid AI APIs or cloud subscriptions**.

## Key Features

- **Project & Media Management**: Multi-file drag-and-drop, entire folder upload (`webkitdirectory`), upload progress, thumbnail generation, and strict preservation of original files.
- **AI Media Intelligence Engine**:
  - Photo blur detection (Laplacian variance), exposure/contrast/vibrancy scoring, Haar cascade face detection, scene classification, and perceptual dHash near-duplicate detection.
  - Video scene detection (PySceneDetect), optical-flow camera shake estimation, motion blur detection, and best-moment segment selection.
  - Full user override support (force include / exclude any photo or clip).
- **Intelligent Video Stabilization Lab**:
  - Only stabilizes clips that need it (or when requested).
  - 2-pass FFmpeg `vidstabdetect` + `vidstabtransform` with `deshake` fallback, intensity presets (`low`, `medium`, `high`), and before/after video previews.
- **AI Travel Reel Studio**:
  - 5 creative editing styles: *Cinematic Travel*, *Instagram Trending*, *Emotional Memories*, *Adventure Style*, and *Minimal Aesthetic*.
  - One-click **3 Creative Variations** generator.
  - Beat-synchronized transitions, Ken Burns photo motion, color grading presets, and grounded AI travel captions.
- **Instagram Story Studio**:
  - Generates coherent 9:16 multi-slide travel story sequences across 8 travel templates with per-slide editing and MP4 rendering.
- **Manual Timeline Editor**:
  - Reorder clips, adjust durations, edit captions/locations, switch color grades & transitions, tune brightness/contrast/saturation, with Undo/Redo.
- **High-Quality Export Engine**:
  - Export 1080×1920 Reels, 1080×1920 Story slides + combined video, 1920×1080 Landscape MP4s, and 720p previews.

## Quick Start

See [SETUP.md](./SETUP.md) for detailed Windows, macOS, and Linux instructions.

```bash
# 1. Backend
cd backend
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# 2. Frontend (in a second terminal)
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000` in your browser.

## Documentation

- [SETUP.md](./SETUP.md) — Installation & FFmpeg setup (Windows / macOS / Linux / Docker)
- [ARCHITECTURE.md](./ARCHITECTURE.md) — System architecture, storage abstraction, and processing pipelines
- [FEATURES.md](./FEATURES.md) — Detailed feature & workflow guide
- [DEVELOPMENT.md](./DEVELOPMENT.md) — Testing, linting, CI, and API reference
