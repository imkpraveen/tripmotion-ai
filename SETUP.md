# Setup Guide

## Prerequisites

- **Python 3.12+**
- **Node.js 20+** (22 recommended)
- **FFmpeg** (with `libx264`, `aac`, and `libvidstab` / `deshake`)

## Installing FFmpeg

### Ubuntu / Debian
```bash
sudo apt-get update && sudo apt-get install -y ffmpeg libgl1 libglib2.0-0 fonts-dejavu-core
```

### macOS (Homebrew)
```bash
brew install ffmpeg
```

### Windows
1. Install via Winget: `winget install Gyan.FFmpeg` (or Chocolatey: `choco install ffmpeg`).
2. Restart your terminal and verify `ffmpeg -version` and `ffprobe -version`.

## Running Locally

### 1. Backend (FastAPI)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate   # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
API docs are available at `http://localhost:8000/docs`.

### 2. Frontend (Next.js)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000`.

## Running with Docker Compose
```bash
docker compose up --build
```
