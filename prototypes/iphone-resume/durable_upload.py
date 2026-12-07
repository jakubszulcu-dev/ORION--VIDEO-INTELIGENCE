"""Private, synthetic-only SQLite adapter for the tiny upload fixture.

One bounded snapshot and one write transaction per operation, including status
because the fixture can expire a session on read. No HTTP, jobs or real media.
"""
from __future__ import annotations

import json
import sqlite3
import time
from collections.abc import Callable
from contextlib import closing
from pathlib import Path
from typing import TypeVar

from server_sandbox import UploadGrant, UploadRejected, UploadSandbox, UploadStatus, _Session

T = TypeVar("T")


class DurableUploadSandbox:
    def __init__(self, path: Path, clock: Callable[[], float] = time.time) -> None:
        """Use a fresh database in a caller-owned private directory."""
        self._path = path
        self._clock = clock
        with closing(self._connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS snapshot "
                "(id INTEGER PRIMARY KEY CHECK(id = 1), payload TEXT NOT NULL)"
            )

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self._path, timeout=5.0)
        try:
            db.execute("PRAGMA synchronous=FULL")
            return db
        except BaseException:
            db.close()
            raise

    def _apply(self, action: Callable[[UploadSandbox], T]) -> T:
        rejection = None
        with closing(self._connect()) as db, db:
            # Take the lock before reading so no second process writes stale state.
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT payload FROM snapshot WHERE id = 1").fetchone()
            payload = row[0] if row else "{}"
            fixture = UploadSandbox(clock=self._clock)
            for upload_id, session in json.loads(payload).items():
                session["parts"] = {int(i): bytes.fromhex(p) for i, p in session["parts"].items()}
                fixture._sessions[upload_id] = _Session(**session)
            try:
                result = action(fixture)
            except UploadRejected as exc:
                # The fixture can intentionally clear rejected or expired data.
                rejection = exc
            output = json.dumps({
                upload_id: {
                    "owner": entry.owner,
                    "content_length": entry.content_length,
                    "checksum": entry.checksum,
                    "expires": entry.expires,
                    "token_verifier": entry.token_verifier,
                    "state": entry.state,
                    "parts": {i: p.hex() for i, p in entry.parts.items()},
                }
                for upload_id, entry in fixture._sessions.items()
            }, separators=(",", ":"))
            if output != payload:
                db.execute(
                    "INSERT INTO snapshot VALUES (1, ?) "
                    "ON CONFLICT(id) DO UPDATE SET payload = excluded.payload",
                    (output,),
                )
        # The context manager must finish COMMIT before any response or rejection.
        if rejection is not None:
            raise rejection
        return result

    def create(self, owner: str, content_length: int, checksum: str) -> UploadGrant:
        return self._apply(lambda fixture: fixture.create(owner, content_length, checksum))

    def status(self, owner: str, upload_id: str) -> UploadStatus:
        return self._apply(lambda fixture: fixture.status(owner, upload_id))

    def put_part(
        self, owner: str, upload_id: str, token: str, part: int, data: bytes, checksum: str,
    ) -> None:
        self._apply(lambda fixture: fixture.put_part(owner, upload_id, token, part, data, checksum))

    def complete(self, owner: str, upload_id: str, checksum: str) -> UploadStatus:
        return self._apply(lambda fixture: fixture.complete(owner, upload_id, checksum))

    def cancel(self, owner: str, upload_id: str):
        return self._apply(lambda fixture: fixture.cancel(owner, upload_id))
