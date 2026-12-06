# Delivery Phases

## Phase 0 — Foundation
Documentation, scope, architecture, privacy and security baseline. Completed on `bootstrap/v1`.

## Phase 1 — Local deterministic MVP
- [x] Python package and CLI skeleton.
- [x] Local media metadata via ffprobe.
- [x] Bounded timestamp-based frame extraction in one FFmpeg process.
- [x] Total timeout, six-hour duration ceiling, isolated output directory, and no-overwrite behavior.
- [x] Actual frame presentation timestamps captured from FFmpeg `showinfo`.
- [x] SRT/WebVTT parsing, including short WebVTT timestamps and cue settings.
- [x] Local caption file size ceiling (20 MiB).
- [x] Unit and synthetic-media integration tests.
- [x] CI installs FFmpeg/FFprobe and uses Node 24-compatible GitHub Actions.
- [x] Latest push and PR CI both green: 20 tests passed, Ruff passed.
- [ ] Complete final security review of PR diff.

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
