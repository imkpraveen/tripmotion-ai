# Architecture

TripMotion AI follows a clean separation between the Next.js frontend and FastAPI video-processing backend.

## Directory Structure

```
tripmotion-ai/
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI routers (projects, media, analysis, stabilize, studio, export)
│   │   ├── core/           # Config, structured logging, ThreadPoolExecutor job manager
│   │   ├── models/         # Pydantic v2 schemas
│   │   ├── services/       # Modular AI, stabilization, audio, caption, reel, story, export engines
│   │   ├── storage/        # Abstract StorageBackend + LocalFilesystemStorage
│   │   └── main.py         # FastAPI app, CORS, static mounts
│   ├── assets/music/       # Royalty-free synthesized backing tracks
│   └── tests/              # Pytest suite with synthetic image & video fixtures
└── frontend/
    └── src/
        ├── app/            # Next.js App Router pages & dark studio layout
        ├── components/     # Modular studio panels (Upload, Intelligence, Stabilization, Reel, Story, Export)
        ├── lib/api.ts      # Typed API client with XHR upload progress & job polling
        └── types/          # TypeScript interfaces mirroring backend Pydantic schemas
```

## Storage Abstraction & Original Preservation

All file persistence goes through `StorageBackend` (`backend/app/storage/base.py`). `LocalFilesystemStorage` stores:
- `data/projects/<id>/originals/` — untouched user uploads (never modified or overwritten)
- `data/projects/<id>/thumbnails/` — JPEG previews
- `data/projects/<id>/stabilized/` — stabilized MP4s
- `data/projects/<id>/previews/` — 720p studio previews
- `data/projects/<id>/exports/` — 1080p final MP4 exports

Because storage is behind `StorageBackend`, S3 or Google Cloud Storage can be added later without changing any processing service.

## Background Job Processing

Heavy operations (AI media analysis, batch stabilization, reel rendering, 3-variation rendering, and 1080p MP4 export) run asynchronously via `JobManager` on a `ThreadPoolExecutor` with live progress polling (`/api/jobs/{job_id}`) and cancellation (`/api/jobs/{job_id}/cancel`).
