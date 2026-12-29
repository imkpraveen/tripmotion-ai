# Free Deployment Plan (₹0 / Month — Verified Eligibility)

**Strict Constraint:** ₹0/month infrastructure cost, no credit card, no paid trials.

## Provider Eligibility Audit (Verified)

| Provider | ₹0/mo? | No Credit Card? | Docker + FFmpeg? | RAM / Disk | Sleep / Limits | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| **Vercel Hobby** (Frontend) | **Yes** | **Yes** | Static/Next.js only | 250 MB serverless cap | Always-on CDN | **Selected for Frontend** |
| **Hugging Face Docker Spaces** | **No** | N/A | Requires PRO ($9/mo) | Free tier is Static HTML / ZeroGPU Gradio only | Discontinued free Docker SDK (July 2026) | **Disqualified** |
| **Render Free Web Service** | **Yes** | **Yes** | **Yes** (`render.yaml`) | **512 MB RAM**, 0.1 CPU, **ephemeral disk** | Sleeps after 15m inactivity; 750 hrs/mo | **Viable Cloud Option (720p/short clips)** |
| **Koyeb Free** | Yes | **No** (Card required) | Yes | 512 MB RAM, 2 GB SSD, ephemeral | Scales to zero after 1h | **Disqualified (Card required)** |
| **Oracle Cloud Always Free** | Yes | **No** (Card required) | Yes (24 GB ARM VM) | 24 GB RAM, 200 GB persistent block | Capacity limits on free tier | **Disqualified (Card required)** |
| **Personal PC + Cloudflare Tunnel** | **Yes** | **Yes** | **Yes** (Full CPU/GPU) | Full local RAM & persistent disk | PC must be on during editing | **Best Full-Power ₹0 Option** |

---

## Explicit Architectural Verdict

**No permanently available, 24/7 cloud backend with persistent video storage and sufficient RAM for unrestricted 1080p FFmpeg `vidstab` processing exists at ₹0/month without a credit card.**

### Two Viable ₹0/Month Deployment Modes

#### Mode 1: Cloud-Only (No PC Needed) — Vercel Hobby + Render Free (`render.yaml`)
- **Frontend:** `tripmotion-ai-vercel` on Vercel Hobby (`frontend/`).
- **Backend:** Render Free Web Service using `render.yaml` (`backend/Dockerfile`).
- **What works:** Android access anytime without your PC on; project creation, photo analysis, story generation, short/720p clip processing, and MP4 downloads.
- **What is constrained:** 512 MB RAM (1080p 2-pass `vidstab` on large videos may OOM), 15-minute sleep cold starts (~50s), and ephemeral disk (files are lost on sleep/redeploy).

#### Mode 2: Full-Power Zero-Cost — Vercel Hobby + Personal PC + Cloudflare Tunnel
- **Frontend:** `tripmotion-ai-vercel` on Vercel Hobby.
- **Backend:** `scripts/start-local-studio.sh` (or `.ps1`) on your computer.
- **What works:** Everything — full 1080×1920 `vidstab`, `xfade` transitions, 500 MB uploads, and permanent local storage — at ₹0/month, whenever your PC is running.

---

## Splitting API vs. Video Processing Evaluation
Splitting the backend into a lightweight API (e.g., Vercel/Render) + on-demand worker (e.g., GitHub Actions) **does not solve** the ₹0/month cloud limitation because:
1. GitHub Actions cannot serve synchronous `/media/*` streams and using it as an app compute backend violates its Acceptable Use Policy.
2. Any split worker still requires **persistent shared object storage** (>50 MB video files) to pass inputs/outputs, and free object stores (Cloudflare R2, Backblaze B2) require a payment card on file.
