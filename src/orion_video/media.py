"""Safe wrappers around ffprobe and ffmpeg for local media only."""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from .models import FrameEvidence, MediaInfo


class MediaToolError(RuntimeError):
    """Raised when a required media tool fails or returns invalid data."""


MAX_EXTRACTION_DURATION_SECONDS = 6 * 60 * 60
MAX_INPUT_FILE_BYTES = 2 * 1024 * 1024 * 1024
MAX_FRAME_PIXELS = 33_177_600
MAX_FRAME_OUTPUT_BYTES = 512 * 1024 * 1024
MAX_FFMPEG_STDERR_BYTES = 8 * 1024 * 1024
MAX_FFPROBE_STDOUT_BYTES = 4 * 1024 * 1024
MAX_FFPROBE_STDERR_BYTES = 1 * 1024 * 1024
LOCAL_INPUT_PROTOCOLS = "file"


def _tool(name: str) -> str:
    executable = shutil.which(name)
    if not executable:
        raise MediaToolError(f"Required executable not found: {name}")
    return executable


def _validate_timeout(timeout_seconds: float) -> None:
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be a finite positive number")



def _run_ffprobe_bounded(
    command: list[str], timeout_seconds: float
) -> subprocess.CompletedProcess[str]:
    """Run FFprobe with hard bounds on captured stdout, stderr, and wall time."""
    process = subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=False,
    )
    stdout_data = bytearray()
    stderr_data = bytearray()
    stdout_limit_exceeded = threading.Event()
    stderr_limit_exceeded = threading.Event()

    def drain(stream, buffer: bytearray, limit: int, exceeded: threading.Event) -> None:
        while chunk := stream.read(64 * 1024):
            remaining = limit - len(buffer)
            if remaining > 0:
                buffer.extend(chunk[:remaining])
            if len(chunk) > remaining:
                exceeded.set()
                try:
                    process.terminate()
                except OSError:
                    pass

    assert process.stdout is not None
    assert process.stderr is not None
    readers = [
        threading.Thread(
            target=drain,
            args=(process.stdout, stdout_data, MAX_FFPROBE_STDOUT_BYTES, stdout_limit_exceeded),
            daemon=True,
        ),
        threading.Thread(
            target=drain,
            args=(process.stderr, stderr_data, MAX_FFPROBE_STDERR_BYTES, stderr_limit_exceeded),
            daemon=True,
        ),
    ]
    for reader in readers:
        reader.start()

    deadline = time.monotonic() + timeout_seconds
    timed_out = False
    try:
        while process.poll() is None:
            if stdout_limit_exceeded.is_set() or stderr_limit_exceeded.is_set():
                break
            if time.monotonic() >= deadline:
                timed_out = True
                process.terminate()
                break
            time.sleep(0.01)
    finally:
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        for reader in readers:
            reader.join(timeout=2)
        if any(reader.is_alive() for reader in readers):
            process.kill()
            raise MediaToolError("FFprobe output streams did not close.")

    if stdout_limit_exceeded.is_set():
        raise MediaToolError("FFprobe metadata output exceeds the 4 MiB limit.")
    if stderr_limit_exceeded.is_set():
        raise MediaToolError("FFprobe diagnostic output exceeds the 1 MiB limit.")
    if timed_out:
        raise subprocess.TimeoutExpired(command, timeout_seconds)

    stdout = bytes(stdout_data).decode("utf-8", errors="replace")
    stderr = bytes(stderr_data).decode("utf-8", errors="replace")
    if process.returncode:
        raise subprocess.CalledProcessError(process.returncode, command, stderr=stderr)
    return subprocess.CompletedProcess(command, process.returncode, stdout=stdout, stderr=stderr)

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
        result = _run_ffprobe_bounded(command, timeout_seconds)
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



def _run_ffmpeg_bounded(
    command: list[str], run_dir: Path, timeout_seconds: float
) -> subprocess.CompletedProcess[str]:
    """Run FFmpeg while enforcing output-directory and diagnostic-output ceilings."""
    process = subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        shell=False,
    )
    stderr_data = bytearray()
    stderr_limit_exceeded = threading.Event()

    def drain_stderr() -> None:
        assert process.stderr is not None
        while chunk := process.stderr.read(64 * 1024):
            remaining = MAX_FFMPEG_STDERR_BYTES - len(stderr_data)
            if remaining > 0:
                stderr_data.extend(chunk[:remaining])
            if len(chunk) > remaining:
                stderr_limit_exceeded.set()
                try:
                    process.terminate()
                except OSError:
                    pass

    reader = threading.Thread(target=drain_stderr, daemon=True)
    reader.start()
    deadline = time.monotonic() + timeout_seconds
    output_limit_exceeded = False
    timed_out = False
    try:
        while process.poll() is None:
            try:
                output_bytes = sum(
                    entry.stat(follow_symlinks=False).st_size
                    for entry in os.scandir(run_dir)
                    if entry.is_file(follow_symlinks=False)
                )
            except OSError as exc:
                process.terminate()
                raise MediaToolError("Could not inspect the frame output directory.") from exc
            if output_bytes > MAX_FRAME_OUTPUT_BYTES:
                output_limit_exceeded = True
                process.terminate()
                break
            if stderr_limit_exceeded.is_set():
                break
            if time.monotonic() >= deadline:
                timed_out = True
                process.terminate()
                break
            time.sleep(0.05)
    finally:
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        reader.join(timeout=2)
        if process.stderr is not None:
            process.stderr.close()

    if reader.is_alive():
        process.kill()
        raise MediaToolError("FFmpeg diagnostic stream did not close.")
    if stderr_limit_exceeded.is_set():
        raise MediaToolError("FFmpeg diagnostic output exceeds the 8 MiB limit.")
    if output_limit_exceeded:
        raise MediaToolError("Extracted frames exceed the 512 MiB output limit.")
    if timed_out:
        raise subprocess.TimeoutExpired(command, timeout_seconds)

    output_bytes = sum(
        entry.stat(follow_symlinks=False).st_size
        for entry in os.scandir(run_dir)
        if entry.is_file(follow_symlinks=False)
    )
    if output_bytes > MAX_FRAME_OUTPUT_BYTES:
        raise MediaToolError("Extracted frames exceed the 512 MiB output limit.")
    stderr = bytes(stderr_data).decode("utf-8", errors="replace")
    if process.returncode:
        raise subprocess.CalledProcessError(process.returncode, command, stderr=stderr)
    return subprocess.CompletedProcess(command, process.returncode, stdout="", stderr=stderr)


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
        result = _run_ffmpeg_bounded(command, run_dir, remaining)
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
