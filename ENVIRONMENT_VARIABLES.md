# Environment Variables Reference

Never commit `.env` files or expose backend secrets (`TRIPMOTION_ACCESS_TOKEN`) in any `NEXT_PUBLIC_*` variable.

---

## Frontend (`frontend/`, Vercel Hobby)

| Variable | Required? | Example / Value | Purpose |
| --- | --- | --- | --- |
| `NEXT_PUBLIC_API_URL` | Optional (leave unset for UI-only preview) | `https://<tunnel>.trycloudflare.com` | Direct HTTPS URL to your FastAPI backend (bypasses Vercel's 4.5 MB body limit for large video uploads) |
| `BACKEND_URL` | Optional (server-side proxy only) | `https://<tunnel>.trycloudflare.com` | Used by `next.config.ts` rewrites only when `NEXT_PUBLIC_API_URL` is unset (never hardcoded to localhost in production) |

---

## Backend (`backend/`, FastAPI + FFmpeg)

| Variable | Default | Example / Value | Purpose |
| --- | --- | --- | --- |
| `PORT` | `8000` | `8000` | Listening port injected by platform or launcher |
| `TRIPMOTION_ACCESS_TOKEN` | `""` (open on localhost) | `<random-urlsafe-secret>` | Required in production; enforces `X-Studio-Token` / `Bearer` auth on `/api/*` and `/media/*` |
| `TRIPMOTION_CORS_ORIGINS` | `["http://localhost:3000",...]` | `["https://tripmotion-ai-vercel.vercel.app"]` | Allowed frontend origins (`https://*.vercel.app` is also matched by `cors_origin_regex`) |
| `TRIPMOTION_MAX_UPLOAD_FILE_BYTES` | `524288000` (500 MB) | `524288000` | Maximum per-file upload size |
| `TRIPMOTION_MAX_PROJECT_FILES` | `500` | `500` | Maximum media files per project |
| `TRIPMOTION_MAX_STORAGE_MB` | `1500` | `1500` | Disk cap for automatic derived-cache cleanup |
| `TRIPMOTION_CLEANUP_TTL_HOURS` | `24` | `24` | TTL for stale temporary/derived files |
| `TRIPMOTION_RATE_LIMIT_PER_MIN` | `180` | `180` | Per-IP sliding-window API rate limit |
