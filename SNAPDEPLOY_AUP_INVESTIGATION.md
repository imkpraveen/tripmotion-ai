# SnapDeploy Acceptable Use Policy (AUP) Investigation

**Repository:** `https://github.com/imkpraveen/tripmotion-ai` (commit `4466e60`)  
**Policy Reference:** `https://snapdeploy.dev/terms`

> **Important:** Per engineering and compliance rules, no code has been modified to evade scanners, no alternative accounts were created, and no redeploy should be attempted until SnapDeploy Support clarifies the block.

---

## 1. Possible Reasons for the Rejection

Based on SnapDeploy's documented automated enforcement pipeline (`L0b`, `L1`, `L1c`, `L2`, `Layer 3` at `snapdeploy.dev/terms` and `snapdeploy.dev/blog/snapdeploy-secure-deployment-smes`), the most likely triggers are:

1. **Automated `L1` Shell-Script Scanner Flagging `cloudflared tunnel` (Most Likely):**
   - SnapDeploy's **Zero-Tolerance Summary** prohibits *"Tunneling, reverse-shell, web-shell, VPN, or proxy infrastructure of any kind."*
   - SnapDeploy's **L1** enforcement scans *"Dockerfiles, shell scripts, and entrypoint commands... for prohibited tool names, package install patterns... before the build begins."*
   - Although `backend/Dockerfile` itself does **not** install or run `cloudflared`, the repository contains `scripts/start-local-studio.sh` and `scripts/start-local-studio.ps1` which invoke `cloudflared tunnel --url http://localhost:8000` (intended strictly for optional local-PC self-hosting). A repo-wide `L1` script scan can match `cloudflared` / `tunnel` and issue an automated false-positive AUP block.
2. **Subdomain Brand-Prefix Block (`L0b`) or Keyword Heuristic:**
   - SnapDeploy's `L0b` checks the requested container subdomain against a brand-impersonation block-list before provisioning. (If a subdomain contained a protected brand keyword, or if automated metadata scanning flagged `"Instagram"` references in the repo alongside `"video"`, it could trigger review.)
