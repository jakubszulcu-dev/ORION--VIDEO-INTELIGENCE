"""In-memory fixture for ORION's upload protocol. Never use as an HTTP server."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

CHUNK_BYTES = 4
MAX_UPLOAD_BYTES = 20
MAX_SESSIONS = 16
SESSION_SECONDS = 120
_DIGEST = re.compile(r"[0-9a-f]{64}")
_OPAQUE = re.compile(r"[A-Za-z0-9_-]{43}")


class UploadRejected(Exception):
    """Stable fixture error code; never includes credentials or input bytes."""


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _is_digest(value: str) -> bool:
    return isinstance(value, str) and _DIGEST.fullmatch(value) is not None


@dataclass(frozen=True)
class UploadGrant:
    upload_id: str
    token: str = field(repr=False)
    chunk_bytes: int


@dataclass(frozen=True)
class UploadStatus:
    state: str
    confirmed: tuple[int, ...]
    received_bytes: int
    chunk_bytes: int


@dataclass
class _Session:
    owner: str
    content_length: int
    checksum: str
    expires: float
    token_verifier: str | None = field(repr=False)
    state: str = "receiving"
    parts: dict[int, bytes] = field(default_factory=dict, repr=False)

    @property
    def part_count(self) -> int:
        return (self.content_length + CHUNK_BYTES - 1) // CHUNK_BYTES

    def snapshot(self) -> UploadStatus:
        return UploadStatus(
            self.state, tuple(sorted(self.parts)), sum(map(len, self.parts.values())), CHUNK_BYTES,
        )


class UploadSandbox:
    """Single-process fixture with tiny fixed limits and no network or disk storage.

    The caller supplies an already-authenticated synthetic owner ID here. This
    object does not implement login, HTTP length checks, durable storage, or jobs.
    """

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._sessions: dict[str, _Session] = {}

    def _require_owner(self, owner: str, upload_id: str) -> _Session:
        if not isinstance(upload_id, str) or not _OPAQUE.fullmatch(upload_id):
            raise UploadRejected("upload_not_found")
        entry = self._sessions.get(upload_id)
        if entry is None or entry.owner != owner:
            raise UploadRejected("upload_not_found")
        if self._clock() >= entry.expires:
            del self._sessions[upload_id]
            raise UploadRejected("upload_not_found")
        return entry

    def create(self, owner: str, content_length: int, checksum: str) -> UploadGrant:
        if not isinstance(owner, str) or not 1 <= len(owner) <= 128:
            raise UploadRejected("missing_owner")
        if type(content_length) is not int or not 1 <= content_length <= MAX_UPLOAD_BYTES:
            raise UploadRejected("invalid_upload_length")
        if not _is_digest(checksum):
            raise UploadRejected("invalid_digest")
        with self._lock:
            now = self._clock()
            self._sessions = {
                k: v for k, v in self._sessions.items() if now < v.expires
            }
            if len(self._sessions) >= MAX_SESSIONS:
                raise UploadRejected("fixture_capacity")
            upload_id = secrets.token_urlsafe(32)
            if upload_id in self._sessions:
                raise UploadRejected("fixture_capacity")
            token = secrets.token_urlsafe(32)
            self._sessions[upload_id] = _Session(
                owner, content_length, checksum, now + SESSION_SECONDS, _digest(token.encode()),
            )
        return UploadGrant(upload_id, token, CHUNK_BYTES)

    def put_part(
        self, owner: str, upload_id: str, token: str, part: int, data: bytes, checksum: str,
    ) -> None:
        with self._lock:
            entry = self._require_owner(owner, upload_id)
            if entry.state != "receiving" or entry.token_verifier is None:
                raise UploadRejected("upload_closed")
            if (
                not isinstance(token, str)
                or not _OPAQUE.fullmatch(token)
                or not hmac.compare_digest(entry.token_verifier, _digest(token.encode()))
            ):
                raise UploadRejected("invalid_token")
            if type(part) is not int or not 1 <= part <= entry.part_count:
                raise UploadRejected("invalid_part")
            expected = min(CHUNK_BYTES, entry.content_length - (part - 1) * CHUNK_BYTES)
            if type(data) is not bytes or len(data) != expected:
                raise UploadRejected("invalid_part_length")
            if not _is_digest(checksum) or not hmac.compare_digest(_digest(data), checksum):
                raise UploadRejected("invalid_part_digest")
            if part in entry.parts and entry.parts[part] != data:
                raise UploadRejected("part_conflict")
            # An identical retry is a no-op, even when requests arrive concurrently.
            entry.parts.setdefault(part, data)

    def status(self, owner: str, upload_id: str) -> UploadStatus:
        with self._lock:
            return self._require_owner(owner, upload_id).snapshot()

    def complete(self, owner: str, upload_id: str, checksum: str) -> UploadStatus:
        with self._lock:
            entry = self._require_owner(owner, upload_id)
            if entry.state not in ("receiving", "quarantined"):
                raise UploadRejected("upload_closed")
            if not _is_digest(checksum) or not hmac.compare_digest(checksum, entry.checksum):
                raise UploadRejected("invalid_complete_digest")
            if entry.state == "quarantined":
                return entry.snapshot()
            if len(entry.parts) != entry.part_count:
                raise UploadRejected("missing_parts")
            digest = hashlib.sha256()
            for index in range(1, entry.part_count + 1):
                digest.update(entry.parts[index])
            entry.token_verifier = None
            if not hmac.compare_digest(digest.hexdigest(), entry.checksum):
                entry.state = "rejected"
                entry.parts.clear()
                raise UploadRejected("complete_digest_mismatch")
            entry.state = "quarantined"
            return entry.snapshot()

    def cancel(self, owner: str, upload_id: str) -> UploadStatus:
        with self._lock:
            entry = self._require_owner(owner, upload_id)
            entry.state = "cancelled"
            entry.token_verifier = None
            entry.parts.clear()
            return entry.snapshot()
