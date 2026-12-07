"""Validate packet framing in a bounded private FFmpeg MPJPEG spool.

This is not a JPEG decoder. Frame metadata must still be checked before publishing.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import BinaryIO

from .media import MAX_FRAME_OUTPUT_BYTES
from .oci_output import WorkerOutputError

_BOUNDARY = b"--orion-frame\r\n"
_JPEG_HEADER = b"content-type: image/jpeg\r\n"
_CONTENT_LENGTH = re.compile(rb"content-length: ([1-9][0-9]{0,8})\r\n")


@dataclass(frozen=True)
class PacketSpan:
    offset: int
    length: int


def index_packets(
    spool: BinaryIO, *, frame_limit: int, packet_limit: int,
    byte_limit: int = MAX_FRAME_OUTPUT_BYTES,
) -> tuple[PacketSpan, ...]:
    """Return all packet spans only after the entire private spool is validated."""
    if type(frame_limit) is not int or not 1 <= frame_limit <= 1000:
        raise ValueError("Invalid frame count limit.")
    if type(byte_limit) is not int or not 4 <= byte_limit <= MAX_FRAME_OUTPUT_BYTES:
        raise ValueError("Invalid total frame byte limit.")
    if type(packet_limit) is not int or not 4 <= packet_limit <= byte_limit:
        raise ValueError("Invalid per-frame byte limit.")

    found: list[PacketSpan] = []
    end = spool.seek(0, os.SEEK_END)
    if not len(_BOUNDARY) < end <= byte_limit:
        raise WorkerOutputError("Invalid MJPEG spool size.")
    spool.seek(0)
    if spool.read(len(_BOUNDARY)) != _BOUNDARY:
        raise WorkerOutputError("Invalid initial MJPEG boundary.")
    while spool.tell() < end:
        if len(found) == frame_limit:
            raise WorkerOutputError("Too many MJPEG packets.")
        if spool.readline(64).lower() != _JPEG_HEADER:
            raise WorkerOutputError("Invalid MJPEG content type.")
        match = _CONTENT_LENGTH.fullmatch(spool.readline(64).lower())
        if match is None or spool.read(2) != b"\r\n":
            raise WorkerOutputError("Invalid MJPEG length header.")
        length = int(match[1])
        offset = spool.tell()
        packet_end = offset + length
        if not 4 <= length <= packet_limit or packet_end + 2 + len(_BOUNDARY) > end:
            raise WorkerOutputError("MJPEG packet exceeds its bounds or is truncated.")
        if spool.read(2) != b"\xff\xd8":
            raise WorkerOutputError("Missing JPEG start marker.")
        spool.seek(packet_end - 2)
        if spool.read(2) != b"\xff\xd9":
            raise WorkerOutputError("Missing JPEG end marker.")
        if spool.read(len(_BOUNDARY) + 2) != b"\r\n" + _BOUNDARY:
            raise WorkerOutputError("Invalid trailing MJPEG boundary.")
        found.append(PacketSpan(offset, length))
    if not found:
        raise WorkerOutputError("No complete MJPEG packets.")
    return tuple(found)
