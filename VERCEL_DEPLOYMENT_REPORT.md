# Vercel Deployment Report (`tripmotion-ai-vercel`)

## 1. Repository & Build Verification
- **Source-of-Truth Repository:** `https://github.com/imkpraveen/tripmotion-ai` (`main`)
- **Root Directory:** `frontend`
- **Framework / Build Command:** Next.js 15.1.3 / `npm run build`
- **Local Build Verification (`frontend/`):**
  - `npm install` + `npm run typecheck` + `npm run lint` + `npm run build`: **Passed** (0 errors, 0 warnings; static routes `/` and `/_not-found` generated cleanly).
- **PWA Assets Verified in `frontend/public/`:**
  - `manifest.webmanifest` (`display: "standalone"`, `start_url: "/"`, portrait orientation)
  - `sw.js` (caches static app shell only; bypasses `/api/` and `/media/`)
  - `icons/icon-192.png`, `icons/icon-512.png`, `icons/apple-touch-icon.png`
- **Frontend-Only Resilience:** Updated `frontend/src/app/page.tsx` so when `NEXT_PUBLIC_API_URL` is unset, the UI renders cleanly in **Frontend Studio Mode** with an informational banner instead of a misleading `localhost:8000` error.

---

## 2. Existing Vercel Project Status & 404 Root Cause
- **Vercel Project:** `https://vercel.com/imkpraveen/tripmotion-ai-vercel` (Hobby ₹0/month)
- **Production URL:** `https://tripmotion-ai-vercel.vercel.app`
- **Live Probe Result from Cloud VM:** HTTP `429` (*Vercel Security Checkpoint* — automated bot verification on cloud IP; dashboard settings require your Vercel login).
- **Why 404 Occurs & How to Fix It (Manual Vercel Dashboard Action):**
  - Your Vercel project `tripmotion-ai-vercel` is currently linked to the private `imkpraveen/tripmotion-ai-vercel` repository (or has Root Directory `.` instead of `frontend`).
  - **Exact Steps in Vercel Dashboard (`tripmotion-ai-vercel`):**
    1. Open **Settings → Git** → Disconnect `tripmotion-ai-vercel` (if connected) and connect **`imkpraveen/tripmotion-ai`** (Production Branch: **`main`**).
    2. Open **Settings → General → Root Directory** → click Edit, set **`frontend`**, and Save.
    3. Confirm **Framework Preset** = `Next.js`, **Build Command** = `npm run build`, **Output Directory** = default (`.next`).
    4. Under **Settings → Environment Variables**, leave `NEXT_PUBLIC_API_URL` unset for this frontend-only deployment (do **not** set `localhost` or any secret).
    5. Go to **Deployments → Redeploy** (Hobby ₹0/month, no paid options).

---

## 3. Remaining Backend Integration Tasks (Next Phase)
Once `https://tripmotion-ai-vercel.vercel.app` loads cleanly on Android Chrome:
1. Choose a ₹0 backend path (e.g., Personal PC + Cloudflare Quick Tunnel via `scripts/start-local-studio.sh`, or Zeabur Free via `ZBPACK_DOCKERFILE_PATH=backend/Dockerfile`).
2. Add `NEXT_PUBLIC_API_URL` = `<your-backend-https-url>` in Vercel and **Redeploy**.
3. Unlock the app on Android Chrome using your private `TRIPMOTION_ACCESS_TOKEN`.
