# Step-by-Step ₹0 Cloud Deployment Guide

## Step 1: Deploy Backend on Hugging Face Spaces (₹0/mo, 16 GB RAM, No Card)

1. Go to [huggingface.co/spaces](https://huggingface.co/spaces) → **Create new Space**.
2. Name it `tripmotion-ai`, select **Space SDK: Docker** (Blank), **Hardware: CPU basic (free)**.
3. Push the `backend/` folder (or connect `imkpraveen/tripmotion-ai` and copy `backend/Dockerfile`, `backend/requirements.txt`, `backend/app/`, `backend/assets/` to the Space root, with a `README.md` frontmatter `app_port: 7860`).
4. In Space **Settings → Variables and secrets**:
   - Add Secret: `TRIPMOTION_ACCESS_TOKEN` = `<your-private-passcode>`
   - Add Variable: `PORT` = `7860`
   - Add Variable: `TRIPMOTION_CORS_ORIGINS` = `["https://tripmotion-ai-vercel.vercel.app"]`
5. Verify `https://<your-hf-user>-tripmotion-ai.hf.space/api/health` returns `{"status":"ok","auth_required":true,...}`.

*(Alternative: Use `render.yaml` on Render Free Web Service, noting the 512 MB RAM and 15-minute sleep limits.)*

---

## Step 2: Fix & Configure Existing Vercel Project (`tripmotion-ai-vercel`)

1. Open [vercel.com/imkpraveen/tripmotion-ai-vercel](https://vercel.com/imkpraveen/tripmotion-ai-vercel) → **Settings → Git**.
2. Connect repository **`imkpraveen/tripmotion-ai`** (Production Branch: `main`).
3. Under **Settings → General → Root Directory**, set **`frontend`**.
4. Under **Settings → Environment Variables**, add:
   - `NEXT_PUBLIC_API_URL` = `https://<your-hf-user>-tripmotion-ai.hf.space`
   - *(Never put `TRIPMOTION_ACCESS_TOKEN` in any `NEXT_PUBLIC_*` variable!)*
5. Go to **Deployments → Redeploy**.

---

## Step 3: Use & Install on Android Chrome

1. Open `https://tripmotion-ai-vercel.vercel.app` in **Android Chrome**.
2. Enter your `TRIPMOTION_ACCESS_TOKEN` in the **Studio Access Key** unlock screen.
3. Tap **Install** (or Chrome **⋮ → Install app**) to add TripMotion AI to your home screen.
4. **Important:** Download your finished MP4 Reels & Stories to your phone immediately after export, as free cloud containers use ephemeral storage.
