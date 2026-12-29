# Architecture & Repository Audit

## 1. Repository Audit

| Item | `imkpraveen/tripmotion-ai` | `imkpraveen/tripmotion-ai-vercel` |
| --- | --- | --- |
| **Visibility / Access** | Public (`https://github.com/imkpraveen/tripmotion-ai`) | Private (returned HTTP 403/404 to scoped integration token & unauthenticated API) |
| **Contents** | Complete monorepo: `frontend/` (Next.js 15 PWA), `backend/` (FastAPI, FFmpeg, OpenCV, PySceneDetect), CI, Docker, Docs | Separate/private deployment repo |
| **Deployments Recorded** | `[]` (not yet connected to Vercel) | Connected to Vercel project `tripmotion-ai-vercel` |
| **Source of Truth** | **YES — Primary Source of Truth** | Secondary / Drift risk |

### Source-of-Truth Decision
**`imkpraveen/tripmotion-ai` is the single source of truth.** Maintaining a separate `tripmotion-ai-vercel` repository causes synchronization drift and outdated builds.

**Recommended Workflow:** Connect the existing Vercel project (`tripmotion-ai-vercel`) directly to `imkpraveen/tripmotion-ai` with **Root Directory = `frontend`** and **Production Branch = `main`**, instead of duplicating code into `tripmotion-ai-vercel`.

---

## 2. Root Cause of Existing Vercel 404 Error

Probing `https://tripmotion-ai-vercel.vercel.app` showed Vercel's edge is active (`server: Vercel`, `x-vercel-mitigated: challenge`), meaning the project exists on Vercel, while returning `404 NOT_FOUND` to browsers when:
1. **Root Directory is `.` instead of `frontend`:** Because `imkpraveen/tripmotion-ai` is a monorepo (`frontend/` + `backend/`), Vercel looks for `package.json` at the repo root if Root Directory is unset, finds no Next.js app, and serves `404`.
2. **Or `tripmotion-ai-vercel` lacks the `frontend/` Next.js App Router files** (`frontend/src/app/page.tsx`) or is out of sync with `tripmotion-ai`.

**Fix:** In Vercel Project Settings (`tripmotion-ai-vercel` → Settings → General & Git):
- Connect Git Repository: `imkpraveen/tripmotion-ai`
- Root Directory: `frontend`
- Framework Preset: `Next.js`
- Production Branch: `main`
- Environment Variable: `NEXT_PUBLIC_API_URL` = your deployed backend HTTPS URL

---

## 3. Backend Compatibility Audit

- **Runtime:** Python 3.12 + FastAPI + Uvicorn
- **Native Binary Dependencies:** `ffmpeg` (with `libx264`, `aac`, `vidstabdetect`, `vidstabtransform`, `deshake`), `libgl1`, `libglib2.0-0`, `fonts-dejavu-core`
- **Python Libraries:** `opencv-python-headless`, `scenedetect`, `pillow`, `pillow-heif`, `numpy`
- **Why Vercel Serverless Cannot Run the Backend:** OpenCV + FFmpeg exceed Vercel's 250 MB serverless function bundle limit, 4.5 MB request body limit, and 10–60s execution timeout.
- **Multi-Platform Docker Support:** `backend/Dockerfile` binds `0.0.0.0:${PORT:-8000}` so it runs identically on Hugging Face Spaces (`7860`), Render Free (`8000` / `$PORT`), and local Docker.
