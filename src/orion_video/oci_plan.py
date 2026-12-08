"""Build (but never execute) the candidate rootless Podman media-worker profile."""

from __future__ import annotations

import math
import os
import re
import stat
from pathlib import Path

from .media import MAX_INPUT_FILE_BYTES

_WORKER_ID = 10001
_INPUT = "/orion-input"
_OUTPUT = "/orion-output"
# Require a fully qualified repository and digest; deliberately accept a narrow syntax.
_COMPONENT = r"[a-z0-9]+(?:[._-][a-z0-9]+)*"
_HOST = r"[a-z0-9]+(?:[.-][a-z0-9]+)+"
_IMAGE = re.compile(rf"{_HOST}/(?:{_COMPONENT}/)*{_COMPONENT}@sha256:[0-9a-f]{{64}}")


class WorkerPlanError(ValueError):
    """The proposed job does not meet the worker command contract."""


def _private_path(path: Path, *, directory: bool) -> str:
    if not path.is_absolute():
        raise WorkerPlanError("Worker bind sources must be absolute paths.")
    raw = str(path)
    if any(ch in raw for ch in ',"') or any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
        raise WorkerPlanError("Worker bind sources contain unsupported characters.")
    try:
        if path.resolve(strict=True) != path:
            raise WorkerPlanError("Worker bind sources must not traverse symlinks or '..'.")
        meta = path.lstat()
        if meta.st_uid != os.geteuid() or meta.st_mode & 0o077:
            raise WorkerPlanError("Worker bind sources must be private and owned by the caller.")
        if directory:
            if not stat.S_ISDIR(meta.st_mode) or any(path.iterdir()):
                raise WorkerPlanError("Worker output must be a fresh, empty directory.")
        elif (
            not stat.S_ISREG(meta.st_mode)
            or meta.st_nlink != 1
            or not 0 < meta.st_size <= MAX_INPUT_FILE_BYTES
        ):
            raise WorkerPlanError("Worker input must be a private, bounded regular file.")
    except (OSError, RuntimeError) as exc:
        raise WorkerPlanError("Worker bind source could not be verified.") from exc
    return raw


def _create_prefix(image: str, source: Path) -> list[str]:
    if len(image) > 512 or not _IMAGE.fullmatch(image):
        raise WorkerPlanError("Worker image must be a fully qualified repository and SHA-256 digest.")
    staged_input = _private_path(source, directory=False)
    return [
        "/usr/bin/podman", "--remote=false", "create",
        "--pull=never", "--network=none", "--read-only", "--read-only-tmpfs=false",
        "--userns", f"keep-id:uid={_WORKER_ID},gid={_WORKER_ID}",
        "--user", f"{_WORKER_ID}:{_WORKER_ID}", "--cap-drop=ALL",
        "--security-opt=no-new-privileges", "--pid=private", "--ipc=none",
        "--cgroupns=private", "--cgroups=enabled", "--cpus=2",
        "--memory=2g", "--memory-swap=2g", "--pids-limit=32",
        "--ulimit=nofile=256:256", "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=64m",
        "--image-volume=ignore", "--http-proxy=false", "--log-driver=none",
        "--no-healthcheck", "--restart=no",
        "--mount", f"type=bind,src={staged_input},dst={_INPUT},ro=true,bind-nonrecursive",
    ]


def plan_probe(image: str, source: Path) -> list[str]:
    """Plan a probe with no writable host mount."""
    return [
        *_create_prefix(image, source),
        "--entrypoint=/usr/bin/ffprobe", image, "-v", "error",
        "-protocol_whitelist", "file",
        "-show_entries", "format=duration:stream=codec_type,width,height,codec_name",
        "-of", "json", _INPUT,
    ]


def _frame_parameters(interval_seconds: float, frame_count: int) -> list[str]:
    if type(frame_count) is not int or not 1 <= frame_count <= 1000:
        raise WorkerPlanError("Frame count must be an integer from 1 to 1000.")
    if not math.isfinite(interval_seconds) or not 0.001 <= interval_seconds <= 21_600:
        raise WorkerPlanError("Frame interval must be between 0.001 and 21600 seconds.")
    return [
        "-nostdin", "-hide_banner", "-nostats", "-v", "info",
        "-protocol_whitelist", "file", "-i", _INPUT,
        "-map", "0:V:0", "-an", "-sn", "-dn",
        "-vf", f"fps={1 / interval_seconds:.9f},showinfo", "-frames:v", str(frame_count),
    ]


def plan_frames(
    image: str, source: Path, output: Path, *, interval_seconds: float, frame_count: int
) -> list[str]:
    """Plan extraction with fixed worker paths and bounded, typed arguments."""
    prefix = _create_prefix(image, source)
    run_dir = _private_path(output, directory=True)
    return [
        *prefix,
        "--mount", f"type=bind,src={run_dir},dst={_OUTPUT},ro=false,bind-nonrecursive",
        "--entrypoint=/usr/bin/ffmpeg", image,
        *_frame_parameters(interval_seconds, frame_count),
        "-start_number", "0", "-q:v", "3", "-n", f"{_OUTPUT}/frame_%04d.jpg",
    ]


def plan_frame_stream(
    image: str, source: Path, *, interval_seconds: float, frame_count: int,
) -> list[str]:
    """Plan framed MJPEG to stdout with no writable host mount."""
    parameters = _frame_parameters(interval_seconds, frame_count)
    return [
        *_create_prefix(image, source),
        "--entrypoint=/usr/bin/ffmpeg", image, *parameters,
        "-c:v", "mjpeg", "-q:v", "3", "-f", "mpjpeg",
        "-boundary_tag", "orion-frame", "pipe:1",
    ]
