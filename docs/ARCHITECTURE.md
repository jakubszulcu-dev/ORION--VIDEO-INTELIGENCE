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