3. **Media-Transcoding / `ffmpeg` False Positive (Section 3):**
   - SnapDeploy prohibits *"Video Piracy & Copyright Infringement Tools"* (`yt-dlp`, `youtube-dl`, `pytube`, `ytdl-core`, etc.). While `ffmpeg` itself is permitted (SnapDeploy's own docs note auto-installing `ffmpeg` for `openai-whisper`), a custom `Dockerfile` installing `ffmpeg` + `opencv-python-headless` with `/upload` and `/media/*` endpoints can resemble a media-redistribution server to coarse heuristics if not reviewed by a human.
4. **Build-Time SAST / Container Security Checks (`Layer 3` / `backend/Dockerfile`):**
   - `backend/Dockerfile:16` uses `chmod -R 777 data`, and `backend/tests/test_api.py` contains test fixture strings (`"secret-studio-key"`). These typically produce warnings rather than hard AUP blocks, but may contribute to a risk score.
5. **Account / IP Anti-Abuse Heuristics:**
   - Newly created free accounts or shared/ISP IP addresses can occasionally trigger automated fraud/abuse holds on zero-card free tiers.

---

## 2. Evidence from the Repository

- **`backend/Dockerfile` (Lines 1–21):**
  - Base: `python:3.12-slim`
  - System packages: `ffmpeg`, `libgl1`, `libglib2.0-0`, `fonts-dejavu-core` (standard video/image processing; no `openssh-server`, `tor`, `ngrok`, `cloudflared`, or `yt-dlp`).
  - Startup command: `CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]`.
  - Permission marker: Line 16 (`RUN mkdir -p data && chmod -R 777 data`).
- **`backend/requirements.txt` (Lines 1–15):**
  - Contains only `fastapi`, `uvicorn[standard]`, `python-multipart`, `pydantic`, `pydantic-settings`, `opencv-python-headless`, `pillow`, `pillow-heif`, `numpy`, `scenedetect`, `aiofiles`, `pytest`, `httpx`, `ruff`.
  - **Zero** prohibited packages (`yt-dlp`, `youtube-dl`, `pyrogram`, `telethon`, `mineflayer`, `undetected-chromedriver`, crypto miners, etc. — verified with repository-wide `rg`).
- **`scripts/start-local-studio.sh` (Lines 27–31) & `scripts/start-local-studio.ps1` (Lines 23–27):**
  - Contain `cloudflared tunnel --url http://localhost:8000` for optional local-PC usage.
- **Endpoints (`backend/app/api/`):**
  - `routes_media.py`: Multipart & chunked uploads (`500 MB` cap, strict extension allowlist `.jpg/.jpeg/.png/.webp/.heic/.mp4/.mov/.mkv/.webm`).
  - `routes_studio.py` & `routes_export.py`: Local FFmpeg/OpenCV reel & story rendering for user-uploaded travel media; no external URL downloading or scraping.
- **`render.yaml`:**
  - Standard Docker web service config (`dockerfilePath: ./backend/Dockerfile`, `dockerContext: ./backend`, `healthCheckPath: /api/health`).

---

## 3. Legitimate Personal Video-Processing Verification

**Yes.** TripMotion AI is a legitimate personal travel photo/video editor:
- It processes **only user-uploaded files** (never downloads from YouTube, Instagram, or third-party URLs).
- It uses open-source OpenCV, PySceneDetect, and FFmpeg (`vidstab`, `xfade`, `libx264`, `aac`) to analyze blur/shake, stabilize handheld clips, and render personal travel Reels/Stories.
- It enforces `TRIPMOTION_ACCESS_TOKEN` authentication and per-IP rate limiting so the backend is private to the owner.

---

## 4. Questions to Ask SnapDeploy Support (`contact@snapdeploy.dev`)

Send a polite appeal to `contact@snapdeploy.dev` including your account email, container/deployment ID, and repository URL (`https://github.com/imkpraveen/tripmotion-ai`):

1. *"Which specific automated scanner layer (`L0b`, `L1`, `L1c`, `L2`, or `Layer 3`) or AUP section triggered the block on my deployment?"*
2. *"Was the block a false positive triggered by `scripts/start-local-studio.sh` (which mentions `cloudflared tunnel` solely for optional local-PC self-hosting and is outside `backend/` build context)?"*
3. *"Is a personal FastAPI + FFmpeg + OpenCV video-editing API (processing only user-uploaded travel clips, with zero video-downloading or piracy tools) permitted on SnapDeploy's Free tier?"*
4. *"If permitted, can you whitelist or clear the false-positive flag on my account before I attempt another deployment?"*

---

## 5. Alternative Genuinely Free (₹0/Month, Zero-Card) Options

If SnapDeploy does not lift the AUP block, the reality of ₹0/month no-card hosting in 2026 is:

1. **Best Full-Power Option (₹0/mo, Zero Card, Persistent Storage): Vercel Hobby + Your Personal Computer + Cloudflare Quick Tunnel**
   - Host `frontend/` on **Vercel Hobby** (`tripmotion-ai-vercel`).
   - Run `scripts/start-local-studio.sh` / `.ps1` on your own computer when editing from Android.
   - Full 1080×1920 `vidstab` + `xfade`, 500 MB uploads, persistent local disk, zero AUP/RAM/sleep restrictions.
2. **Cloud-Only No-Card Alternatives (with severe limits):**
   - **Zeabur Free Plan** (`zeabur.com`): GitHub login without card, supports `backend/Dockerfile`, auto-sleeps when idle, ephemeral disk, strict free compute quota.
   - **Back4App Containers Free**: No card, Docker supported, **256 MB RAM** (insufficient for FFmpeg + OpenCV video rendering; API-only).
3. **Why No 24/7 Free Cloud Video Backend Exists Without a Card:**
   - Render Free (requested \$1 card verification), Hugging Face Docker Spaces (\$9/mo PRO), Koyeb (\$29 card hold), Fly.io (card after 7 days), and Oracle Cloud Always Free (card verification) all require payment details.
