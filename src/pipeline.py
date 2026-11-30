# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Extracts audio and sampled frames using local FFmpeg tools. It aligns timestamped speech with visual evidence.
# -------------------------
from __future__ import annotations
from pathlib import Path
import base64
import math
import subprocess
from PIL import Image


def probe_duration(video_path: str | Path) -> float:
    proc = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(video_path)], capture_output=True, text=True, check=True)
    return float(proc.stdout.strip())


def has_audio(video_path: str | Path) -> bool:
    proc = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(video_path)], capture_output=True, text=True, check=True)
    return bool(proc.stdout.strip())


def extract_audio(video_path: str | Path, audio_path: str | Path) -> Path:
    audio_path = Path(audio_path)
    audio_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video_path), "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", str(audio_path)], check=True)
    return audio_path


def sample_keyframes(video_path: str | Path, frames_dir: str | Path, *, fps: float = 1.0, hash_threshold: int = 6, max_frames: int = 60, max_width: int = 1024) -> list[dict]:
    if fps <= 0 or max_frames < 1: raise ValueError("fps and max_frames must be positive")
    frames_dir = Path(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    for old in frames_dir.glob("frame_*.jpg"): old.unlink()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video_path), "-vf", f"fps={fps},scale='min({max_width},iw)':-2", str(frames_dir / "frame_%05d.jpg")], check=True)
    raw = sorted(frames_dir.glob("frame_*.jpg"))
    selected, last_hash = [], None
    for i, path in enumerate(raw):
        with Image.open(path) as img:
            # Dependency-free difference hash (64 bits), suitable for a preview prototype.
            # Thresholds are not numerically interchangeable with perceptual pHash.
            small = img.convert("L").resize((9, 8))
            pixels = list(small.getdata())
            digest = sum((1 << (row*8 + col)) for row in range(8)
                         for col in range(8) if pixels[row*9 + col] > pixels[row*9 + col + 1])
        if last_hash is None or (digest ^ last_hash).bit_count() > hash_threshold:
            selected.append({"t": i / fps, "path": str(path)})
            last_hash = digest
    return spread_frames(selected, max_frames)


def spread_frames(frames, limit: int):
    """Bound a chronological sample without dropping its last retained frame."""
    if limit < 1:
        raise ValueError("Frame limit must be positive")
    if len(frames) <= limit:
        return frames
    if limit == 1:
        return frames[:1]
    return [frames[i * (len(frames) - 1) // (limit - 1)] for i in range(limit)]


def align_segments(duration: float, keyframes: list[dict], transcript: list[dict], segment_seconds: int = 30) -> list[dict]:
    if segment_seconds <= 0: raise ValueError("segment_seconds must be positive")
    result=[]
    for index in range(math.ceil(duration / segment_seconds)):
        start=index*segment_seconds; end=min((index+1)*segment_seconds,duration)
        frames=[f for f in keyframes if start <= f["t"] < end]
        speech=" ".join(str(s["text"]) for s in transcript if s["end"] > start and s["start"] < end).strip()
        if frames or speech: result.append({"start":start,"end":end,"frames":frames,"speech":speech})
    return result


def stamp(seconds: float) -> str:
    return f"{int(seconds // 60):02d}:{int(seconds % 60):02d}"


def image_part(path: str | Path, detail: str = "low") -> dict:
    encoded=base64.b64encode(Path(path).read_bytes()).decode("ascii")
    return {"type":"image_url","image_url":{"url":f"data:image/jpeg;base64,{encoded}","detail":detail}}


def question_timestamps(question: str) -> list[int]:
    import re
    return [int(m)*60+int(s) for m,s in re.findall(r"\b(\d{1,2}):([0-5]\d)\b", question)]


def frames_near(question: str, keyframes: list[dict], window: int = 10, max_frames: int = 6) -> list[dict]:
    times = question_timestamps(question)
    if not times:
        return []
    picked = [f for f in keyframes if any(abs(f["t"] - t) <= window for t in times)]
    return spread_frames(picked, max_frames)
