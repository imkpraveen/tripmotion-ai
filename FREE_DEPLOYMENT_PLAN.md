# Free Cloud Deployment Plan (₹0 / Month)

**Strict Constraint:** ₹0 monthly infrastructure cost, no credit card, no paid trials.

## Recommended Free Architecture

| Layer | Service | Monthly Cost | Credit Card Required? | Role |
| --- | --- | --- | --- | --- |
| **Frontend + PWA** | **Vercel Hobby** (existing `tripmotion-ai-vercel`) | **₹0 / mo** | No | Serves Next.js 15 PWA (`frontend/`), global HTTPS CDN |
| **Backend + FFmpeg** | **Hugging Face Spaces (Docker, CPU Basic)** *(Primary Cloud)* | **₹0 / mo** | No | Runs `backend/Dockerfile` with **16 GB RAM**, 2 vCPU, FFmpeg `vidstab` + OpenCV |
| **Backend Alternative** | **Render Free Web Service** *(Secondary Cloud)* | **₹0 / mo** | No | Runs `render.yaml` (512 MB RAM — limited to 720p/short clips; sleeps after 15m) |
| **Storage** | Ephemeral Container Disk + Automatic Cleanup (`storage_cleanup.py`) | **₹0 / mo** | No | Stores active projects with 1500 MB cap & 24h TTL pruning; users download MP4s to phone |

## Why Hugging Face Spaces (Free Docker Space) Beats Render Free for FFmpeg
- **16 GB RAM vs 512 MB RAM:** FFmpeg `vidstabtransform` + `xfade` at 1080×1920 easily exceeds 512 MB RAM on Render Free (causing OOM crashes), whereas Hugging Face Spaces Free CPU Basic provides **16 GB RAM** at **₹0/month** with no credit card.
- **48-hour sleep vs 15-minute sleep:** Stays warm much longer between mobile editing sessions.
- **Direct HTTPS endpoint:** Provides `https://<username>-tripmotion-ai.hf.space` ready for `NEXT_PUBLIC_API_URL` on Vercel.
