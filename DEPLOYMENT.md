# Deployment Guide (Mobile Access + Zero-Cost & Cloud Options)

TripMotion AI is designed as a **mobile-first Progressive Web App (PWA)** backed by a **Python + FFmpeg processing server**.

---

## Option A: Zero-Cost Setup (Vercel Frontend + Your Computer for FFmpeg) — Recommended to Start

Because FFmpeg video stabilization and 1080p rendering are CPU-intensive and require persistent media storage, running the backend on your own computer while hosting the frontend on **Vercel (Free Hobby tier)** gives you:
- **$0/month** operating cost
- Fast multi-core local FFmpeg processing
- Full persistent local disk storage (`backend/data/`)
- HTTPS access from your Android phone anywhere via **Cloudflare Tunnel** (`cloudflared`)

### Steps
1. **Deploy Frontend to Vercel**:
   - Import `imkpraveen/tripmotion-ai` on [vercel.com](https://vercel.com), set **Root Directory** to `frontend`.
   - Set Environment Variable `NEXT_PUBLIC_API_URL` to your tunnel URL (step 2).
2. **Expose Local Backend Securely over HTTPS**:
   ```bash
   # Terminal 1: Start local backend
   cd backend
   uvicorn app.main:app --host 0.0.0.0 --port 8000

   # Terminal 2: Start free Cloudflare Quick Tunnel
   cloudflared tunnel --url http://localhost:8000
   ```
   Copy the generated `https://*.trycloudflare.com` URL into Vercel's `NEXT_PUBLIC_API_URL` and redeploy.

---

## Option B: Cloud-Hosted Backend (Render + Vercel)

1. **Backend on Render**:
   - Connect `imkpraveen/tripmotion-ai` on [render.com](https://render.com) using `render.yaml` (Docker runtime with FFmpeg preinstalled).
   - Set `TRIPMOTION_CORS_ORIGINS` to your Vercel URL (e.g. `["https://tripmotion-ai.vercel.app"]`).
   - Health check endpoint: `/api/health`.
2. **Frontend on Vercel**:
   - Set `NEXT_PUBLIC_API_URL` to your Render service URL (`https://tripmotion-ai-backend.onrender.com`).

### Honest Cost & Free-Tier Limitations

| Component | Free Tier | Paid / Production Tier | Notes |
| --- | --- | --- | --- |
| **Frontend (Vercel)** | **$0/mo** (Hobby) | $20/mo (Pro) | Full HTTPS, PWA headers, global CDN |
| **Backend (Render)** | **$0/mo** (512 MB RAM, sleeps after 15m, **ephemeral disk**) | **$7/mo** (Starter) to **$25/mo** (Standard 2GB RAM) | **Warning:** Free tier wipes uploaded media on restart & may OOM on 1080p `vidstab` |
| **Persistent Media Storage** | Local PC disk (**$0/mo**) | **Cloudflare R2** (~$0.015/GB/mo, zero egress) or **AWS S3** | Swap `LocalFilesystemStorage` via `StorageBackend` |

---

## Installing on Android (Chrome PWA)

1. Open your hosted TripMotion AI HTTPS URL in **Android Chrome**.
2. Tap the **Install** banner at the bottom (or Chrome menu **⋮ → Add to Home screen / Install app**).
3. Launch **TripMotion AI** from your home screen in standalone full-screen mode.
4. Note: Private uploaded media (`/media/*`) and API responses (`/api/*`) are explicitly excluded from the Service Worker cache.
