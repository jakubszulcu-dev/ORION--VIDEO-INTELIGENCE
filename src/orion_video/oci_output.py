"""Limit raw worker stdout before any frame data can enter application storage."""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryFile
from typing import BinaryIO

from .media import MAX_FRAME_OUTPUT_BYTES
from .oci_staging import _check_ancestors


class WorkerOutputError(RuntimeError):
    """The worker produced invalid output or exceeded its byte budget."""


@contextmanager
def collect_frame_stream(
    source: BinaryIO, staging_root: Path, *, byte_limit: int = MAX_FRAME_OUTPUT_BYTES,
) -> Iterator[BinaryIO]:
    """Collect at most byte_limit bytes in a private spool; never yield a partial result.

    This counts framing bytes too. The process owner must concurrently drain diagnostics,
    enforce the deadline and remove the container if this function raises. The caller
    still must validate the MIME frames and worker exit before publishing artifacts.
    """
    if type(byte_limit) is not int or not 1 <= byte_limit <= MAX_FRAME_OUTPUT_BYTES:
        raise ValueError("Invalid worker output byte limit.")
    _check_ancestors(staging_root, os.geteuid())
    with TemporaryFile(mode="w+b", dir=staging_root) as spool:
        total = 0
        while True:
            data = source.read(min(1024 * 1024, byte_limit - total + 1))
            if not isinstance(data, bytes):
                raise WorkerOutputError("Worker output must be a binary stream.")
            if not data:
                break
            if len(data) > byte_limit - total:
                raise WorkerOutputError("Worker output exceeded the byte budget.")
            spool.write(data)
            total += len(data)
        if not total:
            raise WorkerOutputError("Worker produced no frame data.")
        spool.seek(0)
        yield spool
