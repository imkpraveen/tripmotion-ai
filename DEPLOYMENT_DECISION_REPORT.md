# TripMotion AI — Deployment Decision Report

## 1. Git Branch & Commit Verification

- **Repository:** `https://github.com/imkpraveen/tripmotion-ai` (`main`)
- **Actual Latest Commit:** `208fd91` (`docs(audit): add SnapDeploy AUP investigation report`)
- **Ancestry Verified (`git merge-base --is-ancestor`):**
  - `6355ce8`: **INCLUDED**
  - `a97507a`: **INCLUDED**
  - `288f43d`: **INCLUDED**
  - `4466e60`: **INCLUDED**

---

## 2. SnapDeploy AUP Rejection Summary

Although `backend/Dockerfile` built (`1.57 GB`) and passed all live `512 MB RAM / 0.25 vCPU` tests locally, SnapDeploy blocked the deployment under its automated Acceptable Use Policy (`snapdeploy.dev/terms`, likely `L1` script scanning matching `cloudflared tunnel` in `scripts/start-local-studio.*`, subdomain/metadata heuristics, or media-transcoding heuristics). **Do not redeploy on SnapDeploy** until `contact@snapdeploy.dev` clarifies the flag.

---

## 3. Priority 1: Deploy Next.js Frontend on Vercel First (Independent of Backend)

Deploy the PWA frontend immediately on **Vercel Hobby (₹0/mo, no credit card)** so Android responsiveness and PWA installation are live first:

1. Open [vercel.com/imkpraveen/tripmotion-ai-vercel](https://vercel.com/imkpraveen/tripmotion-ai-vercel) → **Settings → Git** → connect **`imkpraveen/tripmotion-ai`** (`main` branch).
2. **Settings → General → Root Directory** → set **`frontend`**.
3. Leave `NEXT_PUBLIC_API_URL` unset initially (or set it once your backend is running).
4. **Deployments → Redeploy**.
5. Verify `https://tripmotion-ai-vercel.vercel.app` loads cleanly on Android Chrome and installs as a PWA.

---

## 4. Verified No-Credit-Card Free Backend Comparison

| Provider | ₹0 & No Card? | Docker Verified? | RAM / Disk | Verdict |
| --- | --- | --- | --- | --- |
| **Personal PC + Cloudflare Quick Tunnel** | **Yes** (No card, no CF account needed) | **Yes** (Native or Docker) | Full local RAM & **persistent disk** | **Safest & Full-Power Path** |
| **Zeabur Free Plan** (`zeabur.com`) | **Yes** (GitHub/Email) | **Yes** (`ZBPACK_DOCKERFILE_PATH=backend/Dockerfile`) | Auto-sleeps, ephemeral disk | **Safest Cloud-Only Fallback** (720p / short clips) |
| **Back4App Containers Free** | Yes | Yes (`Dockerfile` + `EXPOSE`) | **256 MB RAM**, ephemeral | **Too small** for FFmpeg + OpenCV |
| **SnapDeploy Free** | Yes | Yes | 512 MB RAM | **Blocked by AUP** (awaiting support reply) |
| **Render / Koyeb / Fly.io / HF Docker / Oracle** | **No** | N/A | N/A | **Disqualified** (require card, $1 hold, or $9/mo PRO) |

---

## 5. Safest Free Backend Path

1. **Primary (100% Reliable, Full 1080p, Zero AUP/RAM Risk):** Run `scripts/start-local-studio.sh` (macOS/Linux) or `scripts/start-local-studio.ps1` (Windows) on your computer + Cloudflare Quick Tunnel, then paste the `https://*.trycloudflare.com` URL into Vercel's `NEXT_PUBLIC_API_URL` and redeploy.
2. **Cloud-Only Fallback (PC Off, Zero Card):** Deploy `imkpraveen/tripmotion-ai` on **Zeabur Free Plan** with environment variable `ZBPACK_DOCKERFILE_PATH=backend/Dockerfile`, `TRIPMOTION_ACCESS_TOKEN=<your-passcode>`, and `TRIPMOTION_CORS_ORIGINS=["https://tripmotion-ai-vercel.vercel.app"]`, then set `NEXT_PUBLIC_API_URL` in Vercel to the Zeabur HTTPS domain (keeping exports at 720p and downloading MP4s immediately).
