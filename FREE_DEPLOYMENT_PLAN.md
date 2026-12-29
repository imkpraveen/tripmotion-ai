# Free Deployment Plan (₹0 / Month — Zero Payment Details)

**Strict Constraint:** ₹0/month infrastructure cost, **no credit/debit card**, **no $1 authorization holds**, **no paid trials**.

## Verified Provider Eligibility Audit (December 2026)

| Provider | ₹0/mo? | Truly No Card? | Docker + FFmpeg + FastAPI? | RAM / Disk | Sleep / Limits | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| **Vercel Hobby** (Frontend) | **Yes** | **Yes** | Next.js / Static only | 250 MB serverless cap | Always-on CDN | **Selected for Frontend** |
| **Render Free** | Yes | **No** (Prompts for card + $1 auth hold) | Yes | 512 MB RAM, ephemeral | Sleeps after 15m | **Stopped / Disqualified (Card requested)** |
| **Hugging Face Docker Spaces** | **No** | N/A | Requires PRO ($9/mo) | Free = Static HTML / ZeroGPU Gradio only | Discontinued free Docker SDK | **Disqualified** |
| **Koyeb / Fly.io / Northflank / Oracle** | Trial/Free | **No** (Card required) | Yes | Varies | Card required | **Disqualified** |
| **Zeabur Free** | **Yes** | **Yes** (GitHub/Email) | **Yes** (`backend/Dockerfile`) | Ephemeral disk, limited RAM | Auto-sleeps when idle | **Optional cloud-only fallback (720p / short clips)** |
| **SnapDeploy Free** | Yes | Yes | Blocked | N/A | Rejected deployment under Acceptable Use Policy | **Disqualified (AUP block)** |
| **Personal PC + Cloudflare Quick Tunnel** | **Yes** | **Yes** (No card, no account needed for Quick Tunnel) | **Yes** (Full local CPU/GPU) | Full local RAM & **persistent disk** | PC must be on during editing | **Best & Only Full-Power ₹0 Option** |

---

## Explicit Architectural Verdict

**A permanent, 24/7 cloud backend with persistent video storage and enough RAM for unrestricted 1080p FFmpeg + OpenCV processing is impossible at ₹0/month without payment details.**

### Recommended Solution: Vercel Hobby + Personal PC + Cloudflare Quick Tunnel (₹0/mo, Zero Card)
1. **Frontend:** Host `frontend/` on **Vercel Hobby** (`tripmotion-ai-vercel` connected to `imkpraveen/tripmotion-ai`, Root Directory = `frontend`, Build Command = `npm run build`, Install Command = `npm ci`).
2. **Backend:** Run [`scripts/start-local-studio.sh`](file:///home/antigravity/imkpraveen/tripmotion-ai/scripts/start-local-studio.sh) (macOS/Linux) or [`scripts/start-local-studio.ps1`](file:///home/antigravity/imkpraveen/tripmotion-ai/scripts/start-local-studio.ps1) (Windows) on your personal computer.
   - Starts FastAPI + FFmpeg + OpenCV on port `8000` with `TRIPMOTION_ACCESS_TOKEN`.
   - Opens an HTTPS `cloudflared tunnel --url http://localhost:8000` URL with **no credit card and no Cloudflare account required**.
3. **Trade-off:** Your computer must be powered on while you edit from Android; in exchange, you get **100% of TripMotion AI's features** (1080×1920 `vidstab`, `xfade`, 500 MB uploads, permanent storage) at **strictly ₹0/month**.

### Optional Cloud-Only Fallback (PC Off, Zero Card): Zeabur Free
- Accepts `backend/Dockerfile` without a credit card, but has **ephemeral disk** (uploaded/exported videos vanish on sleep/restart), **auto-sleep**, and **tight RAM/hour quotas** — suitable only for quick 720p/short-clip experiments where you download the MP4 immediately.

