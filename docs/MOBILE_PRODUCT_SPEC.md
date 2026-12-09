# Mobile-first product specification

**Status:** Historical PWA/backend proposal, superseded by the owner's later local-first native iOS direction. Retained as future reference; it does not describe the current app.  
**Date:** 2026-12-07

## Product promise

A person with only a smartphone should be able to submit a video for analysis, follow the job, and read the results without buying a computer, installing developer tools, or using a terminal.

The initial experience should be a responsive web application that can later be installable as a PWA. Do not begin with a native iOS/Android app unless a measured browser limitation requires it.

## Primary user journey

1. Open the service in a phone browser.
2. Understand what analysis is available, the upload destination, retention period, file limits, and whether any external AI provider is involved.
3. Select a video from the phone's photo/file picker.
4. See upload progress; pause/cancel and retry after network interruption.
5. Submit the job and receive a stable job reference.
6. See queued/running/failed/completed state and meaningful progress without keeping the page open.
7. Inspect timestamped frames, captions/transcript where available, evidence-backed findings, uncertainty, and downloadable report.
8. Delete the original upload and derived artifacts, with a clear deletion result.

## Non-negotiable mobile requirements

- Responsive layout from narrow phone widths upward; large touch targets; readable typography; keyboard and screen-reader accessibility.
- No requirement for desktop, terminal, Python, FFmpeg, browser extension, or local AI model.
- Resumable/chunked uploads with retry, integrity checks, cancellation, and cleanup of abandoned partial uploads.
- Low-bandwidth job status and compact result previews; do not repeatedly transfer the original media to render a status screen.
- Clear error recovery for expired upload sessions, lost connections, unsupported codecs, quota exhaustion, and processing timeout.
- No worker, database, or broad object-storage credentials in browser code.
- Every job, upload, result, cancel, retry, and delete operation must enforce ownership server-side.

## Target architecture

`Phone/PWA -> authenticated API -> scoped resumable upload -> private quarantine storage -> job queue -> isolated no-network media worker -> evidence/result store -> ownership-checked result API -> Phone/PWA`

The API issues short-lived, narrowly scoped upload grants for one object and one job. Media enters quarantine and is not trusted. The worker receives only the exact input object read-only and a per-job output directory. The worker has no network access. The future URL downloader and egress gateway are separate systems and are not part of this design.

## Privacy and trust

- Explain what is uploaded, where it is processed, who can access it, and when it is deleted before upload.
- No hidden cloud transfer, external transcription, model call, or paid provider.
- Provider/model processing is opt-in per job and separately disclosed.
- Retention applies to originals, extracted frames, audio, captions, transcripts, reports, logs, backups, and abandoned multipart uploads.
- Logs contain job identifiers and operational metadata only; never raw media, secrets, signed URLs, or full transcripts by default.
- Uploaded media and all extracted content are untrusted; prompt injection in spoken/displayed text must never become agent authority.

## Cost and access

- Enforce admission limits before upload and again before processing: maximum file size, duration, user quota, queue depth, per-user concurrency, CPU, memory, PIDs, wall-clock time, frame count, output bytes, and storage TTL.
- Start with a low-cost self-hosted development setup. Do not enable paid infrastructure or APIs without separate approval.
- A free entry tier is a product goal, subject to explicit quotas and operational sustainability. Do not promise unlimited free processing.

## Security release gates

- Authentication and tenant isolation, including negative tests for guessed job IDs and cross-user object access.
- Private storage; short-lived, object-scoped grants; no public bucket or permanent media URL.
- Resumable upload interruption, retry, checksum, cancellation, and orphan cleanup tests.
- Fail-closed isolated worker with no host fallback and no network.
- Verified container image digest, SBOM, vulnerability scan, runtime resource limits, reliable timeout termination, and cleanup tests.
- Retention/deletion tests across originals and every derived artifact.
- Rate limits, abuse controls, queue limits, and cost caps.
- Independent security review before public access.

## Definition of first mobile beta

A beta is not ready until a user can upload a bounded local video from a phone over a deliberately interrupted connection, resume it, process it in the isolated worker, retrieve timestamped results, and delete all job data. The same test must prove another account cannot access that job or its artifacts.

## Explicit non-goals for the first mobile beta

- No unlimited free processing.
- No background recording or access to the phone camera without an explicit user action.
- No automatic sharing to social platforms.
- No account-cookie scraping, DRM/paywall bypass, or authenticated download.
- No silent AI-provider processing or hidden telemetry.
