"""Private per-job staging. No container, network, or user-chosen path is opened."""

from __future__ import annotations

import os
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import BinaryIO

from .media import MAX_INPUT_FILE_BYTES


class WorkerStagingError(RuntimeError):
    """The input or work directory cannot be safely staged."""


def _check_ancestors(root: Path, uid: int) -> None:
    if not root.is_absolute() or ".." in root.parts:
        raise WorkerStagingError("Staging root must be a canonical absolute path.")
    for path in [*reversed(root.parents), root]:
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid not in (0, uid):
            raise WorkerStagingError("Staging ancestors must be trusted directories, not links.")
        if info.st_mode & 0o022 and not (info.st_uid == 0 and info.st_mode & stat.S_ISVTX):
            raise WorkerStagingError("A staging ancestor is writable by other users.")
        if path == root and (info.st_uid != uid or stat.S_IMODE(info.st_mode) != 0o700):
            raise WorkerStagingError("The staging root must be worker-owned and mode 0700.")


def _identity(info: os.stat_result) -> tuple[int, int]:
    return info.st_dev, info.st_ino


@dataclass(frozen=True)
class StagedMedia:
    source: Path
    output: Path
    _job_id: tuple[int, int]
    _output_id: tuple[int, int]
    _source_state: tuple[int, int, int, int, int]

    def check_before_create(self) -> None:
        """Check staging immediately before create; keep the directory private until removal."""
        uid = os.geteuid()
        try:
            job = self.source.parent
            _check_ancestors(job, uid)
            if _identity(job.lstat()) != self._job_id:
                raise WorkerStagingError("The job directory changed after staging.")
            root = self.output.lstat()
            if (
                not stat.S_ISDIR(root.st_mode)
                or _identity(root) != self._output_id
                or root.st_uid != uid
                or stat.S_IMODE(root.st_mode) != 0o700
                or any(self.output.iterdir())
            ):
                raise WorkerStagingError("The output directory changed after staging.")
            item = self.source.lstat()
            if (
                not stat.S_ISREG(item.st_mode)
                or item.st_nlink != 1
                or item.st_uid != uid
                or stat.S_IMODE(item.st_mode) != 0o600
                or (*_identity(item), item.st_size, item.st_mtime_ns, item.st_ctime_ns)
                != self._source_state
            ):
                raise WorkerStagingError("The staged input changed after verification.")
        except OSError:
            raise WorkerStagingError("The staged job could not be rechecked.") from None


@contextmanager
def stage_media(
    source: BinaryIO, staging_root: Path, *, byte_limit: int = MAX_INPUT_FILE_BYTES,
) -> Iterator[StagedMedia]:
    """Copy an already-authorized upload stream into a new private job directory.

    The caller owns the stream and must stop and remove any OCI container before
    exiting this context. This is not a request-time timeout or a disk quota.
    """
    if type(byte_limit) is not int or not 1 <= byte_limit <= MAX_INPUT_FILE_BYTES:
        raise ValueError("Invalid media staging byte limit.")
    uid = os.geteuid()
    try:
        _check_ancestors(staging_root, uid)
        tmp = TemporaryDirectory(prefix="job-", dir=staging_root)
    except OSError:
        raise WorkerStagingError("Could not create private media staging.") from None
    with tmp:
        job = Path(tmp.name)
        staged = job / "media"
        output = job / "frames"
        try:
            output.mkdir(mode=0o700)
            fd = os.open(staged, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as stream:
                size = 0
                while True:
                    data = source.read(min(1024 * 1024, byte_limit - size + 1))
                    if not isinstance(data, bytes):
                        raise WorkerStagingError("Media staging requires a binary upload stream.")
                    if not data:
                        break
                    size += len(data)
                    if size > byte_limit:
                        raise WorkerStagingError("The upload exceeds the staging byte limit.")
                    stream.write(data)
                if size == 0:
                    raise WorkerStagingError("The upload is empty.")
                stream.flush()
                item = os.fstat(stream.fileno())
            media = StagedMedia(
                staged, output, _identity(job.lstat()), _identity(output.lstat()),
                (*_identity(item), item.st_size, item.st_mtime_ns, item.st_ctime_ns),
            )
            media.check_before_create()
        except OSError:
            raise WorkerStagingError("Could not write or verify private media staging.") from None
        yield media
