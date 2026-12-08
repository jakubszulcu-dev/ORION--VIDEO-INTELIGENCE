# Mobile API Contract

**Status:** Design contract only; no API server, authentication provider, object storage, queue, or public endpoint is implemented.  
**Date:** 2026-12-07  
**Audience:** Mobile/PWA, API, storage, and worker implementation.

## Design choices

- HTTP JSON API under `/v1`; provider-neutral and independent of a particular cloud/storage vendor.
- The browser is an untrusted thin client. It never receives database, queue, worker, or broad storage credentials.
- User-facing operations require an authenticated user session. Upload grants are separate, short-lived, upload-only capabilities scoped to one upload object.
- Large media is uploaded in bounded chunks so a phone can retry after a network interruption without restarting the whole file.
- The API controls the upload lifecycle and streams/commits chunks to private quarantine storage through a server-side storage adapter. No permanent public object URL is returned.
- A job is created only after the upload is complete, checksummed, and moved to quarantine.
- Job state and result access are always checked against the authenticated owner. Random IDs are not authorization.
- All API responses containing user/job data use `Cache-Control: no-store`. Upload capability responses also use `Pragma: no-cache` and must be excluded from logs, analytics, crash reports, and referrer data.

## Authentication and authorization

- Use an established OIDC-compatible identity provider or a carefully reviewed first-party session implementation; the provider is not selected yet.
- Browser sessions should use Secure, HttpOnly, SameSite cookies with CSRF protection for state-changing requests. If bearer tokens are used by a native client later, keep them short-lived and audience-scoped.
- Never put long-lived bearer tokens in localStorage, URLs, query strings, or client logs.
- Every upload, job, artifact, cancel, retry, and delete operation must authorize the object against the authenticated account on the server.
- For an object owned by another account, return the same not-found response as for an unknown identifier to avoid existence disclosure.
- Rate-limit by account and network source; enforce quotas before accepting upload bytes and again before queue admission.

## Upload lifecycle

### 1. Create upload

`POST /v1/uploads`

Authenticated JSON request:

- `file_name`: display-only basename, max 255 characters; never use as a filesystem path.
- `content_length`: positive integer, no more than the configured admission limit.
- `content_type`: advisory MIME type only; never trust it as proof of file type.
- `sha256`: expected SHA-256 of the complete file, lowercase hex.

Response:

- `upload_id`: opaque random identifier.
- `upload_token`: high-entropy, short-lived, upload-only capability bound to this account, upload, exact byte length, and expiry.
- `chunk_size`: server-selected maximum chunk size (initial target 8 MiB; tune using mobile tests).
- `expires_at`: UTC expiry.
- `received_bytes`: initially zero.

The token must not permit reading, listing, replacing, or deleting other objects; it must not be usable for jobs or result access. Store only a verifier/hash server-side where practical. Do not log the token.

### 2. Upload chunks

`PUT /v1/uploads/{upload_id}/parts/{part_number}`

Headers: `Upload-Token`, `Content-Length`, `X-Chunk-SHA256`.

- Part numbers are positive and bounded.
- Each chunk is at most `chunk_size`; total bytes cannot exceed the declared length.
- Repeating the same part number with the same digest is idempotent; a conflicting replacement returns 409.
- Reject missing, overlapping, out-of-range, or malformed chunks.
- Verify the chunk digest before acknowledging it.
- A chunk write must be atomic from the API's perspective.
- Return 204 on accepted/idempotent chunk; never return a storage credential or raw storage path.

### 3. Resume upload

`GET /v1/uploads/{upload_id}` (authenticated owner only) returns state, received part numbers/byte count, chunk size, and expiry. It must not return the upload token.

The client retries missing parts after reconnecting. The server must tolerate duplicate requests and concurrent retries safely.

### 4. Complete upload

`POST /v1/uploads/{upload_id}/complete`

Authenticated request includes the expected complete-file SHA-256. The server verifies all parts, exact byte length, complete digest, and ownership; then atomically marks the upload quarantined and revokes the upload token. A mismatch fails closed and leaves the object unavailable to workers.

### 5. Cancel/delete upload

`DELETE /v1/uploads/{upload_id}`

Authenticated owner only. Revoke the upload token immediately, abort multipart state, and schedule deletion of partial/quarantined bytes. Return a deletion operation identifier/status; do not claim physical deletion until storage confirms it.

## Job lifecycle

### Create job

`POST /v1/jobs`

Authenticated JSON request:

- `upload_id`: completed quarantined upload owned by the caller.
- `analysis_profile`: initially one of `probe`, `frames`, or `probe_and_frames`.
- `frame_interval_seconds`: optional finite positive number, bounded by server policy.
- `max_frames`: optional integer, bounded by the current application limit (maximum 1000).

