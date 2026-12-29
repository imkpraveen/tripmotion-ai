# Development & API Reference

## Running Tests & Linters

### Backend
```bash
cd backend
pytest -v
ruff check app tests
```

### Frontend
```bash
cd frontend
npm run typecheck
npm run lint
npm run build
```

## Core API Endpoints

- `GET /api/health` — Service health & FFmpeg filter capabilities
- `GET / POST /api/projects` — List or create travel projects
- `POST /api/projects/{id}/media/upload` — Multi-file media upload
- `POST /api/projects/{id}/analysis/run` — Start background AI media analysis
- `GET /api/projects/{id}/analysis/report` — Retrieve ranked media analysis report
- `POST /api/projects/{id}/stabilize/clip/{media_id}` — Stabilize a single video clip
- `POST /api/projects/{id}/stabilize/all-shaky` — Batch stabilize shaky clips
- `POST /api/projects/{id}/reels/generate` — Generate an AI Travel Reel
- `POST /api/projects/{id}/reels/variations` — Generate 3 creative variations
- `PATCH /api/projects/{id}/reels/{reel_id}` — Apply manual timeline edits & re-render preview
- `POST /api/projects/{id}/reels/{reel_id}/clips/{clip_id}/regenerate` — Replace & regenerate a single scene
- `POST /api/projects/{id}/stories/generate` — Generate a 9:16 Instagram Story sequence with visual theme
- `POST /api/projects/{id}/exports` — Start 1080p MP4 export job
- `GET /api/jobs/{job_id}` — Poll background job progress
