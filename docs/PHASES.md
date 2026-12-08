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
- [x] Restrict FFprobe/FFmpeg input protocols to `file` and add a local-playlist network-fetch regression test.
- [x] CI installs FFmpeg/FFprobe and uses Node 24-compatible GitHub Actions.
- [x] Initial Phase 1 baseline verified: 20 tests passed, Ruff passed (historical baseline; Phase 2 now has the expanded suite).
- [ ] Complete final security review of PR diff.

## Phase 2 — Source acquisition
- [x] Add strict HTTPS entry-URL validation with an exact source-host allowlist.
- [x] Reject URL credentials, non-default ports, IP-literal hosts, fragments, malformed/oversized URLs, and unsupported hosts.
- [x] Resolve DNS and reject any non-global A/AAAA answer; fail closed on DNS errors.
- [x] Cover empty URL fragments, malformed trailing-dot hostnames, valid single root dots, private IPv6, and mixed IPv4/IPv6 DNS answers.
- [x] Document the lack of an application-enforced timeout around the platform DNS resolver.
- [x] Verify 42 tests and Ruff on commit `a3a35df` (CI run `47694237123`).
- [x] Restrict local FFprobe/FFmpeg input protocols to `file` to block network fetches initiated by local playlists/manifests.
- [x] Make the frame extraction timeout cover both probing and FFmpeg work; remove failed run directories.
- [x] Verify 45 tests and Ruff on commit `4322d62` (push run `47695271145`, PR run `47695276411`).
- [x] Record the required egress-boundary design in ADR-008 after reviewing yt-dlp proxy-bypass behavior.
- [ ] Implement an isolated worker and enforced egress gateway; a yt-dlp proxy option alone is not sufficient.
- [ ] Validate every connection destination, redirect, extractor request, manifest, and media segment (including DNS-rebinding protection).
- [ ] Add optional yt-dlp adapter only after the complete outbound network boundary is verified.
- [x] Enforce a 2 GiB local input-file ceiling and a 33,177,600-pixel per-frame ceiling for local media.
- [x] Enforce a 512 MiB aggregate extracted-frame output ceiling and bounded FFprobe stdout/stderr plus FFmpeg stderr capture.
- [ ] Enforce downloader duration/byte-size/wall-clock/playlist limits.
- [ ] Prefer native captions and preserve source attribution.
- [ ] Document supported sources and legal/platform restrictions.

**Current gate:** URL intake validation is implemented; network downloading remains disabled. The URL validator alone is not an SSRF boundary.

## Phase 3 — Evidence and analysis
- [ ] Evidence ledger schema and timestamp validation.
- [ ] Transcript/frame alignment.
- [ ] Contradiction and uncertainty reporting.
- [ ] Provider-neutral model adapter interface.

## Phase 4 — Mobile service and tool bridge
- [x] Define a provider-neutral mobile upload/job API contract (design only; see `docs/MOBILE_API_CONTRACT.md`).
- [ ] Select authentication/session, backend, database, queue, and private storage after comparing low-cost self-hostable options.
- [ ] Implement authenticated API with per-object/per-job ownership checks and rate limits.
- [ ] Implement resumable upload, private quarantine, checksum verification, cancellation, and deletion.
- [ ] Connect API jobs to the isolated local media worker; no host fallback.
- [ ] User-controlled retention settings and explicit data-transfer disclosure.
- [ ] Explicit consent and cost controls before any cloud/model analysis.

## Phase 5 — Hardening
- [x] Initial working threat model documented in `docs/THREAT_MODEL.md`.
- [ ] Independent security review and sandbox verification.
- [ ] Implement the local FFmpeg/FFprobe worker per `docs/MEDIA_SANDBOX.md`, including CPU, memory, PID, filesystem, and network isolation; fail closed if unavailable.
- [ ] Verify container image provenance/digest, runtime profile, cancellation, and cleanup with real integration tests.
- [ ] Add rate limits and audit logs before exposing a service.
- [ ] Reproducible packaging and end-to-end tests.


## Local media sandbox implementation gate

- [ ] Select and pin a maintained minimal worker base image by digest.
- [ ] Build and scan a reproducible FFmpeg/FFprobe image; record SBOM and final digest.
- [ ] Implement an OCI runtime adapter with no-network, read-only-root, non-root, dropped-capability, no-new-privileges, seccomp/MAC, and explicit resource limits.
- [ ] Mount only the exact input file read-only and the per-run output directory read-write; never mount the user's home, workspace, runtime socket, or credentials.
- [ ] Enforce fail-closed startup and container-level cancellation; no host-process fallback.
- [ ] Add unit and real-runtime integration tests for isolation, limits, timeout, output, and cleanup.
- [ ] Complete independent review before declaring hostile-media processing safe.

**Current status:** design only. The existing CLI still executes FFmpeg/FFprobe on the host; sandboxing is not yet implemented.