The first release does not promise transcription, AI interpretation, URL downloading, or third-party model processing. Reject unsupported profiles rather than silently degrading.

Require an `Idempotency-Key` for job creation. The same key and same request return the original job; reuse with a different body returns 409. Admission checks enforce account quota, queue depth, per-account concurrency, file size, media duration policy, and estimated resource budget before queueing.

### Read job

`GET /v1/jobs/{job_id}`

Returns only the caller's job: `queued`, `running`, `succeeded`, `failed`, or `cancelled`; safe progress fields; timestamps; and a stable error code/message suitable for a user. Do not expose host paths, container IDs, internal stack traces, secrets, or worker command lines.

### Read results and artifacts

`GET /v1/jobs/{job_id}/results` returns structured metadata and an artifact manifest. Each artifact has an opaque ID, media type, byte size, checksum, and evidence metadata such as timestamp. Download via an authenticated API route:

`GET /v1/jobs/{job_id}/artifacts/{artifact_id}`

The API checks job ownership and artifact membership before streaming bytes. Do not return permanent public links or unrestricted bucket URLs. Support HTTP range requests only if the storage adapter can enforce the same authorization on every range.

### Cancel job

`POST /v1/jobs/{job_id}/cancel`

Authenticated owner only. Cancellation is idempotent. The queue/worker control plane must terminate the actual container, not merely the local runtime CLI. Report `cancelled` only after the worker is confirmed stopped.

### Delete job

`DELETE /v1/jobs/{job_id}`

Authenticated owner only. Revoke access immediately, cancel active processing, and schedule deletion of the original upload, frames, temporary files, reports, and derived artifacts. Return a deletion status/operation ID. Keep only minimal non-content audit metadata needed to prove completion and prevent accidental resurrection. Retention and backup expiry must be documented before public beta.

## Error model

Use RFC 9457-style `application/problem+json` with stable `type`, `title`, `status`, `code`, and safe `detail`. Never include stack traces, filesystem paths, signed URLs, SQL errors, or secrets.

Expected statuses include:

- 400 malformed request or invalid chunk metadata.
- 401 missing/expired authentication.
- 404 unknown or non-owned upload/job/artifact.
- 409 conflicting chunk, invalid lifecycle transition, or idempotency conflict.
- 413 file/chunk/account limit exceeded.
- 415 unsupported media type (after server-side inspection, not just browser MIME).
- 422 checksum mismatch or unsupported media profile.
- 429 rate/quota/concurrency limit.
- 503 temporary queue/storage/worker unavailability.

## Security and privacy invariants

- Uploads go to private quarantine; no worker reads a partial upload.
- The worker receives only one exact input object read-only and one per-job output directory read-write; it has no network access.
- The API, upload service, storage adapter, queue, and worker have separate least-privilege identities.
- No Docker/Podman socket, host path, database credential, storage master key, or user session token enters the worker.
- No URL is fetched as part of this API. URL acquisition requires its own isolated downloader and egress gateway release gate.
- No silent cloud/model provider transfer. The initial profiles are deterministic local media operations only.
- Logs use opaque IDs and operational status only; exclude video bytes, transcripts, upload tokens, session tokens, and signed URLs.
- Retention applies to partial uploads, originals, extracted frames, captions, reports, logs, backups, and failed jobs.
- All limits are enforced server-side; client-side validation is convenience only.

## Mobile acceptance tests

1. Upload a maximum-allowed file from a phone over a slow connection.
2. Interrupt the connection mid-chunk; resume without retransmitting verified chunks.
3. Retry a chunk twice; prove idempotency and no duplicate/corrupt bytes.
4. Attempt an oversized chunk, excess total bytes, wrong digest, expired token, and token reuse after completion; all fail closed.
5. Attempt to access another account's upload, job, artifact, cancel, and delete endpoints; all return non-disclosing 404.
6. Cancel a running job; prove the actual worker container terminates and artifacts are cleaned.
7. Delete a completed job; verify original, frames, reports, partial chunks, and derived artifacts are removed according to the retention policy.
8. Complete the journey on a narrow phone viewport without horizontal overflow and with keyboard/screen-reader operability.

## Open implementation decisions

These are deliberately not guessed in this contract:

- Authentication/OIDC provider and account recovery.
- Backend language/framework and deployment topology.
- Private object-storage implementation and multipart adapter.
- Durable queue/database implementation.
- Exact maximum upload size, allowed codecs/containers, retention period, free-tier quota, and rate limits.
- Whether chunk upload is proxied through the API or uses narrowly scoped object-storage multipart grants. Any direct-storage design must preserve the same token scope, integrity, private quarantine, and logging rules.

Do not deploy or accept real user media until these decisions, the OCI worker, and the release gates above are implemented and independently tested.
