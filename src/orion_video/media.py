"""Safe wrappers around ffprobe and ffmpeg for local media only."""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from .models import FrameEvidence, MediaInfo


class MediaToolError(RuntimeError):
    """Raised when a required media tool fails or returns invalid data."""


MAX_EXTRACTION_DURATION_SECONDS = 6 * 60 * 60
MAX_INPUT_FILE_BYTES = 2 * 1024 * 1024 * 1024
MAX_FRAME_PIXELS = 33_177_600
LOCAL_INPUT_PROTOCOLS = "file"


def _tool(name: str) -> str:
    executable = shutil.which(name)
    if not executable:
        raise MediaToolError(f"Required executable not found: {name}")
    return executable


def _validate_timeout(timeout_seconds: float) -> None:
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be a finite positive number")


def probe_media(path: str | Path, timeout_seconds: int = 30) -> MediaInfo:
    _validate_timeout(timeout_seconds)
    source = Path(path).expanduser().resolve(strict=True)
    if not source.is_file():
        raise MediaToolError("Input must be a regular file.")
    try:
        input_size = source.stat().st_size
    except OSError as exc:
        raise MediaToolError("Input file metadata could not be read.") from exc
    if input_size > MAX_INPUT_FILE_BYTES:
        raise MediaToolError("Input file exceeds the 2 GiB processing limit.")
    command = [
        _tool("ffprobe"), "-v", "error",
        "-protocol_whitelist", LOCAL_INPUT_PROTOCOLS,
        "-show_entries", "format=duration:stream=codec_type,width,height,codec_name",
        "-of", "json", str(source),
    ]
    try:
        result = subprocess.run(
            command, check=True, capture_output=True, text=True,
            timeout=timeout_seconds, shell=False,
        )
        payload = json.loads(result.stdout)
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        raise MediaToolError(f"ffprobe failed: {exc}") from exc

    if not isinstance(payload, dict):
        raise MediaToolError("ffprobe returned invalid metadata.")
    streams = payload.get("streams", [])
    format_data = payload.get("format")
    if not isinstance(streams, list) or any(not isinstance(stream, dict) for stream in streams):
        raise MediaToolError("ffprobe returned invalid stream metadata.")
    if format_data is not None and not isinstance(format_data, dict):
        raise MediaToolError("ffprobe returned invalid format metadata.")
    video = next((stream for stream in streams if stream.get("codec_type") == "video"), {})
    audio = next((stream for stream in streams if stream.get("codec_type") == "audio"), {})
    raw_duration = (format_data or {}).get("duration")
    try:
        duration = float(raw_duration) if raw_duration is not None else None
    except (TypeError, ValueError):
        duration = None
    if duration is not None and (not math.isfinite(duration) or duration < 0):
        duration = None

    video_streams = [stream for stream in streams if stream.get("codec_type") == "video"]
    for stream in video_streams:
        try:
            stream_width = int(stream["width"])
            stream_height = int(stream["height"])
        except (KeyError, TypeError, ValueError) as exc:
            raise MediaToolError("Video stream dimensions are missing or invalid.") from exc
        if stream_width <= 0 or stream_height <= 0:
            raise MediaToolError("Video dimensions must be positive.")
        if stream_width * stream_height > MAX_FRAME_PIXELS:
            raise MediaToolError("A video stream exceeds the 33,177,600-pixel processing limit.")

    width = int(video["width"]) if video else None
    height = int(video["height"]) if video else None

    return MediaInfo(
        path=str(source),
        duration_seconds=duration,
        width=width,
        height=height,
        video_codec=video.get("codec_name"),
        audio_codec=audio.get("codec_name"),
    )


def extract_frames(
    path: str | Path,
    output_dir: str | Path,
    interval_seconds: float = 10.0,
    max_frames: int = 120,
    timeout_seconds: int = 300,
) -> list[FrameEvidence]:
    """Extract bounded timestamped frames in one FFmpeg process into a fresh run directory."""
    if not math.isfinite(interval_seconds) or interval_seconds <= 0:
        raise ValueError("interval_seconds must be a finite positive number")
    if max_frames < 1 or max_frames > 1000:
        raise ValueError("max_frames must be between 1 and 1000")
    _validate_timeout(timeout_seconds)

    deadline = time.monotonic() + timeout_seconds
    info = probe_media(path, timeout_seconds=timeout_seconds)
    if not info.duration_seconds or info.duration_seconds <= 0:
        raise MediaToolError("Video duration is unavailable or zero.")
    if info.duration_seconds > MAX_EXTRACTION_DURATION_SECONDS:
        raise MediaToolError("Video exceeds the six-hour extraction duration limit.")

    ffmpeg_executable = _tool("ffmpeg")
    destination = Path(output_dir).expanduser().resolve()
    destination.mkdir(parents=True, exist_ok=True)
    # A fresh directory prevents accidental overwrite of existing files or symlink targets.
    run_dir = Path(tempfile.mkdtemp(prefix="orion-run-", dir=destination))
    source = Path(info.path)
    count = min(max_frames, max(1, math.ceil(info.duration_seconds / interval_seconds)))
    pattern = run_dir / "frame_%04d.jpg"
    command = [
        ffmpeg_executable, "-nostdin", "-hide_banner", "-nostats", "-v", "info",
        "-protocol_whitelist", LOCAL_INPUT_PROTOCOLS,
        "-i", str(source), "-vf", f"fps={1.0 / interval_seconds:.9f},showinfo",
        "-frames:v", str(count),
        "-start_number", "0", "-q:v", "3", "-n", str(pattern),
    ]
    completed = False
    try:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise MediaToolError("Media probing exhausted the total frame extraction time limit.")
        result = subprocess.run(
            command, check=True, capture_output=True, text=True,
            timeout=remaining, shell=False,
        )
        timestamps = [
            float(value)
            for value in re.findall(r"pts_time:(-?\d+(?:\.\d+)?)", result.stderr)
        ]
        evidence: list[FrameEvidence] = []
        for index, timestamp in enumerate(timestamps[:count]):
            output = run_dir / f"frame_{index:04d}.jpg"
            if output.is_file() and output.stat().st_size:
                evidence.append(FrameEvidence(timestamp, str(output)))
        if len(evidence) != len(timestamps[:count]):
            raise MediaToolError("FFmpeg frame files and timestamp metadata do not match.")
        if not evidence:
            raise MediaToolError("FFmpeg did not produce any timestamped frames.")
        completed = True
        return evidence
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise MediaToolError("ffmpeg frame extraction failed or exceeded its time limit") from exc
    finally:
        if not completed:
            shutil.rmtree(run_dir, ignore_errors=True)
