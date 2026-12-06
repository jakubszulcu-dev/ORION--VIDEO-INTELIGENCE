# ORION Video Intelligence — Black Box

This file is the durable handoff log for future AI agents and contributors. Update it whenever a meaningful decision, failure, test result, or implementation change occurs.

## Current verified state — 2026-12-06

- Repository: `jakubszulcu-dev/ORION--VIDEO-INTELIGENCE`
- Visibility: private
- Default branch: `main`
- Initial repository contained only `README.md`.
- GitHub connector read/write access verified.
- Working branch: `bootstrap/v1`; all implementation work remains isolated from `main`.
- Draft PR: https://github.com/jakubszulcu-dev/ORION--VIDEO-INTELIGENCE/pull/1
- Latest verified CI before the current hardening commits: commit `b54ce18dcd75fd33547c491b0c91ca5beea130c5`, push run `47688639281` and PR run `47688645122`, both succeeded (tests and Ruff).
- Current hardening commits are newer than that verified CI. Their CI must complete before claiming the latest branch is green.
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

## Important corrections / lessons

- The GitHub repository name is exactly `ORION--VIDEO-INTELIGENCE` (double hyphen and the spelling used in the URL). Searching for a normalized or corrected spelling returned no result.
- GitHub App settings showed broad repository access, but connector visibility still needed a repository-specific search. Do not infer access from settings alone; verify by reading the target repository.
- A normal ChatGPT conversation does not automatically gain local shell execution by copying an agent skill into chat.
- Never claim a repository change or test passed until the GitHub response or test output confirms it.
- A timeout applied separately to each FFmpeg process would permit total runtime to grow with frame count. Frame extraction is now performed in one FFmpeg process with one operation timeout.
- Frame outputs are written to a newly created per-run directory and FFmpeg is instructed not to overwrite existing files.
- Keep URL acquisition out of the local-only phase; SSRF and redirect protections are mandatory before any URL ingestion is implemented.

## Phase history

### Phase 0 — Foundation

**Status:** Documentation and project scaffold implemented on `bootstrap/v1`; PR remains draft.

- [x] Confirm exact private repository and connector access.
- [x] Inspect initial repository state.
- [x] Create isolated working branch `bootstrap/v1`.
- [x] Inspect upstream license and architecture overview.
- [x] Add foundation documents and handoff log.
- [x] Add local-only Python package, CLI, media probe, bounded frame extraction, caption parser, tests, and CI workflow.
- [x] Verify CI on commit `b54ce18dcd75fd33547c491b0c91ca5beea130c5`.
- [x] Review current implementation and identify extraction runtime/output safety and WebVTT timestamp gaps.
- [x] Harden extraction: one FFmpeg process, total timeout, six-hour duration ceiling, fresh output directory, no-overwrite mode.
- [x] Add tests for timeout validation, duration ceiling, output isolation, and one-process extraction.
- [x] Extend caption parser to support WebVTT short timestamps and cue settings.
- [ ] Verify CI on the latest hardening commits.
- [ ] Add synthetic media fixture and end-to-end CLI test.
- [ ] Complete review of all files in PR diff.

## Test and verification log

- Latest completed CI at time of this update: commit `b54ce18dcd75fd33547c491b0c91ca5beea130c5`, run `47688639281` (push) and `47688645122` (pull request), both `success`; job steps for install, pytest, and Ruff all succeeded.
- Hardening commits after that run: `35e48cde3731f83468a63ff742f1dd1f3f955e71`, `f45c928d33f6222f352502144c69bdda91a75503`, `7b97f0a4eabecef3aa4d0a45d6aa86ea3562f048`, `17060d07843013ee6f0031a195287319be8ddc5d`.
- Expected test count after the latest test additions: 17 tests. This is a source-based expectation, not yet a verified CI result.
- No real FFmpeg integration fixture has been run yet.
- No model calls, URL downloads, transcription, or cloud uploads are implemented.

## Known limitations / follow-up

- Frame extraction is local-only; URL acquisition is not implemented.
- FFmpeg/FFprobe are external system dependencies and are not installed by the Python package.
- The parser supports common SRT and WebVTT cue forms; it is not intended to implement every WebVTT feature (for example, full styling/region semantics).
- Frame sampling uses FFmpeg's `fps` filter and reports the intended sample timestamps; integration tests should verify behavior against real synthetic media.
- Before URL ingestion, add scheme allowlisting, DNS/IP and redirect revalidation, private/local address blocking, size/duration caps, and explicit source-policy checks.
- Before cloud/model integration, add explicit consent, provider/data-retention disclosure, credential handling, and cost ceilings.

## Handoff rules

1. Read this file before making changes.
2. Verify branch and repository state before writing.
3. Never commit secrets, media samples containing personal data, or provider credentials.
4. Keep the default path free of paid calls and hidden uploads.
5. Record exact commands, outputs, test results, and commit SHAs after implementation.
6. If a change affects architecture, security, cost, or data retention, update the relevant ADR and this log.
