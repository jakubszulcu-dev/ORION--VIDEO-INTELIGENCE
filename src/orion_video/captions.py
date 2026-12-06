"""Small, dependency-free parser for SRT and WebVTT caption files."""

from __future__ import annotations

import re
from pathlib import Path

from .models import CaptionCue

MAX_CAPTION_FILE_BYTES = 20 * 1024 * 1024

_TIMESTAMP = re.compile(
    r"(?P<start>(?:\d{2,}:)?\d{2}:\d{2}[,.]\d{3})\s+-->\s+"
    r"(?P<end>(?:\d{2,}:)?\d{2}:\d{2}[,.]\d{3})"
)


def _seconds(value: str) -> float:
    parts = value.replace(",", ".").split(":")
    if len(parts) == 2:
        minutes, seconds = parts
        hours = 0
    else:
        hours, minutes, seconds = parts
        hours = int(hours)
    return hours * 3600 + int(minutes) * 60 + float(seconds)


def parse_caption_text(content: str) -> list[CaptionCue]:
    """Parse common SRT/WebVTT cues, including WebVTT's MM:SS timestamps."""
    cues: list[CaptionCue] = []
    lines = content.replace("\ufeff", "").splitlines()
    index = 0
    while index < len(lines):
        match = _TIMESTAMP.search(lines[index])
        if not match:
            index += 1
            continue
        start = _seconds(match.group("start"))
        end = _seconds(match.group("end"))
        index += 1
        text_lines: list[str] = []
        while index < len(lines) and lines[index].strip():
            text_lines.append(lines[index].strip())
            index += 1
        text = " ".join(text_lines).strip()
        if end > start and text:
            cues.append(CaptionCue(start, end, text))
        index += 1
    return cues


def parse_caption_file(path: str | Path) -> list[CaptionCue]:
    caption_path = Path(path)
    if caption_path.stat().st_size > MAX_CAPTION_FILE_BYTES:
        raise ValueError("Caption file exceeds the 20 MiB size limit.")
    return parse_caption_text(caption_path.read_text(encoding="utf-8-sig"))
