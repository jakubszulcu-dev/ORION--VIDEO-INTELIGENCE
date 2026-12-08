# Architecture

## Design principle

Separate deterministic media processing from probabilistic model interpretation. A model may interpret evidence; it must not fabricate timestamps, source metadata, or tool execution results.

## Logical components

- **CLI/API boundary:** accepts a source and analysis request; validates inputs and limits.
- **Source adapters:** handle local files and supported public URLs independently. URL entry validation is separate from network acquisition; downloader adapters remain disabled until transport-level SSRF enforcement covers every outbound request.
- **Media probe:** obtains duration, streams, codecs, and dimensions using FFprobe.
- **Caption adapter:** retrieves native captions when available and permitted.
- **Frame extractor:** samples frames with explicit timestamps, size limits, and a configurable budget.
- **Audio/transcription adapter:** extracts audio and invokes an explicitly selected transcription backend.
- **Analysis adapter:** provider-neutral contract for visual and multimodal reasoning.
- **Evidence ledger:** records claim, evidence type, timestamp/range, source artifact, confidence, and limitations.
- **Review engine:** detects conflicts across captions, transcript, frames, and metadata.
- **Report/archive:** exports a human-readable report and machine-readable JSON with provenance.

## Initial execution model

Phase 0 was documentation only. The current CLI supports offline/local processing and strict entry-URL validation. Network acquisition remains disabled until transport-level SSRF enforcement covers redirects, extractor requests, manifests, CDN URLs, and media segments. Cloud providers remain disabled unless the user explicitly configures and selects one. A ChatGPT integration should be a separate authenticated tool/service boundary, not a claim that ChatGPT itself can run arbitrary shell commands.

## Data flow

`source -> validation -> acquisition -> probe -> captions/audio/frames -> analysis -> evidence ledger -> review -> report`

Every stage should emit structured results and typed errors. Temporary media should be isolated per run and cleaned up without deleting user-provided files.

## Provider abstraction

Define interfaces before choosing a default provider. Provider-specific request formats, credentials, rate limits, and cost controls belong behind adapters. Do not hard-code a model name as a permanent architectural dependency.

## Non-functional requirements

- Deterministic unit tests for parsing, timestamps, limits, and cleanup.
- Offline tests using synthetic media; no live provider calls in CI.
- Explicit resource ceilings for duration, file size, frame count, and extracted audio.
- Structured logs without credentials or raw sensitive media.
- Reproducible dependency versions and documented supported runtimes.


## Planned network acquisition boundary (not implemented)

The downloader must execute inside an isolated worker with no direct egress. A dedicated egress gateway is the only permitted network destination. The gateway applies an extractor-specific host policy, validates every destination's A/AAAA answers, rejects non-global IPs, and dials the exact vetted numeric address to avoid a second DNS lookup.

The worker's network policy must make proxy bypass impossible at the OS/container layer. This is required because downloader-level proxy settings can be overridden per request and no-proxy rules can exempt destinations. Redirects, extractor-generated requests, manifests, CDN hosts, and media segments must all use the same enforced gateway. Unknown hosts fail closed.

This design is not implemented yet; the CLI remains local-only. See ADR-008 for acceptance criteria.


## Local media sandbox boundary (required, not implemented)

The current CLI still invokes FFmpeg/FFprobe as host subprocesses. Before hostile-media processing is considered hardened, route these calls through the fail-closed OCI worker specified in `docs/MEDIA_SANDBOX.md`. The worker has no network and receives only an exact read-only source mount and, for extraction, a per-run writable output mount. It uses an immutable image digest, non-root identity, read-only root, dropped capabilities, no-new-privileges, seccomp/MAC, and explicit resource limits. Missing runtime or failed controls must stop processing; host fallback is forbidden. This local worker is deliberately separate from the future downloader/egress gateway.


## Mobile-first product delivery model (planned, not implemented)

The end-user product is intended to work from a phone without requiring a desktop, terminal, Python, or local FFmpeg installation. The planned client is a responsive web application / installable PWA. It submits bounded jobs to an authenticated API, uploads media resumably to private quarantine storage, receives job progress, and reads timestamped evidence and reports through an ownership-checked result API.

`Phone/PWA -> API -> resumable upload -> private quarantine storage -> queue -> isolated no-network media worker -> evidence/results API -> PWA`

The phone is a thin client; all media probing and processing runs in the isolated backend worker. The client must never receive worker credentials, broad storage credentials, or unrestricted object URLs. Every job read, cancel, retry, and delete operation must verify ownership. Uploads and derived artifacts require explicit retention and deletion controls. Logs must not contain media, secrets, captions, or signed URLs.

Mobile requirements include resumable uploads over interrupted/slow connections, clear progress and cancellation, accessible touch-first screens, compact previews, low-bandwidth status updates, and downloadable reports. Resource and cost admission limits must be enforced before accepting work (file size, duration, queue depth, concurrency, CPU, memory, wall clock, output size, and storage TTL). Paid model/provider processing remains opt-in and clearly disclosed. A free entry tier may be offered only within explicit infrastructure quotas; unlimited free video processing must not be promised.

This is a product direction, not implemented functionality. Before public launch, require authorization/tenant-isolation tests, private storage, deletion/retention verification, upload interruption tests, mobile browser QA, and an independent review of API, storage, worker, and deployment security. See `docs/REUSE_AUDIT.md` for the adoption and licensing record.


## Mobile API contract — design only

The provider-neutral HTTP contract is specified in `docs/MOBILE_API_CONTRACT.md`. It defines authenticated upload-session creation, bounded idempotent chunk uploads, checksum-verified quarantine completion, idempotent job creation, owner-checked job/result/artifact access, cancellation, and deletion. Upload tokens are short-lived upload-only capabilities; they are not user sessions or general storage credentials. The API does not expose permanent public media URLs.

The contract intentionally leaves the identity provider, backend framework, database, queue, and storage vendor undecided. These choices must be compared for self-hosting cost, operational burden, mobile upload reliability, and privacy before implementation. This is a specification only: no API, storage, queue, auth, or mobile UI exists yet.
