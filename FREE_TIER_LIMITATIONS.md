# Free-Tier Limitations (Honest Engineering Assessment)

| Capability | Render Free Cloud (₹0/mo, No Card) | Personal PC + Tunnel (₹0/mo) | Explanation |
| --- | --- | --- | --- |
| **Next.js PWA + Android UI** | **100% Supported** | **100% Supported** | Hosted on Vercel Hobby free tier. |
| **24/7 Availability (PC Off)** | **Yes (with cold starts)** | **No** | Render Free spins down after 15m inactivity (~50s wake-up). |
| **Photo Analysis & Stories** | **Supported** | **Supported** | Fits comfortably within 512 MB RAM. |
| **1080p `vidstab` + `xfade`** | **Limited / Risk of OOM** | **100% Supported** | Render Free has **512 MB RAM**; heavy 1080p 2-pass `vidstab` can exceed 512 MB. Use 720p previews or short clips on Render Free. |
| **Persistent Video Storage** | **No (Ephemeral)** | **Yes (Local Disk)** | Render Free wipes local disk on every spin-down/redeploy. Free R2/B2 object storage requires a credit card. |
| **Hugging Face Docker Spaces** | **Not Free** | N/A | HF discontinued free Docker Spaces (requires $9/mo PRO). |

## Mitigation Implemented in Codebase
- `backend/app/services/storage_cleanup.py` enforces a `1500 MB` cap and `24h` TTL cleanup of abandoned chunked uploads and stale derived caches so free-tier containers do not crash from disk exhaustion.
- Users on Render Free must download exported MP4s to their Android phone immediately before the 15-minute idle spin-down.
