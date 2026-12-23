"""Part 4: cut a short clip that any browser can play."""
import os
import subprocess
from pathlib import Path


def make_clip(video_path: Path, clips_dir: Path, start: float, end: float) -> Path:
    """Cut start..end from the original video and return the clip's path.

    The clip is re-encoded as H.264 because browsers often cannot play what CCTV recorders
    and phones produce (AVI, H.265). Clips are cached.
    """
    import imageio_ffmpeg

    start = max(start, 0.0)
    if end <= start:
        raise ValueError("The clip must end after it starts")
    clips_dir.mkdir(parents=True, exist_ok=True)
    clip = clips_dir / f"{video_path.stem}_{round(start * 1000)}_{round(end * 1000)}.mp4"
    if clip.exists():
        return clip
    temporary = clip.with_suffix(f".{os.getpid()}.tmp.mp4")
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-nostdin",
        "-ss", f"{start:.3f}", "-i", str(video_path), "-t", f"{end - start:.3f}",
        "-map", "0:v:0", "-map", "0:a:0?",
        "-vf", "scale='min(1280,iw)':-2,pad=ceil(iw/2)*2:ceil(ih/2)*2",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-movflags", "+faststart", str(temporary),
    ]
    result = subprocess.run(command, capture_output=True, text=True, errors="replace")
    if result.returncode != 0:
        temporary.unlink(missing_ok=True)
        raise RuntimeError(f"Could not cut the clip: {result.stderr.strip()[-300:]}")
    os.replace(temporary, clip)
    return clip
