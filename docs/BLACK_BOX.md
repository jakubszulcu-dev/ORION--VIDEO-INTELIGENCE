# ORION Video Intelligence — Black Box

This file is the durable handoff log for future AI agents and contributors. Update it whenever a meaningful decision, failure, test result, or implementation change occurs.

## Current verified state — 2026-12-06

- Repository: `jakubszulcu-dev/ORION--VIDEO-INTELIGENCE` (private).
- Default branch: `main`; implementation branch: `bootstrap/v1`.
- Initial repository contained only `README.md`.
- GitHub connector read/write access verified.
- Draft PR: https://github.com/jakubszulcu-dev/ORION--VIDEO-INTELIGENCE/pull/1
- PR remains draft and unmerged; `main` has not been changed.
- Latest confirmed green CI before the current integration-test/import cleanup: commit `2df9d1978e486ec427c05b72c2f7fcc283abc53a`, push run `47691334940` and PR run `47691340815`; 17 tests passed and Ruff passed.
- Current branch head is newer than that confirmed green commit. CI for the latest changes is pending; do not claim the current branch is green until its push and PR runs both succeed.
- CI now installs FFmpeg/FFprobe and uses `actions/checkout@v7` and `actions/setup-python@v7` (Node 24 compatible).
- No API keys, paid services, URL downloading, transcription, model calls, or cloud uploads are configured or implemented.

## User goals and constraints

- Create an independent video intelligence system that can support ChatGPT-oriented workflows.
- Work from iPhone when necessary; keep user terminal steps short and one at a time.
- Avoid paid API usage at the start.
- Do not modify or integrate with PROJECT-ORION-V2 without a separate explicit decision.
- Keep media transfer to cloud providers explicit and opt-in.
- Do not merge the draft PR until the complete diff has been reviewed and the latest CI is green.

## Upstream reference

- Project: https://github.com/bradautomates/claude-video
- Upstream README describes a pipeline using yt-dlp, FFmpeg, native captions, optional transcription backends, and model-specific analysis engines.
- Upstream repository declares MIT License; required copyright and license notices must be retained for any reused portions.
- Upstream architecture is an agent skill, not a ready-made ChatGPT chat integration. ChatGPT use requires an external tool/service bridge or supported connector surface.
- This repository's own license has not yet been selected. Do not infer that the upstream MIT license applies to all project files.

## Important corrections / lessons

- The GitHub repository name is exactly `ORION--VIDEO-INTELIGENCE` (double hyphen and the spelling used in the URL). Searching for a normalized or corrected spelling returned no result.
- GitHub App settings showed broad repository access, but connector visibility still needed a repository-specific search. Do not infer access from settings alone; verify by reading the target repository.
- A normal ChatGPT conversation does not automatically gain local shell execution by copying an agent skill into chat.
- Never claim a repository change or test passed until the GitHub response or test output confirms it.
- A timeout applied separately to each FFmpeg process would permit total runtime to grow with frame count. Frame extraction is now performed in one FFmpeg process with one operation timeout.
- Frame outputs are written to a newly created per-run directory and FFmpeg is instructed not to overwrite existing files.
- Timestamp metadata is read from FFmpeg's `showinfo` output; do not substitute intended sample intervals for actual presentation timestamps.
- Ruff's import sorting depends on first-party package discovery. The project explicitly declares `orion_video` as first-party; avoid adding extra blank lines around imports.
- Keep URL acquisition out of the local-only phase; SSRF and redirect protections are mandatory before any URL ingestion is implemented.

## Phase history

### Phase 0 — Foundation

**Status:** Documentation, scope, architecture, and security baseline implemented on `bootstrap/v1`.

- [x] Confirm exact private repository and connector access.
- [x] Inspect initial repository state.
- [x] Create isolated working branch `bootstrap/v1`.
- [x] Inspect upstream license and architecture overview.
- [x] Add foundation documents and handoff log.

### Phase 1 — Local deterministic MVP

**Status:** Implemented on the draft PR; latest CI verification pending.

- [x] Add local-only Python package and CLI.
- [x] Add ffprobe metadata inspection.
- [x] Add bounded frame extraction in one FFmpeg process.
- [x] Add total operation timeout, six-hour duration ceiling, per-run output directory, and no-overwrite mode.
- [x] Capture actual frame presentation timestamps from FFmpeg output.
- [x] Add SRT and common WebVTT parsing, including short timestamps and cue settings.
- [x] Add unit tests for parser, validation limits, extraction output isolation, and timestamp reporting.
- [x] Add synthetic media integration test and install FFmpeg in CI.
- [x] Upgrade CI actions to current Node 24-compatible major versions.
- [ ] Verify CI on latest branch head after integration test and Ruff import cleanup.
- [ ] Complete review of all files in PR diff.

## Test and verification log

- Green baseline before current integration test: commit `2df9d1978e486ec427c05b72c2f7fcc283abc53a`, push run `47691334940` and PR run `47691340815`; 17 passed in 0.05s, Ruff success.
- The synthetic media test was initially skipped because FFmpeg was not guaranteed on the runner. CI now installs FFmpeg explicitly so the integration test can execute rather than silently skip.
- An intermediate CI run reported one Ruff `I001` import-formatting issue in `tests/test_media_integration.py`; first-party import discovery was made explicit and the extra blank line removed. Latest CI must confirm the fix.
- Current suite is expected to contain 18 tests when FFmpeg is installed. This is not yet a verified result.
- Latest changes include actual FFmpeg `showinfo` timestamp extraction; the integration test should validate the expected sample timestamps against a synthetic clip.
- No model calls, URL downloads, transcription, or cloud uploads are implemented.

## Known limitations / follow-up

- Frame extraction is local-only; URL acquisition is not implemented.
- FFmpeg/FFprobe are external system dependencies and are installed only in CI, not by the Python package.
- The parser supports common SRT and WebVTT cue forms; it is not intended to implement every WebVTT feature (for example, full styling/region semantics).
- The CLI has not yet been exercised against a broad corpus of real-world codecs, variable-frame-rate videos, unusual stream layouts, or malformed media.
- Before URL ingestion, add scheme allowlisting, DNS/IP and redirect revalidation, private/local address blocking, size/duration caps, and explicit source-policy checks.
- Before cloud/model integration, add explicit consent, provider/data-retention disclosure, credential handling, and cost ceilings.
- For hostile media, consider running FFmpeg in an OS/container sandbox with CPU, memory, filesystem, and network restrictions.

## Handoff rules

1. Read this file before making changes.
2. Verify branch and repository state before writing.
3. Never commit secrets, media samples containing personal data, or provider credentials.
4. Keep the default path free of paid calls and hidden uploads.
5. Record exact commands, outputs, test results, and commit SHAs after implementation.
6. If a change affects architecture, security, cost, or data retention, update the relevant ADR and this log.
