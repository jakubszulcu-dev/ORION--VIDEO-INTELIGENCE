"""Synthetic-only durable job lifecycle. No media worker, network, or public deployment."""

from __future__ import annotations

import json
import re
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import closing, contextmanager

from durable_upload import DurableUploadSandbox

_PREFIX = re.compile(r"[A-Za-z0-9_-]{1,64}")
_MAX_JOBS = 32


class JobRejected(Exception):
    """Stable fixture error code."""


class SyntheticJobs:
    """Shares the upload transaction lock; never stores or returns media bytes."""

    def __init__(self, uploads: DurableUploadSandbox) -> None:
        self._uploads = uploads
        with self._transaction() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY, owner TEXT NOT NULL, source TEXT NOT NULL,
                    idem TEXT NOT NULL, state TEXT NOT NULL, amount INTEGER NOT NULL,
                    UNIQUE(owner, idem)
                )
            """)

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        with closing(self._uploads._connect()) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN IMMEDIATE")
            yield db

    def _source(self, db: sqlite3.Connection, owner: str, upload_id: str) -> dict:
        row = db.execute("SELECT payload FROM snapshot WHERE id = 1").fetchone()
        entry = json.loads(row[0]).get(upload_id) if row else None
        if entry is None or entry["owner"] != owner or self._uploads._clock() >= entry["expires"]:
            raise JobRejected("upload_not_found")
        if entry["state"] != "quarantined":
            raise JobRejected("upload_not_quarantined")
        return {"bytes": entry["content_length"]}

    @staticmethod
    def _job(db: sqlite3.Connection, owner: str, job_id: str) -> sqlite3.Row:
        row = db.execute(
            "SELECT * FROM jobs WHERE id = ? AND owner = ?", (job_id, owner),
        ).fetchone()
        if row is None:
            raise JobRejected("job_not_found")
        return row

    def _live(self, db: sqlite3.Connection, job: sqlite3.Row) -> str:
        if job["state"] in {"cancel_requested", "cancelled"}:
            return job["state"]
        try:
            self._source(db, job["owner"], job["source"])
        except JobRejected:
            state = "cancel_requested" if job["state"] == "running" else "cancelled"
            db.execute("UPDATE jobs SET state = ? WHERE id = ?", (state, job["id"]))
            return state
        return job["state"]

    def create(self, owner: str, upload_id: str, key: str) -> dict:
        if not isinstance(key, str) or not _PREFIX.fullmatch(key):
            raise JobRejected("invalid_idempotency_key")
        if not isinstance(upload_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", upload_id):
            raise JobRejected("upload_not_found")
        with self._transaction() as db:
            prior = db.execute(
                "SELECT * FROM jobs WHERE owner = ? AND idem = ?", (owner, key),
            ).fetchone()
            if prior is not None:
                if prior["source"] != upload_id:
                    raise JobRejected("job_conflict")
                return {"id": prior["id"], "state": self._live(db, prior)}
            source = self._source(db, owner, upload_id)
            if db.execute("SELECT count(*) FROM jobs").fetchone()[0] >= _MAX_JOBS:
                raise JobRejected("job_fixture_capacity")
            job_id = uuid.uuid4().hex
            db.execute("INSERT INTO jobs VALUES (?, ?, ?, ?, 'queued', ?)",
                       (job_id, owner, upload_id, key, source["bytes"]))
            return {"id": job_id, "state": "queued"}

    def status(self, owner: str, job_id: str) -> dict:
        with self._transaction() as db:
            job = self._job(db, owner, job_id)
            return {"id": job_id, "state": self._live(db, job)}

    def cancel(self, owner: str, job_id: str) -> dict:
        with self._transaction() as db:
            job = self._job(db, owner, job_id)
            state = self._live(db, job)
            if state in {"queued", "running"}:
                state = "cancel_requested" if state == "running" else "cancelled"
                db.execute("UPDATE jobs SET state = ? WHERE id = ?", (state, job_id))
            return {"id": job_id, "state": state}

    def result(self, owner: str, job_id: str) -> dict:
        with self._transaction() as db:
            job = self._job(db, owner, job_id)
            if self._live(db, job) == "succeeded":
                return {"sample": True, "bytes": job["amount"], "analysis": "not_performed"}
        raise JobRejected("report_unavailable")

    def claim(self) -> str | None:
        """Trusted test driver only; intentionally never exposed as an HTTP route."""
        with self._transaction() as db:
            queued = db.execute("SELECT * FROM jobs WHERE state = 'queued' ORDER BY rowid")
            for job in queued.fetchall():
                if self._live(db, job) == "queued":
                    db.execute("UPDATE jobs SET state = 'running' WHERE id = ?", (job["id"],))
                    return job["id"]
        return None

    def finish(self, job_id: str) -> None:
        """Complete a synthetic job or acknowledge a synthetic cancellation."""
        with self._transaction() as db:
            job = db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if job is None:
                raise JobRejected("job_not_found")
            state = self._live(db, job)
            if state == "running":
                state = "succeeded"
            elif state == "cancel_requested":
                state = "cancelled"
            elif state == "cancelled":
                return
            else:
                raise JobRejected("job_cannot_finish")
            db.execute("UPDATE jobs SET state = ? WHERE id = ?", (state, job_id))
