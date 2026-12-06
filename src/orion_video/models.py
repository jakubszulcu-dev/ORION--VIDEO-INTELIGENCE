"""Typed data structures shared by the local processing pipeline."""

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class MediaInfo:
    path: str
    duration_seconds: float | None
    width: int | None
    height: int | None
    video_codec: str | None
    audio_codec: str | None


@dataclass(frozen=True)
class CaptionCue:
    start_seconds: float
    end_seconds: float
    text: str


@dataclass(frozen=True)
class FrameEvidence:
    timestamp_seconds: float
    path: str


def to_jsonable(value: Any) -> Any:
    """Convert supported dataclasses and Paths into JSON-serializable values."""
    if hasattr(value, "__dataclass_fields__"):
        return asdict(value)
    if isinstance(value, Path):
        return str(value)
    raise TypeError(f"Unsupported JSON value: {type(value).__name__}")
