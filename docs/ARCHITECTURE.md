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
