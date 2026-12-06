# ORION Video Intelligence — Black Box

This file is the durable handoff log for future AI agents and contributors. Update it whenever a meaningful decision, failure, test result, or implementation change occurs.

## Current verified state — 2026-12-06

- Repository: `jakubszulcu-dev/ORION--VIDEO-INTELIGENCE`
- Visibility: private
- Default branch: `main`
- Initial repository contained only `README.md`.
- GitHub connector access verified with read and write permissions.
- Working branch created: `bootstrap/v1`.
- No application code or tests have been added yet.
- No API keys or paid services configured.

## User goals and constraints

- Create an independent video intelligence system that can support ChatGPT-oriented workflows.
- Work from iPhone when necessary; keep user terminal steps short and one at a time.
- Avoid paid API usage at the start.
- Do not modify or integrate with PROJECT-ORION-V2 without a separate explicit decision.
- Keep media transfer to cloud providers explicit and opt-in.

## Upstream reference

- Project: https://github.com/bradautomates/claude-video
- Upstream README describes a pipeline using yt-dlp, FFmpeg, native captions, optional WhisperX/Groq/OpenAI transcription, and model-specific analysis engines.
- Upstream repository declares MIT License (copyright notice must be retained for reused portions).
- Upstream architecture is an agent skill, not a ready-made ChatGPT chat integration. ChatGPT use requires an external tool/service bridge or supported connector surface.

## Important corrections / lessons

- The GitHub repository name is exactly `ORION--VIDEO-INTELIGENCE` (double hyphen and the spelling used in the URL). Searching for a normalized or corrected spelling returned no result.
- GitHub App settings showed broad repository access, but connector visibility still needed a repository-specific search. Do not infer access from settings alone; verify by reading the target repository.
- A normal ChatGPT conversation does not automatically gain local shell execution by copying an agent skill into chat.
- Never claim a repository change or test passed until the GitHub response or test output confirms it.

## Phase history

### Phase 0 — Foundation

**Status:** Local MVP scaffold committed; CI verification pending

- [x] Confirm exact private repository and connector access.
- [x] Inspect initial repository state.
- [x] Create isolated working branch `bootstrap/v1`.
- [x] Inspect upstream license and architecture overview.
- [x] Commit foundation documents.
- [x] Verify branch reference, README, and Black Box file through GitHub connector.
- [x] Review foundation documents and establish next implementation phase.
- [x] Add local-only Python package, CLI, media probe, bounded frame extraction, caption parser, tests, and CI workflow.
- [ ] Verify CI results and conduct a focused code/security review.

## Test and verification log

Unit tests and CI workflow have been added. Tests have not yet been executed in this session; wait for GitHub Actions before claiming a pass. No model calls, URL downloads, transcription, or cloud uploads are implemented.

## Handoff rules

1. Read this file before making changes.
2. Verify branch and repository state before writing.
3. Never commit secrets, media samples containing personal data, or provider credentials.
4. Keep the default path free of paid calls and hidden uploads.
5. Record exact commands, outputs, test counts, and commit SHAs after implementation.
6. If a change affects architecture, security, cost, or data retention, update the relevant ADR and this log.
