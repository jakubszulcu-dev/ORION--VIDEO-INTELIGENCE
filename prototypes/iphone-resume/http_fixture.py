"""Loopback-only HTTP harness for synthetic fixtures. Never deploy this module."""
from __future__ import annotations

import json
import re
import socket
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from server_sandbox import CHUNK_BYTES, UploadRejected
from synthetic_jobs import JobRejected

_UPLOAD = re.compile(r"/v1/uploads/([A-Za-z0-9_-]{43})(?:/(complete|parts/([1-9][0-9]{0,2})))?")
_JOB = re.compile(r"/v1/jobs/([a-f0-9]{32})(?:/(cancel|results))?")
_ERRORS = {
    "job_not_found": 404, "job_conflict": 409, "upload_not_quarantined": 409,
    "report_unavailable": 409, "job_fixture_capacity": 429,
    "upload_not_found": 404, "invalid_token": 403, "upload_closed": 409,
    "part_conflict": 409, "missing_parts": 409, "complete_digest_mismatch": 422,
    "invalid_part_digest": 422, "fixture_capacity": 429,
}


class RequestRejected(Exception):
    def __init__(self, status, code):
        self.status = status
        self.code = code


def fixture_http(service, identities, drop_response=lambda method, path: False, *, jobs=None):
    """Use explicit synthetic bearer identities only; there is no real login."""
    identities = dict(identities)

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(3)
            super().setup()

        def log_message(self, *args):
            pass

        def do_GET(self):
            self._dispatch()

        do_POST = do_PUT = do_DELETE = do_GET

        def _response(self, status, value=None, *, problem=False):
            body = b"" if value is None else json.dumps(value).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Pragma", "no-cache")
            if body:
                self.send_header(
                    "Content-Type", "application/problem+json" if problem else "application/json",
                )
            self.end_headers()
            if body:
                self.wfile.write(body)

        def _body(self, limit):
            if self.headers.get_all("Transfer-Encoding"):
                raise RequestRejected(400, "invalid_body")
            sizes = self.headers.get_all("Content-Length") or []
            if len(sizes) != 1 or re.fullmatch(r"[0-9]{1,9}", sizes[0]) is None:
                raise RequestRejected(400, "invalid_body")
            size = int(sizes[0])
            if size > limit:
                raise RequestRejected(413, "body_too_large")
            try:
                payload = self.rfile.read(size)
            except TimeoutError:
                raise RequestRejected(408, "incomplete_body") from None
            if len(payload) != size:
                raise RequestRejected(400, "incomplete_body")
            return payload

        def _json(self, *keys):
            raw = self._body(256)
            try:
                value = json.loads(raw.decode("utf-8"))
            except (UnicodeError, ValueError, RecursionError):
                raise RequestRejected(400, "invalid_json") from None
            if not isinstance(value, dict) or set(value) != set(keys):
                raise RequestRejected(400, "invalid_json")
            return value

        @staticmethod
        def _status(result):
            return {
                "state": result.state, "confirmed": result.confirmed,
                "received_bytes": result.received_bytes, "chunk_size": result.chunk_bytes,
            }

        def _job_route(self, owner):
            if jobs is None:
                raise RequestRejected(404, "not_found")
            if self.path == "/v1/jobs" and self.command == "POST":
                key = self.headers.get_all("Idempotency-Key") or []
                if len(key) != 1:
                    raise RequestRejected(400, "invalid_idempotency_key")
                request = self._json("upload_id")
                return 200, jobs.create(owner, request["upload_id"], key[0])
            match = _JOB.fullmatch(self.path)
            if match:
                job_id, suffix = match.groups()
                if self.command == "GET" and suffix is None:
                    return 200, jobs.status(owner, job_id)
                if self.command == "GET" and suffix == "results":
                    return 200, jobs.result(owner, job_id)
                if self.command == "POST" and suffix == "cancel":
                    return 200, jobs.cancel(owner, job_id)
            raise RequestRejected(404, "not_found")

        def _route(self, owner):
            verb = self.command
            if self.path == "/v1/jobs" or self.path.startswith("/v1/jobs/"):
                return self._job_route(owner)
            if verb == "POST" and self.path == "/v1/uploads":
                value = self._json("content_length", "sha256")
                grant = service.create(owner, value["content_length"], value["sha256"])
                result = asdict(grant)
                return 201, {"upload_id": result["upload_id"], "upload_token": result["token"],
                             "chunk_size": result["chunk_bytes"]}
            match = _UPLOAD.fullmatch(self.path)
            if not match:
                raise RequestRejected(404, "not_found")
            upload_id, suffix, part = match.groups()
            if suffix is None and verb == "GET":
                return 200, self._status(service.status(owner, upload_id))
            if suffix is None and verb == "DELETE":
                return 200, self._status(service.cancel(owner, upload_id))
            if suffix == "complete" and verb == "POST":
                digest = self._json("sha256")["sha256"]
                return 200, self._status(service.complete(owner, upload_id, digest))
            if part is not None and verb == "PUT":
                body = self._body(CHUNK_BYTES)
                service.put_part(owner, upload_id, self.headers.get("Upload-Token"), int(part),
                                 body, self.headers.get("X-Chunk-SHA256"))
                return 204, None
            raise RequestRejected(404, "not_found")

        def _dispatch(self):
            self.close_connection = True
            try:
                identity = self.headers.get_all("Authorization") or []
                owner = identities.get(identity[0]) if len(identity) == 1 else None
                if owner is None:
                    raise RequestRejected(401, "not_authenticated")
                status, result = self._route(owner)
                if drop_response(self.command, self.path):
                    self.connection.shutdown(socket.SHUT_RDWR)
                    return
                self._response(status, result)
            except (UploadRejected, JobRejected) as exc:
                code = str(exc)
                status = _ERRORS.get(code, 400)
                self._response(status, {"status": status, "code": code}, problem=True)
            except RequestRejected as exc:
                self._response(exc.status, {"status": exc.status, "code": exc.code}, problem=True)
            except (BrokenPipeError, ConnectionResetError):
                pass

    return ThreadingHTTPServer(("127.0.0.1", 0), Handler)
