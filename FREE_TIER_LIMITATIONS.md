# Free-Tier Limitations (Honest Engineering Assessment)

| Capability | Achievable at ₹0/mo? | Limitation & Mitigation |
| --- | --- | --- |
| **Next.js PWA + Android UI** | **Yes (100%)** | Vercel Hobby free tier handles HTTPS, PWA manifest/SW, and global CDN. |
| **FastAPI + FFmpeg + OpenCV** | **Yes (on HF Spaces Free)** | Render Free (512 MB RAM) can OOM on 1080p `vidstab`/`xfade`; Hugging Face Spaces Free gives 16 GB RAM. |
| **Cold Starts** | **Partial** | Free cloud backends sleep after inactivity (15m on Render, 48h on HF Spaces), causing a 30–60s first-request delay. |
| **Permanent Cloud Video Storage** | **No (at ₹0 without card)** | Free-tier cloud containers have **ephemeral disks** wiped on rebuild/restart. Cloudflare R2 / Backblaze B2 (10 GB free) require a payment card on file. **Mitigation:** `storage_cleanup.py` enforces a 1500 MB cap + 24h TTL cleanup; always download exported MP4s to your Android phone right away. |
| **Large Multi-100MB Batch Uploads** | **Partial** | Resumable 2 MB chunked uploads work reliably, but free container disks fill up quickly with 4K raw videos. |
