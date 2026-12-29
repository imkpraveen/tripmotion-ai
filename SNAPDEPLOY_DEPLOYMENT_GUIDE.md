# SnapDeploy Free Backend Deployment Guide (₹0 / Month, No Card)

## 1. Verified SnapDeploy Free-Tier Limits
- **Cost & Payment:** ₹0/month, **no credit card required** (GitHub or Email sign-up).
- **Resources:** **512 MB RAM**, **0.25 vCPU** per container (up to 4 containers).
- **Usage Quota:** **100 running container-hours/month** (sleeping time does not count); **5 deploys per 12 hours** (up to 10/day).
- **Idle Sleep & Wake:** Sleeps after **15 minutes** without traffic; wakes in **60–90 seconds** on the next browser visit.
- **Image Limit:** Up to **2 GB** uncompressed (`1 GB` compressed tarball) on the free tier; builds for `linux/arm64`.
- **Edge Rate Limit:** 100 requests/minute per IP (HTTP 429 for 10 minutes if exceeded).
- **Storage:** **Ephemeral filesystem** — resets on sleep/wake, restart, and redeploy.

> **Important:** Do **not** activate Always-On (\$12/mo), Sprint Pack (\$1), or database add-ons if you want strictly ₹0/month.

---

## 2. Deploy Backend from GitHub (`imkpraveen/tripmotion-ai`)

1. Sign in at [snapdeploy.dev](https://snapdeploy.dev) with GitHub (no payment card).
2. Click **Containers → Deploy from GitHub** and select **`imkpraveen/tripmotion-ai`** (`main` branch).
3. Configure build & port:
   - **Dockerfile Path:** `backend/Dockerfile`
   - **Build Context:** `backend`
   - **Port:** `8000` (SnapDeploy injects `PORT`; `backend/Dockerfile` automatically binds `0.0.0.0:${PORT:-8000}`).
4. Add **Environment Variables** (Secrets):
   - `TRIPMOTION_ACCESS_TOKEN` = `<your-private-passcode>`
   - `TRIPMOTION_CORS_ORIGINS` = `["https://tripmotion-ai-vercel.vercel.app"]`
   - `TRIPMOTION_MAX_STORAGE_MB` = `400`
5. Click **Deploy** and note your HTTPS URL: `https://<your-app>.containers.snapdeploy.app`.

---

## 3. Connect Vercel Frontend (`tripmotion-ai-vercel`)

1. In Vercel (`tripmotion-ai-vercel` → **Settings → Git**), connect `imkpraveen/tripmotion-ai` (`main` branch) and set **Root Directory** = `frontend`.
2. In **Settings → Environment Variables**, set:
   - `NEXT_PUBLIC_API_URL` = `https://<your-app>.containers.snapdeploy.app`
3. Redeploy Vercel.

---

## 4. Verification & Sleep/Restart Behavior

- **Health Check:** Open `https://<your-app>.containers.snapdeploy.app/api/health` → expect `{"status":"ok","auth_required":true,...}`.
- **Cold Start:** If the container has been idle for 15+ minutes, the first request from Android will take **60–90 seconds** to wake.
- **512 MB RAM Guidelines:** Keep uploads & exports to **720p** and short clips (< 30s) on the 512 MB free container; heavy 1080×1920 `vidstab` on long videos can exceed 512 MB RAM.
- **Ephemeral Storage:** Always **download your finished MP4** to your Android phone immediately after export, as the filesystem resets when the container sleeps or restarts.
