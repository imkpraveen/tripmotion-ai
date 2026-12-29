"""Music library, custom audio upload, and beat/onset detection using NumPy + FFmpeg."""

from __future__ import annotations

import shutil
import subprocess
import uuid
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

import numpy as np

from app.core.config import settings
from app.storage.local import storage


@dataclass
class MusicTrack:
    id: str
    name: str
    mood: str
    bpm: int
    duration: float
    url: str
    file_path: Path
    is_custom: bool = False


_BUILTIN_TRACK_SPECS = [
    {"id": "golden_horizon", "name": "Golden Horizon (Cinematic Ambient)", "mood": "cinematic", "bpm": 90, "freqs": [220.0, 277.18, 329.63, 440.0]},
    {"id": "pulse_wanderlust", "name": "Pulse Wanderlust (Trending Upbeat)", "mood": "trending", "bpm": 120, "freqs": [261.63, 329.63, 392.0, 523.25]},
    {"id": "monsoon_memories", "name": "Monsoon Memories (Emotional Acoustic)", "mood": "emotional", "bpm": 76, "freqs": [196.0, 246.94, 293.66, 392.0]},
    {"id": "summit_rush", "name": "Summit Rush (Adventure Electronic)", "mood": "adventure", "bpm": 128, "freqs": [293.66, 369.99, 440.0, 587.33]},
    {"id": "quiet_coast", "name": "Quiet Coast (Minimal Lo-Fi)", "mood": "minimal", "bpm": 84, "freqs": [246.94, 293.66, 369.99, 493.88]},
]


def _synthesize_wav(path: Path, bpm: int, freqs: list[float], duration: float = 32.0, sr: int = 22050) -> None:
    """Synthesize a clean, pleasant, royalty-free instrumental backing track with rhythmic pulse."""
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    beat_period = 60.0 / bpm
    bar_period = beat_period * 4.0

    # Warm pad chord progression
    audio = np.zeros_like(t)
    for idx, f in enumerate(freqs):
        # Slow LFO swell per voice
        swell = 0.5 + 0.5 * np.sin(2 * np.pi * (t / bar_period) + idx * 0.9)
        audio += 0.14 * swell * np.sin(2 * np.pi * f * t)
        audio += 0.05 * swell * np.sin(2 * np.pi * (f * 0.5) * t)

    # Gentle rhythmic beat pulse for beat-sync detection
    beat_phase = np.mod(t, beat_period) / beat_period
    kick_env = np.exp(-beat_phase * 14.0)
    kick = 0.28 * kick_env * np.sin(2 * np.pi * (55.0 + 40.0 * np.exp(-beat_phase * 25.0)) * t)

    # Soft hi-hat on off-beats
    offbeat_phase = np.mod(t + beat_period * 0.5, beat_period) / beat_period
    hat_env = np.exp(-offbeat_phase * 28.0)
    rng = np.random.default_rng(seed=bpm)
    hat = 0.05 * hat_env * rng.normal(0, 1, size=len(t))

    mix = audio + kick + hat
    # Smooth fade in/out
    fade_samples = int(sr * 1.0)
    mix[:fade_samples] *= np.linspace(0.0, 1.0, fade_samples)
    mix[-fade_samples:] *= np.linspace(1.0, 0.0, fade_samples)
    mix = np.clip(mix, -0.92, 0.92)
    pcm = (mix * 32767).astype(np.int16)

    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def ensure_builtin_tracks() -> list[MusicTrack]:
    settings.music_dir.mkdir(parents=True, exist_ok=True)
    tracks: list[MusicTrack] = []
    for spec in _BUILTIN_TRACK_SPECS:
        wav_path = settings.music_dir / f"{spec['id']}.wav"
        if not wav_path.exists():
            _synthesize_wav(wav_path, bpm=spec["bpm"], freqs=spec["freqs"])
        tracks.append(
            MusicTrack(
                id=spec["id"],
                name=spec["name"],
                mood=spec["mood"],
                bpm=spec["bpm"],
                duration=32.0,
                url=f"/assets/music/{wav_path.name}",
                file_path=wav_path,
                is_custom=False,
            )
        )
    return tracks


def get_track_by_id(project_id: str | None, track_id: str | None) -> MusicTrack | None:
    if not track_id:
        return None
    for t in ensure_builtin_tracks():
        if t.id == track_id:
            return t
    if project_id:
        custom_dir = storage.projects_dir / Path(project_id).name / "audio"
        if custom_dir.exists():
            for p in custom_dir.glob(f"{track_id}_*"):
                return MusicTrack(
                    id=track_id,
                    name=p.name.split("_", 1)[1],
                    mood="custom",
                    bpm=110,
                    duration=probe_audio_duration(p),
                    url=storage.to_public_url(p),
                    file_path=p,
                    is_custom=True,
                )
    return None


def probe_audio_duration(audio_path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(audio_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
    try:
        return round(float(proc.stdout.strip()), 2)
    except Exception:
        return 30.0


def save_custom_music(project_id: str, filename: str, stream: BinaryIO) -> MusicTrack:
    ext = Path(filename).suffix.lower()
    if ext not in settings.allowed_audio_extensions:
        raise ValueError(f"Unsupported audio format '{ext}'")
    track_id = str(uuid.uuid4())[:8]
    safe_name = Path(filename).name
    target = storage.get_derived_path(project_id, "audio", f"{track_id}_{safe_name}")
    with open(target, "wb") as out:
        shutil.copyfileobj(stream, out, length=1024 * 512)
    dur = probe_audio_duration(target)
    return MusicTrack(
        id=track_id,
        name=safe_name,
        mood="custom",
        bpm=110,
        duration=dur,
        url=storage.to_public_url(target),
        file_path=target,
        is_custom=True,
    )


def detect_beat_timestamps(audio_path: Path, max_duration: float = 60.0) -> list[float]:
    """Detect rhythmic beat/onset timestamps using FFmpeg decode + NumPy energy peaks."""
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(audio_path),
        "-t",
        str(max_duration),
        "-ac",
        "1",
        "-ar",
        "11025",
        "-f",
        "s16le",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, timeout=20)
    if proc.returncode != 0 or not proc.stdout:
        return [round(i * 0.5, 2) for i in range(1, int(max_duration * 2))]

    samples = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    sr = 11025
    hop = int(sr * 0.05)  # 50ms windows
    if len(samples) < hop * 4:
        return [1.0, 2.0, 3.0]

    energies = np.array([np.sqrt(np.mean(samples[i : i + hop] ** 2)) for i in range(0, len(samples) - hop, hop)])
    mean_e = float(np.mean(energies))
    std_e = float(np.std(energies))
    threshold = mean_e + 0.6 * std_e

    beats: list[float] = []
    min_gap_frames = 7  # ~0.35s minimum between beats
    last_idx = -min_gap_frames
    for idx in range(1, len(energies) - 1):
        if (
            energies[idx] > threshold
            and energies[idx] >= energies[idx - 1]
            and energies[idx] >= energies[idx + 1]
            and (idx - last_idx) >= min_gap_frames
        ):
            beats.append(round(idx * 0.05, 2))
            last_idx = idx
    return beats
