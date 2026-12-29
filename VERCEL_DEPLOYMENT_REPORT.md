# Vercel Deployment Report (`tripmotion-ai-vercel`)

## 1. Root Cause of `"The specified Root Directory 'frontend' does not exist."`

Repository inspection at `main` confirms:
- `frontend/package.json` (`next: 15.1.3`, `react: ^19.0.0`, `react-dom: ^19.0.0`), `frontend/next.config.ts`, `frontend/vercel.json`, `frontend/public/`, and `frontend/src/app/page.tsx` **all exist** on GitHub `main`.
- `.vercelignore` and `frontend/.vercelignore` **do not exist**, and `.gitignore` does **not** exclude `frontend/`.
- Root `vercel.json` **does not exist** (no conflicting root config).

Therefore, Vercel's 4-second failure (`dpl_2pacspCfeNzaPCcKikt6cLBMN7k5`) is caused by the **Root Directory string or Git link saved inside the Vercel Dashboard** (e.g., quotes `'frontend'`, leading `/frontend`, trailing space, or stale state from `tripmotion-ai-vercel`), not by the repository structure.

---

## 2. Repository Fixes Applied

- **`frontend/next.config.ts`:** Removed the hardcoded `"http://127.0.0.1:8000"` fallback in production builds; rewrites now activate only when `BACKEND_URL` is explicitly set or in `NODE_ENV === "development"`.
- **`frontend/package.json`:** Added `"engines": { "node": ">=20.0.0" }`.
- **`.gitignore`:** Added `*.tsbuildinfo` and untracked `frontend/tsconfig.tsbuildinfo`.

---

## 3. Local Build & PWA Verification (`frontend/`)

- `npm ci` + `npm run typecheck` + `npm run lint` + `npm run build`: **Passed** (0 errors, 0 warnings).
- Production server (`next start -p 3010`) verified HTTP `200` on:
  - `/`
  - `/manifest.webmanifest`
  - `/sw.js`
  - `/icons/icon-192.png`
  - `/icons/icon-512.png`

---

## 4. Exact Manual Actions Required in Vercel Dashboard

1. Open [vercel.com/imkpraveen/tripmotion-ai-vercel](https://vercel.com/imkpraveen/tripmotion-ai-vercel) → **Settings → Git** → confirm **Connected Git Repository** is `imkpraveen/tripmotion-ai` and **Production Branch** is `main`.
2. Open **Settings → General → Root Directory** → click **Edit**, clear the field completely, type **`frontend`** (exact 8 characters, no quotes, no `/`), and **Save**.
3. Confirm **Framework Preset** = `Next.js`, **Install Command** = `npm ci`, **Build Command** = `npm run build`.
4. Click **Deployments → Redeploy**.
