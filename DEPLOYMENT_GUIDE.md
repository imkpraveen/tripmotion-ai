# TripMotion AI — Zero-Cost Deployment Guide (₹0/Month, No Credit Card)

## Architecture
- **Frontend (PWA):** **Vercel Hobby** (`₹0/month`, no credit card) serving `frontend/`
- **Backend (FFmpeg + OpenCV):** **Your Personal Computer** + **Cloudflare Quick Tunnel** (`₹0/month`, no credit card, no Cloudflare account needed)
- **Cloud-Only Optional Fallback (PC Off):** **Zeabur Free Plan** (`zeabur.com`, no credit card, `ZBPACK_DOCKERFILE_PATH=backend/Dockerfile`, ephemeral disk & auto-sleep)

---

## Step 1: Deploy Frontend on Vercel Hobby (`tripmotion-ai-vercel`)

1. Open [vercel.com/imkpraveen/tripmotion-ai-vercel](https://vercel.com/imkpraveen/tripmotion-ai-vercel) → **Settings → Git**.
2. Connect **`imkpraveen/tripmotion-ai`** (Production Branch: **`main`**).
3. Open **Settings → General → Root Directory**:
   - Click **Edit**, clear the box, type **`frontend`** (exact 8 characters — no quotes, no `/`), and **Save**.
4. Confirm:
   - **Framework Preset:** `Next.js`
   - **Build Command:** `npm run build`
   - **Install Command:** `npm ci`
5. Click **Deployments → Redeploy**.
6. Verify `https://tripmotion-ai-vercel.vercel.app` loads on Android Chrome.

---

## Step 2: Start Backend on Your Personal Computer (Full 1080p + Persistent Storage)

1. Ensure Python 3.12+, FFmpeg, and `cloudflared` are installed.
2. Run:
   - **macOS / Linux:** `./scripts/start-local-studio.sh`
   - **Windows PowerShell:** `.\scripts\start-local-studio.ps1`
3. Copy the printed:
   - **HTTPS Tunnel URL** (`https://*.trycloudflare.com`)
   - **Studio Access Key** (`TRIPMOTION_ACCESS_TOKEN`)
4. In Vercel **Settings → Environment Variables**, set `NEXT_PUBLIC_API_URL` = your `https://*.trycloudflare.com` URL and click **Redeploy**.

---

## Step 3: Install & Use on Android Chrome (PWA)

1. Open `https://tripmotion-ai-vercel.vercel.app` in **Android Chrome**.
2. Enter your **Studio Access Key** when prompted (stored locally on your phone, never in code).
3. Tap the **Install** banner (or Chrome **⋮ → Install app / Add to Home screen**) for standalone full-screen mode.
4. Select photos/videos directly from your Android gallery, generate Reels/Stories, and download finished MP4s to your phone.
