# Delivery Phases

## Phase 0 — Foundation
Documentation, scope, architecture, privacy and security baseline. Completed on `bootstrap/v1`.

## Phase 1 — Local deterministic MVP
- [x] Python package and CLI skeleton.
- [x] Local media metadata via ffprobe.
- [x] Bounded timestamp-based frame extraction via ffmpeg.
- [x] SRT/WebVTT caption parsing, including WebVTT short timestamps.
- [x] Unit tests for caption parsing and input limits.
- [x] CI workflow.
- [x] Single-process frame extraction with total timeout, six-hour media-duration ceiling, isolated output directory, and no-overwrite behavior.
- [ ] Verify CI after latest hardening commits.
- [ ] Add synthetic media fixture and end-to-end CLI test.
- [ ] Complete security review of PR diff.

## Phase 2 — Source acquisition
- [ ] Add optional yt-dlp adapter behind explicit URL mode.
- [ ] Enforce URL policy, redirect/IP protections, duration and size ceilings.
- [ ] Prefer native captions and preserve source attribution.
- [ ] Document supported sources and legal/platform restrictions.

## Phase 3 — Evidence and analysis
- [ ] Evidence ledger schema and timestamp validation.
- [ ] Transcript/frame alignment.
- [ ] Contradiction and uncertainty reporting.
- [ ] Provider-neutral model adapter interface.

## Phase 4 — ChatGPT tool bridge
- [ ] Authenticated, narrowly scoped service interface.
- [ ] User-controlled media upload and retention settings.
- [ ] Explicit consent and cost controls for cloud analysis.

## Phase 5 — Hardening
- [ ] Threat model and security review.
- [ ] Resource isolation, rate limits, audit logs.
- [ ] Reproducible packaging and end-to-end tests.
